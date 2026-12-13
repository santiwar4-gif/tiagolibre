import time, statistics
import streamlit as st
import requests

def render(query,url,secret):
    st.caption('Pruebas bajo demanda. No modifican datos ni envían mensajes.')
    st.write('Almacenamiento:', 'Supabase / PostgreSQL' if url else 'SQLite local')
    st.write('Versión: 4.4')
    samples=st.session_state.get('tl_query_stats',[])
    if samples:
        st.metric('Mediana de consultas recientes',f'{statistics.median(samples):.1f} ms')
        st.caption(f'{len(samples)} consultas de esta sesión; incluye espera de conexión. No mide renderizado ni red del celular.')
    if st.button('Comprobar servicios',use_container_width=True):
        results=[]; times=[]
        try:
            for _ in range(3):
                start=time.perf_counter(); query('SELECT 1'); times.append((time.perf_counter()-start)*1000)
            results.append(('Base de datos',f'Conectada · mediana {statistics.median(times):.1f} ms'))
        except Exception: results.append(('Base de datos','Error de conexión'))
        try:
            settings=dict(query('SELECT key,value FROM settings'))
            results.append(('Monitor de compras',f"Modo: {settings.get('monitor_mode','Sin configurar')} · último contacto: {settings.get('monitor_last_run','Sin registro')}"))
        except Exception: results.append(('Monitor de compras','No verificable'))
        token=secret('TELEGRAM_TOKEN'); chat=secret('TELEGRAM_CHAT_ID')
        if token and chat:
            try:
                r=requests.post(f'https://api.telegram.org/bot{token}/getChat',json={'chat_id':chat},timeout=8)
                results.append(('Telegram','Chat accesible; envío no probado' if r.ok and r.json().get('ok') else 'No se pudo acceder al chat'))
            except Exception: results.append(('Telegram','Error de conexión'))
        else: results.append(('Telegram','Sin configurar'))
        results.extend([('Mercado Libre','Búsqueda real no habilitada'),('Rastreo','Manual; API pendiente'),('Monitor de devoluciones','Cron no verificado desde esta pantalla')])
        st.session_state['tl_diagnostics']=results
    for name,value in st.session_state.get('tl_diagnostics',[]):
        st.write(f'**{name}:** {value}')
