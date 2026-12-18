import streamlit as st
import hmac, sqlite3, os, random, datetime, uuid, requests
import secrets, hashlib, base64, time
from urllib.parse import urlencode, urlsplit, parse_qs
import branding
import smart_connection
import smart_sources
import smart_session
import monitor_discovery
st.set_page_config(page_title=branding.NAME+' v'+branding.VERSION,page_icon=branding.LOGO,layout='wide',initial_sidebar_state='collapsed')
import ui
ui.style()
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
    st.image(branding.LOGO,width=100)
    st.title(branding.NAME)
    st.caption(branding.TAGLINE)
    with st.form('login'):
        entered=st.text_input('Contraseña de TiagoHub',type='password')
        if st.form_submit_button('Ingresar'):
            if hmac.compare_digest(entered.encode(),password.encode()):
                st.session_state.authenticated=True
                st.rerun()
            else: st.error('Contraseña incorrecta.')
    st.stop()
import storage, json
url=str(secret('DATABASE_URL')).strip()
try:
    if not st.session_state.get("tl_storage_ready_44"):
        storage.init(url)
        st.session_state["tl_storage_ready_44"]=True
except Exception:
    st.error('No se pudo inicializar el almacenamiento. Revisa DATABASE_URL o los permisos. No se usará una base alternativa automáticamente.')
    st.stop()
def query(sql,args=()):
    start=time.perf_counter()
    try:
        return storage.query(sql,args,url)
    finally:
        stats=st.session_state.setdefault("tl_query_stats",[])
        stats.append(round((time.perf_counter()-start)*1000,1))
        del stats[:-100]
def send_message(message):
    token=secret('TELEGRAM_TOKEN'); chat=secret('TELEGRAM_CHAT_ID')
    if not token or not chat: return False
    try:
        r=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':message},timeout=15)
        return r.ok and r.json().get('ok') is True
    except (requests.RequestException,ValueError,TypeError): return False
def cash(n): return '$'+f'{n:,}'.replace(',','.')
page=ui.navigation()
st.title('Mi negocio hoy' if page=='Inicio' else ui.LABELS[page])
if page in ('Oportunidades','Los más baratos','Historial','Alertas','Monitor','Conexión'):
    st.warning('Búsqueda y monitor de Mercado Libre en simulación. OAuth es una prueba independiente.')
models=[]; active=[]; commercial={}
if page in ('Inicio','Mis modelos','Rentabilidad','Inventario','Negociaciones','Oportunidades','Los más baratos','Alertas','Monitor','Conexión','Historial'):
    model_rows=query('SELECT name,price,active,buy_ideal,buy_max,resale_min,resale_max FROM models ORDER BY name')
    models=[r[:3] for r in model_rows]; active=[m for m in models if m[2]]
    commercial={r[0]:r[3:] for r in model_rows}
def evaluate(name,price,limit):
    lo,hi,sl,sh=commercial.get(name,(None,)*4)
    if not all(isinstance(x,int) and x>0 for x in (lo,hi,sl,sh)) or lo>hi or sl>sh:
        return 'Precios comerciales pendientes'
    status='Fuera del límite' if price>limit else 'Excelente oportunidad' if price<=lo else 'Buena oportunidad' if price<=hi else 'Negociable'
    return f'{status} | Oferta inicial: {cash(min(price,lo))} | Máximo a pagar: {cash(hi)} | Reducción mínima: {cash(max(0,price-hi))} ({max(0,price-hi)/max(price,1):.1%}) | Ganancia bruta potencial: {cash(sl-min(price,hi))} a {cash(sh-min(price,lo))}'
if page=='Crear nuevo':
    import productivity
    productivity.create(query,cash,ui.navigate)
elif page=='Smart Monitor':
    import smart_dashboard
    smart_dashboard.render(query,cash,url)
elif page=='Inicio':
    import dashboard
    dashboard.render(query,cash,active,ui.navigate)
    with st.expander('Estado de Mercado Libre'):
        st.write('OAuth:', 'Autorizado en sesión' if st.session_state.get('ml_tokens') else 'Pendiente')
        st.caption('Las publicaciones y el monitor siguen en simulación.')
    if st.checkbox('Mostrar herramientas de prueba') and st.button('Simular nuevas publicaciones'):
        for name,limit,_ in active:
            query('INSERT INTO offers(id,model,price,date) VALUES(?,?,?,?)',(uuid.uuid4().hex,name,round(limit*random.uniform(.55,1.15)/1000)*1000,datetime.datetime.now(datetime.timezone.utc).isoformat()))
        st.success('Publicaciones ficticias generadas. Consulta Oportunidades.')
    st.caption('Las simulaciones no envían mensajes automáticamente.')
elif page in ('Mi día','Control financiero','Inteligencia de precios','Buscar','Procesos'):
    import workflow
    if page=='Mi día': workflow.tasks(query,cash)
    elif page=='Control financiero': workflow.finance(query,cash)
    elif page=='Inteligencia de precios': workflow.pricing(query,cash)
    elif page=='Buscar': workflow.search(query)
    else: workflow.metrics(query)
elif page=='Mis modelos':
    for name,price,on in models:
        with st.form('edit'+name):
            st.write(name); a,b,c=st.columns(3); p=a.number_input('Máximo COP',min_value=1000,value=price,step=10000); enabled=b.checkbox('Activo',value=bool(on)); delete=c.checkbox('Eliminar')
            lo,hi,sl,sh=commercial.get(name,(None,)*4)
            d,e,f,g=st.columns(4)
            lo=d.number_input('Compra ideal',min_value=0,value=lo or 0,step=10000)
            hi=e.number_input('Compra máxima',min_value=0,value=hi or 0,step=10000)
            sl=f.number_input('Reventa mínima',min_value=0,value=sl or 0,step=10000)
            sh=g.number_input('Reventa máxima',min_value=0,value=sh or 0,step=10000)
            if st.form_submit_button('Guardar'):
                if delete: query('DELETE FROM models WHERE name=?',(name,))
                elif any((lo,hi,sl,sh)) and not (0<lo<=hi<=p and 0<sl<=sh): st.error('Completa los cuatro precios y verifica los rangos. Compra máxima no debe superar el límite de búsqueda.')
                else: query('UPDATE models SET price=?,active=?,buy_ideal=?,buy_max=?,resale_min=?,resale_max=? WHERE name=?',(p,int(enabled),lo or None,hi or None,sl or None,sh or None,name)); st.rerun()
                if delete: st.rerun()
    with st.form('new'):
        n=st.text_input('Nuevo modelo'); p=st.number_input('Precio máximo COP',min_value=1000,value=1000000,step=10000)
        if st.form_submit_button('Agregar'):
            if not n.strip() or 'mini' in n.lower() or any(n.strip().lower()==m[0].lower() for m in models): st.error('Nombre vacío, Mini o duplicado.')
            else: query('INSERT INTO models(name,price,active) VALUES(?,?,1)',(n.strip(),p)); st.rerun()
elif page=='Rentabilidad':
    st.subheader('Evaluador de negociación')
    if not models: st.info('Agrega un modelo primero.')
    else:
        name=st.selectbox('Modelo',[m[0] for m in models])
        limit=next(m[1] for m in models if m[0]==name)
        lo,hi,sl,sh=commercial[name]
        published=st.number_input('Precio publicado',min_value=1,value=limit,step=10000,key='pub'+name)
        st.write(evaluate(name,published,limit))
        purchase=st.number_input('Precio negociado estimado',min_value=1,value=min(published,lo or published),step=10000,key='buy'+name)
        sale=st.number_input('Reventa estimada',min_value=0,value=(sl+sh)//2 if sl and sh else 0,step=10000,key='sale'+name)
        costs=st.number_input('Gastos adicionales',min_value=0,value=0,step=5000)
        a,b,c=st.columns(3); a.metric('Inversión',cash(purchase+costs)); b.metric('Ganancia estimada',cash(sale-purchase-costs)); c.metric('Rentabilidad',f'{(sale-purchase-costs)/(purchase+costs):.2%}')
        st.caption('Estimación condicionada a la negociación y venta. No verifica estado del equipo.')
elif page=='Notificaciones':
    import seller
    seller.agenda(query,send_message)
elif page=='Compradores':
    import seller
    seller.render(query,url,cash,send_message)
elif page=='Agenda':
    import seller
    seller.agenda(query,send_message)
elif page=='Perfil comercial':
    import seller
    seller.settings(query)
elif page=='Multimedia':
    import gallery
    gallery.storage_panel(query,secret)
elif page=='Publicaciones':
    import publications
    publications.render(query,cash)
elif page=='Ventas':
    import finance
    finance.sales(query,url,cash)
elif page=='Finanzas':
    import finance
    finance.finances(query,cash)
elif page=='Estadísticas':
    import analytics
    analytics.render(query,cash)
elif page=='Envíos':
    import tracking
    tracking.render(query,url,cash,ui.navigate,send_message)
elif page=='Devoluciones':
    import protect
    protect.render(query,url,cash)
elif page=='Seguridad IMEI':
    import security
    security.render(query)
elif page=='Inspección':
    import inspection
    inspection.render(query,cash)
elif page=='Inventario':
    import inventory
    import equipment
    equipment.render(query,url,cash,models,commercial,send_message,secret)
elif page=='Negociaciones':
    import negotiations
    negotiations.render(query,models,commercial,cash)
elif page in ('Oportunidades','Los más baratos'):
    for n,p,_ in active:
        st.subheader(n)
        rows=query('SELECT price,date FROM offers WHERE date IS NOT NULL AND model=? AND price<=? ORDER BY '+('price ASC LIMIT 5' if page=='Los más baratos' else 'date DESC'),(n,p))
        if not rows: st.caption('Sin resultados simulados.')
        for i,(price,date) in enumerate(rows): st.write(('🏆 ' if i==0 and page=='Los más baratos' else '')+cash(price)+' · '+cash(p-price)+' bajo el límite · '+date[:19]); st.caption(evaluate(n,price,p))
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
            r=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':'Tiagolibre v4.1.1 | PRUEBA SIMULADA: iPhone 13 por $790.000 COP. No es una publicación real.'},timeout=15)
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
            if not send_message(f'TIAGOLIBRE · SIMULACIÓN\n{kind}\n{name}: {cash(price)} COP\nBajo límite: {cash(limit-price)} COP\n{evaluate(name,price,limit)}\nNo es una publicación real.'):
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
        manager=None
        def apply_session(data):
            for k in ('ml_tokens','ml_expiry'): st.session_state.pop(k,None)
            if data:
                st.session_state.ml_tokens=data['tokens']
                st.session_state.ml_expiry=data['expiry']
        try:
            manager=smart_session.Session(url,str(secret('ML_TOKEN_KEY')),client_id,client_secret)
            apply_session(manager.transaction('load'))
        except smart_session.SessionError as e:
            manager=None; apply_session(None); st.warning(str(e))
        except Exception:
            manager=None; apply_session(None); st.warning('Inicialización de sesión: '+type(e).__name__)
        def exchange(payload):
            try:
                if manager is None: return False
                apply_session(manager.transaction('authorize',payload))
                for k in ('ml485_results','ml486_records','ss_catalog','md_report'): st.session_state.pop(k,None)
                return True
            except smart_session.SessionError as e: st.error(str(e))
            except Exception: st.error('No se pudo guardar la conexión segura. Revisa la configuración antes de autorizar otra vez.')
            return False
        if st.button('Preparar autorización nueva',disabled=manager is None):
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
            st.success('Conexión persistente recuperada.')
            if st.button('Renovar autorización'):
                try:
                    apply_session(manager.transaction('load',force=True)); st.rerun()
                except Exception: st.error('No se pudo renovar. Revisa la conexión o autoriza nuevamente.')
            smart_connection.render(st,tokens,st.session_state.get('ml_expiry',0),client_secret,commercial)
            monitor_discovery.render(st,tokens,st.session_state.get('ml_expiry',0),client_secret)
        if manager and st.button('Eliminar conexión guardada'):
            try: manager.transaction('delete')
            except Exception: st.error('No se pudo eliminar la conexión.')
            else:
                for k in ('ml_tokens','ml_expiry','ml_pending','ml485_results','ml486_records','ss_catalog','md_report'): st.session_state.pop(k,None)
                st.rerun()
        smart_sources.render(st,query,models,commercial,st.session_state.get('ml_tokens'),st.session_state.get('ml_expiry',0),client_secret)
        st.info('Los tokens se guardan cifrados en una tabla privada. Se recuperan y renuevan al abrir Conectar Mercado Libre. El monitor sigue en simulación. Eliminar la conexión local no revoca el permiso en Mercado Libre.')

elif page in ('Rotación','Reinversión','Auditoría'):
    import experience
    experience.render(page,query,cash)
elif page=='Edición rápida':
    import optimization
    optimization.quick(query)
elif page=='Optimización':
    import optimization
    optimization.performance()
    import productivity
    productivity.benchmark(query)
    optimization.media_panel(query)
    import experience
    experience.thumbnails(query,secret)
    optimization.backup_panel(url,secret)
elif page=='Diagnóstico':
    import diagnostics
    diagnostics.render(query,url,secret)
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
    if st.button('Preparar copia JSON'):
        st.session_state['tl_backup']=json.dumps(storage.snapshot(url),ensure_ascii=False,default=str)
    if 'tl_backup' in st.session_state:
        st.download_button('Descargar copia JSON',st.session_state['tl_backup'],'tiagolibre_backup.json','application/json')
        if st.button('Descartar copia preparada'):
            st.session_state.pop('tl_backup',None); st.rerun()
    st.warning('Restaurar reemplaza todos los modelos, ofertas, ajustes, alertas y negociaciones incluidas en la copia de la base activa. Descarga una copia antes.')
    upload=st.file_uploader('Copia JSON de Tiagolibre',type=['json'])
    confirm=st.checkbox('Confirmo reemplazar los datos de la base activa')
    if st.button('Restaurar copia',disabled=not(upload and confirm)):
        try:
            storage.restore(json.load(upload),url)
            st.success('Copia restaurada.'); st.rerun()
        except Exception: st.error('No se pudo restaurar la copia. La transacción se revirtió.')
