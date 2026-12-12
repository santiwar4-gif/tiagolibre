import streamlit as st
import hmac, sqlite3, os, random, datetime, uuid, requests
import secrets, hashlib, base64, time
from urllib.parse import urlencode, urlsplit, parse_qs
st.set_page_config(page_title='Tiagolibre v1.6',page_icon='📱',layout='wide')
def secret(k):
    try: return st.secrets.get(k,'')
    except Exception: return ''
if 'code' in st.query_params or 'error' in st.query_params:
    st.info('Retorno de Mercado Libre: copia la URL de esta pestaña y vuelve a la pestaña original de Tiagolibre para completar la conexión. No compartas la URL.')
    st.stop()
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
st.title('Tiagolibre v1.6')
st.warning('MODO DEMOSTRACIÓN · Datos simulados. Las ofertas y el monitor automático siguen siendo ficticios. OAuth es una prueba independiente.')
page=st.sidebar.radio('Menú',['Inicio','Mis modelos','Oportunidades','Los más baratos','Historial','Telegram','Alertas','Conexión','Monitor','Almacenamiento'])
models=query('SELECT * FROM models ORDER BY name'); active=[m for m in models if m[2]]
if page=='Inicio':
    a,b,c=st.columns(3); a.metric('Modelos activos',len(active)); b.metric('Oportunidades simuladas',query('SELECT COUNT(*) FROM offers WHERE date IS NOT NULL')[0][0]); c.metric('Mercado Libre','Autorizado en sesión' if st.session_state.get('ml_tokens') else 'Pendiente')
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
            r=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':'Tiagolibre v1.6 | PRUEBA SIMULADA: iPhone 13 por $790.000 COP. No es una publicación real.'},timeout=15)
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
    st.subheader('Mercado Libre · OAuth 2.0 + PKCE')
    client_id=str(secret('ML_CLIENT_ID')).strip()
    client_secret=str(secret('ML_CLIENT_SECRET')).strip()
    redirect=str(secret('ML_REDIRECT_URI')).strip()
    if not all((client_id,client_secret,redirect)):
        st.warning('Configura ML_CLIENT_ID, ML_CLIENT_SECRET y ML_REDIRECT_URI en Secrets.')
    else:
        def exchange(payload):
            try:
                r=requests.post('https://api.mercadolibre.com/oauth/token',data=payload,timeout=20,allow_redirects=False)
                if not r.ok:
                    st.error(f'Mercado Libre rechazó la autorización (HTTP {r.status_code}).')
                    return False
                data=r.json()
                if not data.get('access_token'):
                    st.error('Respuesta sin token de acceso.'); return False
                st.session_state.ml_tokens=data
                st.session_state.ml_expiry=time.time()+int(data.get('expires_in',0))
                return True
            except (requests.RequestException,ValueError):
                st.error('No se pudo completar la comunicación con Mercado Libre.'); return False
        if st.button('Preparar autorización nueva'):
            verifier=secrets.token_urlsafe(64)
            state=secrets.token_urlsafe(32)
            challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
            st.session_state.ml_pending={'verifier':verifier,'state':state,'created':time.time(),'url':'https://auth.mercadolibre.com.co/authorization?'+urlencode({'response_type':'code','client_id':client_id,'redirect_uri':redirect,'state':state,'code_challenge':challenge,'code_challenge_method':'S256'})}
        pending=st.session_state.get('ml_pending')
        if pending:
            st.markdown('[Autorizar Mercado Libre en otra pestaña]('+pending['url']+')')
            st.caption('Mantén esta pestaña abierta. Abre el enlace en otra pestaña. Tras autorizar, copia la URL completa de retorno y pégala aquí, en la pestaña original. No la compartas.')
            with st.form('ml_callback',clear_on_submit=True):
                callback=st.text_input('URL de retorno',type='password')
                submit=st.form_submit_button('Completar conexión')
            if submit:
                try:
                    actual=urlsplit(callback.strip()); expected=urlsplit(redirect)
                    params=parse_qs(actual.query)
                    valid=(actual.scheme,actual.netloc,actual.path)==(expected.scheme,expected.netloc,expected.path) and time.time()-pending['created']<600 and hmac.compare_digest(params.get('state',[''])[0],pending['state']) and bool(params.get('code',[''])[0])
                except ValueError: valid=False
                if not valid: st.error('Retorno inválido, expirado o sin código. Prepara una autorización nueva.')
                else:
                    st.session_state.pop('ml_pending',None)
                    if exchange({'grant_type':'authorization_code','client_id':client_id,'client_secret':client_secret,'code':params['code'][0],'redirect_uri':redirect,'code_verifier':pending['verifier']}):
                        st.success('Autorización obtenida.'); st.rerun()
        tokens=st.session_state.get('ml_tokens')
        if tokens:
            st.success('Autorización obtenida en esta sesión.')
            if st.button('Renovar autorización'):
                if not tokens.get('refresh_token'): st.error('No hay token de renovación. Autoriza nuevamente.')
                elif exchange({'grant_type':'refresh_token','client_id':client_id,'client_secret':client_secret,'refresh_token':tokens['refresh_token']}): st.rerun()
            if st.button('Probar acceso a la API'):
                if time.time()>=st.session_state.get('ml_expiry',0):
                    st.warning('Token vencido. Renueva la autorización.')
                else:
                    for label,endpoint,params in [('Identidad','https://api.mercadolibre.com/users/me',{}),('Búsqueda Colombia','https://api.mercadolibre.com/sites/MCO/search',{'q':'iphone 13','condition':'used','limit':1})]:
                        try:
                            r=requests.get(endpoint,params=params,headers={'Authorization':'Bearer '+tokens['access_token']},timeout=15,allow_redirects=False)
                            st.write(f'{label}: HTTP {r.status_code}')
                            if r.ok and label=='Búsqueda Colombia': st.write('Resultados informados:',r.json().get('paging',{}).get('total','No informado'))
                        except (requests.RequestException,ValueError): st.error(f'{label}: error de comunicación.')
            if st.button('Desconectar sesión local'):
                for k in ('ml_tokens','ml_expiry','ml_pending'): st.session_state.pop(k,None)
                st.rerun()
        st.info('Los tokens se conservan únicamente en esta sesión. No se guardan en copias ni en Supabase. La renovación es manual; el motor sigue en simulación.')

elif page=='Monitor':
    st.subheader('Motor Supabase Cron · simulación')
    settings=dict(query('SELECT key,value FROM settings'))
    st.write('Última ejecución UTC:',settings.get('monitor_last_run') or 'Sin contacto')
    st.write('Modo:',settings.get('monitor_mode','Sin configurar'))
    st.write('Intervalo configurado:',settings.get('monitor_interval','60'),'segundos')
    enabled=st.checkbox('Habilitar procesamiento automático',value=settings.get('monitor_enabled')=='1',disabled=not url)
    if st.button('Guardar estado del monitor',disabled=not url):
        query("UPDATE settings SET value=? WHERE key='monitor_enabled'",(str(int(enabled)),)); st.rerun()
    st.caption('Pausar evita el procesamiento, pero Cron continúa invocando la función. Para detener las invocaciones, desactiva el job en Supabase.')
    if url:
        try:
            rows=query('SELECT started_at,status,models_checked,offers_found,alerts_sent FROM monitor_runs ORDER BY id DESC LIMIT 20')
            import pandas as pd
            st.dataframe(pd.DataFrame(rows,columns=['Inicio UTC','Estado','Modelos','Ofertas ficticias','Alertas']),use_container_width=True)
        except Exception: st.warning('No se pudo consultar monitor_runs. Revisa permisos de la base.')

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
