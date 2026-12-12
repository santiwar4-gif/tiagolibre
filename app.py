import streamlit as st
import hmac, sqlite3, os, random, datetime, uuid, requests
st.set_page_config(page_title='Tiagolibre v1.4',page_icon='📱',layout='wide')
def secret(k):
    try: return st.secrets.get(k,'')
    except Exception: return ''
password=str(secret('APP_PASSWORD'))
if not password or len(password)<16:
    st.error('Configura APP_PASSWORD en Secrets (mínimo 16 caracteres).')
    st.stop()
if not st.session_state.get('authenticated'):
    with st.form('login'):
        entered=st.text_input('Contraseña de Tiagolibre',type='password')
        if st.form_submit_button('Ingresar'):
            if hmac.compare_digest(entered.encode(),password.encode()):
                st.session_state.authenticated=True
                st.rerun()
            else: st.error('Contraseña incorrecta.')
    st.stop()
if st.sidebar.button('Cerrar sesión'):
    st.session_state.clear(); st.rerun()
import storage, json
url=str(secret('DATABASE_URL')).strip()
try:
    storage.init(url)
except Exception:
    st.error('No se pudo inicializar el almacenamiento. Revisa DATABASE_URL o los permisos. No se usará una base alternativa automáticamente.')
    st.stop()
def query(sql,args=()):
    return storage.query(sql,args,url)
def send_message(message):
    token=secret('TELEGRAM_TOKEN'); chat=secret('TELEGRAM_CHAT_ID')
    if not token or not chat: return False
    try:
        r=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':message},timeout=15)
        return r.ok and r.json().get('ok') is True
    except (requests.RequestException,ValueError): return False
def cash(n): return '$'+f'{n:,}'.replace(',','.')
st.title('Tiagolibre v1.4')
st.warning('MODO DEMOSTRACIÓN · Datos simulados. Mercado Libre no conectado. El monitor automático solo usa datos ficticios.')
page=st.sidebar.radio('Menú',['Inicio','Mis modelos','Oportunidades','Los más baratos','Historial','Telegram','Alertas','Conexión','Monitor','Almacenamiento'])
models=query('SELECT * FROM models ORDER BY name'); active=[m for m in models if m[2]]
if page=='Inicio':
    a,b,c=st.columns(3); a.metric('Modelos activos',len(active)); b.metric('Oportunidades simuladas',query('SELECT COUNT(*) FROM offers WHERE date IS NOT NULL')[0][0]); c.metric('Mercado Libre','Pendiente')
    if st.button('Simular nuevas publicaciones'):
        for name,limit,_ in active:
            query('INSERT INTO offers(id,model,price,date) VALUES(?,?,?,?)',(uuid.uuid4().hex,name,round(limit*random.uniform(.55,1.15)/1000)*1000,datetime.datetime.now(datetime.timezone.utc).isoformat()))
        st.success('Publicaciones ficticias generadas. Consulta Oportunidades.')
    st.caption('Las simulaciones no envían mensajes automáticamente.')
elif page=='Mis modelos':
    for name,price,on in models:
        with st.form('edit'+name):
            st.write(name); a,b,c=st.columns(3); p=a.number_input('Máximo COP',min_value=1000,value=price,step=10000); enabled=b.checkbox('Activo',value=bool(on)); delete=c.checkbox('Eliminar')
            if st.form_submit_button('Guardar'):
                if delete: query('DELETE FROM models WHERE name=?',(name,))
                else: query('UPDATE models SET price=?,active=? WHERE name=?',(p,int(enabled),name))
                st.rerun()
    with st.form('new'):
        n=st.text_input('Nuevo modelo'); p=st.number_input('Precio máximo COP',min_value=1000,value=1000000,step=10000)
        if st.form_submit_button('Agregar'):
            if not n.strip() or 'mini' in n.lower() or any(n.strip().lower()==m[0].lower() for m in models): st.error('Nombre vacío, Mini o duplicado.')
            else: query('INSERT INTO models VALUES(?,?,1)',(n.strip(),p)); st.rerun()
elif page in ('Oportunidades','Los más baratos'):
    for n,p,_ in active:
        st.subheader(n)
        rows=query('SELECT price,date FROM offers WHERE date IS NOT NULL AND model=? AND price<=? ORDER BY '+('price ASC LIMIT 5' if page=='Los más baratos' else 'date DESC'),(n,p))
        if not rows: st.caption('Sin resultados simulados.')
        for i,(price,date) in enumerate(rows): st.write(('🏆 ' if i==0 and page=='Los más baratos' else '')+cash(price)+' · '+cash(p-price)+' bajo el límite · '+date[:19])
elif page=='Historial':
    import pandas as pd
    rows=query('SELECT model,price,date FROM offers WHERE date IS NOT NULL ORDER BY date'); df=pd.DataFrame(rows,columns=['Modelo','Precio COP','Fecha UTC']); st.dataframe(df,use_container_width=True)
    if not df.empty: st.line_chart(df.pivot_table(index='Fecha UTC',columns='Modelo',values='Precio COP'))
    st.download_button('Exportar CSV',df.to_csv(index=False),'historial_demo.csv')
elif page=='Telegram':
    token=secret('TELEGRAM_TOKEN'); chat=secret('TELEGRAM_CHAT_ID')
    if token and chat: st.success('Credenciales configuradas. Envía una prueba para verificar la conexión.')
    else: st.warning('Configura TELEGRAM_TOKEN y TELEGRAM_CHAT_ID en Streamlit Secrets.')
    if st.button('Enviar alerta de prueba',disabled=not(token and chat)):
        try:
            r=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':'Tiagolibre v1.4 | PRUEBA SIMULADA: iPhone 13 por $790.000 COP. No es una publicación real.'},timeout=15)
            if r.ok and r.json().get('ok'): st.success('Mensaje enviado.')
            else: st.error(f'Telegram rechazó la solicitud (HTTP {r.status_code}). Revisa tus credenciales.')
        except requests.RequestException: st.error('No se pudo conectar con Telegram.')
elif page=='Alertas':
    st.warning('Solo simulación. El envío requiere pulsar el botón.')
    enabled=st.checkbox('Permitir alertas simuladas',value=bool(query("SELECT 1 FROM settings WHERE key='demo_alerts' AND value='1'")))
    query("INSERT OR REPLACE INTO settings VALUES('demo_alerts',?)",(str(int(enabled)),))
    if st.button('Enviar oportunidades simuladas pendientes',disabled=not enabled):
        rows=query('SELECT o.id,o.model,o.price,m.price FROM offers o JOIN models m ON m.name=o.model WHERE o.date IS NOT NULL AND substr(o.id,1,10)<>? AND m.active=1 AND o.price<=m.price AND NOT EXISTS (SELECT 1 FROM alerts a WHERE a.id=o.id) ORDER BY o.date LIMIT 20', ('auto-demo-',))
        count=0
        for oid,name,price,limit in rows:
            previous=query('SELECT MIN(price) FROM alerts WHERE model=?',(name,))[0][0]
            kind='Nuevo mínimo notificado' if previous is None or price<previous else 'Oportunidad'
            if not send_message(f'TIAGOLIBRE · SIMULACIÓN\n{kind}\n{name}: {cash(price)} COP\nBajo límite: {cash(limit-price)} COP\nNo es una publicación real.'):
                st.error('Envío fallido. Revisa Telegram.'); break
            query('INSERT OR IGNORE INTO alerts VALUES(?,?,?,?,?)',(oid,name,price,datetime.datetime.now(datetime.timezone.utc).isoformat(),kind)); count+=1
        st.info(f'Alertas enviadas: {count}')
    st.dataframe(query('SELECT model,price,date,kind FROM alerts ORDER BY date DESC'),column_config={0:'Modelo',1:'Precio',2:'Fecha',3:'Tipo'})
elif page=='Conexión':
    st.info('Mercado Libre: pendiente de credenciales y permisos. OAuth todavía no implementado.')
    st.caption('Frecuencia deseada para el futuro monitor (no activa búsquedas).')
    current=query("SELECT value FROM settings WHERE key='interval'")
    interval=st.number_input('Segundos',min_value=60,value=int(current[0][0]) if current else 60,step=60)
    if st.button('Guardar intervalo'): query("INSERT OR REPLACE INTO settings VALUES('interval',?)",(str(interval),)); st.success('Preferencia guardada.')

elif page=='Monitor':
    st.subheader('Motor independiente · simulación')
    settings=dict(query('SELECT key,value FROM settings'))
    st.write('Último contacto UTC:',settings.get('worker_heartbeat','Sin contacto'))
    st.write('Estado informado:',settings.get('worker_status','Sin iniciar'))
    st.caption('El botón solo guarda una preferencia; no inicia el proceso externo. Máximo una alerta ficticia por ciclo.')
    enabled=st.checkbox('Autorizar simulación automática y alertas',value=settings.get('worker_demo')=='1',disabled=not url)
    if st.button('Guardar estado del monitor',disabled=not url):
        query("INSERT OR REPLACE INTO settings VALUES('worker_demo',?)",(str(int(enabled)),)); st.rerun()
    st.info('Para ejecutar el motor instala worker.py en un servicio independiente. Mercado Libre sigue pendiente.')
else:
    st.subheader('Almacenamiento y copias de seguridad')
    st.info('PostgreSQL en la nube' if url else 'SQLite local: puede perderse al reiniciar el alojamiento.')
    st.download_button('Descargar copia JSON',json.dumps(storage.snapshot(url),ensure_ascii=False,default=str), 'tiagolibre_backup.json','application/json')
    st.warning('Restaurar reemplaza todos los modelos, ofertas, ajustes y alertas de la base activa. Descarga una copia antes.')
    upload=st.file_uploader('Copia JSON de Tiagolibre',type=['json'])
    confirm=st.checkbox('Confirmo reemplazar los datos de la base activa')
    if st.button('Restaurar copia',disabled=not(upload and confirm)):
        try:
            storage.restore(json.load(upload),url)
            st.success('Copia restaurada.'); st.rerun()
        except Exception: st.error('No se pudo restaurar la copia. La transacción se revirtió.')
