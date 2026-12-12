import streamlit as st
import hmac, sqlite3, os, random, datetime, uuid, requests
st.set_page_config(page_title='Tiagolibre v1.2.1',page_icon='📱',layout='wide')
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
@st.cache_resource
def init():
    db=sqlite3.connect(os.getenv('TIAGO_DB','tiagolibre.db'))
    db.executescript('CREATE TABLE IF NOT EXISTS models(name TEXT PRIMARY KEY, price INTEGER, active INTEGER); CREATE TABLE IF NOT EXISTS offers(id TEXT PRIMARY KEY, model TEXT, price INTEGER, date TEXT); CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);')
    cols={r[1] for r in db.execute('PRAGMA table_info(offers)')}
    if 'date' not in cols:
        db.execute('ALTER TABLE offers ADD COLUMN date TEXT')
        # Old real listings are retained but excluded from demo queries.
    if not db.execute("SELECT 1 FROM settings WHERE key='initialized'").fetchone():
        db.executemany('INSERT OR IGNORE INTO models VALUES(?,?,1)', [('iPhone 11',600000),('iPhone 12',700000),('iPhone 13',1000000),('iPhone 14',1200000),('iPhone 15',1700000),('iPhone 15 Pro',2000000),('iPhone 16',2000000)])
        db.execute("INSERT INTO settings VALUES('initialized','1')")
    db.commit(); db.close(); return True
init()
def query(sql,args=()):
    with sqlite3.connect(os.getenv('TIAGO_DB','tiagolibre.db')) as db:
        return db.execute(sql,args).fetchall()
query('CREATE TABLE IF NOT EXISTS alerts(id TEXT PRIMARY KEY, model TEXT, price INTEGER, date TEXT, kind TEXT)')
def send_message(message):
    token=secret('TELEGRAM_TOKEN'); chat=secret('TELEGRAM_CHAT_ID')
    if not token or not chat: return False
    try:
        r=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':message},timeout=15)
        return r.ok and r.json().get('ok') is True
    except (requests.RequestException,ValueError): return False
def cash(n): return '$'+f'{n:,}'.replace(',','.')
st.title('Tiagolibre v1.2.1')
st.warning('MODO DEMOSTRACIÓN · Datos simulados. Mercado Libre no conectado. No hay monitoreo automático real.')
page=st.sidebar.radio('Menú',['Inicio','Mis modelos','Oportunidades','Los más baratos','Historial','Telegram','Alertas','Conexión'])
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
            r=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':'Tiagolibre v1.2.1 | PRUEBA SIMULADA: iPhone 13 por $790.000 COP. No es una publicación real.'},timeout=15)
            if r.ok and r.json().get('ok'): st.success('Mensaje enviado.')
            else: st.error(f'Telegram rechazó la solicitud (HTTP {r.status_code}). Revisa tus credenciales.')
        except requests.RequestException: st.error('No se pudo conectar con Telegram.')
elif page=='Alertas':
    st.warning('Solo simulación. El envío requiere pulsar el botón.')
    enabled=st.checkbox('Permitir alertas simuladas',value=bool(query("SELECT 1 FROM settings WHERE key='demo_alerts' AND value='1'")))
    query("INSERT OR REPLACE INTO settings VALUES('demo_alerts',?)",(str(int(enabled)),))
    if st.button('Enviar oportunidades simuladas pendientes',disabled=not enabled):
        rows=query('SELECT o.id,o.model,o.price,m.price FROM offers o JOIN models m ON m.name=o.model WHERE o.date IS NOT NULL AND m.active=1 AND o.price<=m.price AND NOT EXISTS (SELECT 1 FROM alerts a WHERE a.id=o.id) ORDER BY o.date LIMIT 20')
        count=0
        for oid,name,price,limit in rows:
            previous=query('SELECT MIN(price) FROM alerts WHERE model=?',(name,))[0][0]
            kind='Nuevo mínimo notificado' if previous is None or price<previous else 'Oportunidad'
            if not send_message(f'TIAGOLIBRE · SIMULACIÓN\n{kind}\n{name}: {cash(price)} COP\nBajo límite: {cash(limit-price)} COP\nNo es una publicación real.'):
                st.error('Envío fallido. Revisa Telegram.'); break
            query('INSERT OR IGNORE INTO alerts VALUES(?,?,?,?,?)',(oid,name,price,datetime.datetime.now(datetime.timezone.utc).isoformat(),kind)); count+=1
        st.info(f'Alertas enviadas: {count}')
    st.dataframe(query('SELECT model,price,date,kind FROM alerts ORDER BY date DESC'),column_config={0:'Modelo',1:'Precio',2:'Fecha',3:'Tipo'})
else:
    st.info('Mercado Libre: pendiente de credenciales y permisos. OAuth todavía no implementado.')
    st.caption('Frecuencia deseada para el futuro monitor (no activa búsquedas).')
    current=query("SELECT value FROM settings WHERE key='interval'")
    interval=st.number_input('Segundos',min_value=60,value=int(current[0][0]) if current else 60,step=60)
    if st.button('Guardar intervalo'): query("INSERT OR REPLACE INTO settings VALUES('interval',?)",(str(interval),)); st.success('Preferencia guardada.')
