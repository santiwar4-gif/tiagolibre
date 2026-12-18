"""Read-only dashboard for the synchronized local simulation."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import json
import pandas as pd
import streamlit as st

SOURCE = 'simulacion_local'

def local_time(value):
    if value is None or pd.isna(value): return 'Sin registro'
    dt = pd.Timestamp(value)
    if dt.tzinfo is None: dt = dt.tz_localize('UTC')
    return dt.tz_convert('America/Bogota').strftime('%d/%m/%Y %H:%M:%S')

def commercial(value):
    if isinstance(value, str):
        try: value = json.loads(value)
        except ValueError: return {}
    return value if isinstance(value, dict) else {}

def eligible(rows):
    return [r for r in rows if r['active'] and r['commercial'].get('estado') in ('OPORTUNIDAD','CANDIDATO')]

def render(query, cash, url):
    st.warning('SIMULACIÓN LOCAL · No son ofertas reales de Mercado Libre. Ganancias brutas, sin gastos.')
    if not url:
        st.info('Smart Monitor requiere la base de datos Supabase configurada.'); return
    st.button('Actualizar datos', key='sm81_refresh', use_container_width=True)
    try:
        status = query('SELECT receiver_version,last_scan,last_sync,publications,events,alerts_sent,alerts_review FROM public.th_monitor_status WHERE source=?',(SOURCE,))
        if not status:
            st.info('Todavía no hay sincronizaciones. Comprueba el receptor V8.0.'); return
        version,scan,sync,np,ne,ns,nr = status[0]
        rows = query('SELECT publication_id,model,capacity,battery,condition,price,commercial,active,last_seen FROM public.th_monitor_publications WHERE source=? ORDER BY price,publication_id',(SOURCE,))
    except Exception:
        st.error('No se pudo consultar Smart Monitor. Revisa conexión, tablas y permisos de lectura.'); return
    pubs = [dict(zip(('id','model','capacity','battery','condition','price','commercial','active','last_seen'),r)) for r in rows]
    for r in pubs: r['commercial'] = commercial(r['commercial'])
    age = (pd.Timestamp.now(tz='UTC') - pd.Timestamp(sync)).total_seconds() if sync else float('inf')
    if 0 <= age <= 180: st.success('Sincronización reciente')
    else: st.warning('Sincronización atrasada o sin confirmar. El receptor podría estar desconectado.')
    st.caption(f'Receiver {version} · Última sincronización: {local_time(sync)} · Último escaneo: {local_time(scan)} (Colombia)')
    st.markdown(f'<div class="tl-metrics">'+''.join(f'<div class="tl-metric"><small>{label}</small><strong>{int(n)}</strong></div>' for label,n in [('Publicaciones',np),('Eventos',ne),('Alertas enviadas',ns),('En revisión',nr)])+'</div>',unsafe_allow_html=True)
    tab,top,history,alerts = st.tabs(['Oportunidades','Top 5','Historial','Alertas'])
    with tab:
        models = sorted({r['model'] for r in pubs})
        model = st.selectbox('Modelo',['Todos']+models,key='sm81_model')
        a,b = st.columns(2)
        ceiling = a.number_input('Precio máximo COP',min_value=0,value=0,step=50000,key='sm81_price',help='0 = sin límite')
        battery = b.slider('Batería mínima %',0,100,75,key='sm81_battery')
        profit = st.number_input('Ganancia mínima COP',min_value=0,value=100000,step=10000,key='sm81_profit')
        only = st.checkbox('Solo oportunidades y candidatos activos',True,key='sm81_only')
        filtered = eligible(pubs) if only else pubs
        filtered = [r for r in filtered if (model=='Todos' or r['model']==model) and (not ceiling or r['price']<=ceiling) and (r['battery'] is not None and r['battery']>=battery or battery==0) and (profit==0 or (r['commercial'].get('ganancia_bruta_estimada') is not None and r['commercial']['ganancia_bruta_estimada']>=profit))]
        st.caption(f'{len(filtered)} resultados · Ordenados por precio')
        for r in filtered[:100]:
            c=r['commercial']; gain=c.get('ganancia_bruta_estimada')
            with st.container(border=True):
                st.write(r['model']+' · '+(r['capacity'] or 'Capacidad pendiente'))
                st.caption(f"{r['id']} · Batería: {r['battery'] if r['battery'] is not None else 'Pendiente'} · {r['condition']} · {'Activo' if r['active'] else 'No visto en último escaneo'}")
                x,y=st.columns(2); x.metric('Precio',cash(r['price'])); y.metric('Ganancia bruta',cash(gain) if gain is not None else 'Pendiente')
                st.caption(c.get('estado','Sin evaluación') + (f" · Rentabilidad bruta: {gain/r['price']:.2%}" if gain is not None else ''))
        if not filtered: st.info('No hay publicaciones con estos filtros.')
        if len(filtered)>100: st.caption('Se muestran las primeras 100 publicaciones.')
    with top:
        groups={}
        for r in eligible(pubs):
            group=groups.setdefault(r['model'],[])
            if len(group)<5: group.append({'ID':r['id'],'Precio COP':r['price'],'Batería %':r['battery'],'Ganancia bruta COP':r['commercial'].get('ganancia_bruta_estimada')})
        for model,items in groups.items():
            st.subheader(model); st.dataframe(pd.DataFrame(items),hide_index=True,use_container_width=True)
        if not groups: st.info('No hay candidatos activos.')
    with history:
        if pubs:
            pid=st.selectbox('Publicación',[r['id'] for r in pubs],key='sm81_history')
            try:
                events=query('SELECT event_id,event,old_price,new_price,created_at FROM public.th_monitor_events WHERE source=? AND publication_id=? ORDER BY event_id DESC LIMIT 200',(SOURCE,pid))
                if events:
                    df=pd.DataFrame(events,columns=['Evento ID','Tipo','Anterior COP','Nuevo COP','Fecha'])
                    chart=df.iloc[::-1].set_index('Evento ID')['Nuevo COP']; st.line_chart(chart)
                    df['Fecha']=df['Fecha'].map(local_time); st.dataframe(df,hide_index=True,use_container_width=True)
                    st.caption('Últimos 200 eventos de la publicación seleccionada.')
                else: st.info('Sin eventos.')
            except Exception: st.error('No se pudo consultar el historial.')
    with alerts:
        try:
            data=query('SELECT event_id,status,attempts,sent_at FROM public.th_monitor_alerts WHERE source=? ORDER BY event_id DESC LIMIT 200',(SOURCE,))
            df=pd.DataFrame(data,columns=['Evento ID','Estado','Intentos','Enviado'])
            df['Enviado']=df['Enviado'].map(local_time)
            st.dataframe(df,hide_index=True,use_container_width=True)
            st.caption('Últimas 200 alertas. En revisión significa entrega incierta; no se reenvía desde este panel.')
        except Exception: st.error('No se pudieron consultar las alertas.')
