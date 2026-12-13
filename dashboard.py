import datetime
from zoneinfo import ZoneInfo
import streamlit as st
import pandas as pd

def metrics(query):
    initial=int(dict(query('SELECT key,value FROM settings')).get('capital_initial','0'))
    moves=query('SELECT day,kind,amount FROM finance_movements')
    sales=query('SELECT inventory_id,price,fees,cost,sold_date FROM sales')
    inv=query('SELECT id,purchase_price+shipping_cost+repair_cost+other_cost,status FROM inventory')
    sold={r[0] for r in sales}
    sums={k:sum(r[2] for r in moves if r[1]==k) for k in ('Aporte','Retiro','Gasto general','Reembolso compra')}
    available=initial+sums['Aporte']-sums['Retiro']-sums['Gasto general']+sums['Reembolso compra']-sum(r[1] for r in inv if r[0] not in sold)+sum(r[1]-r[2]-r[3] for r in sales)
    active=[r for r in inv if r[0] not in sold and r[2] not in ('Devuelto','Cancelado','Vendido')]
    month=datetime.datetime.now(ZoneInfo('America/Bogota')).strftime('%Y-%m')
    monthly={}
    for _,price,fees,cost,day in sales:
        k=str(day)[:7]; monthly[k]=monthly.get(k,0)+price-fees-cost
    for day,kind,amount in moves:
        if kind=='Gasto general':
            k=str(day)[:7]; monthly[k]=monthly.get(k,0)-amount
    return available,monthly.get(month,0),active,monthly

def render(query,cash,active_models,navigate):
    available,profit,inv,monthly=metrics(query)
    negotiations=query("SELECT model,status FROM negotiations WHERE status NOT IN ('Equipo comprado','Equipo vendido','Rechazada','Cancelada')")
    from html import escape
    cards=[('Capital estimado',cash(available),'#F87171' if available<0 else '#38BDF8'),('Ganancia del mes',cash(profit),'#10B981' if profit>=0 else '#F87171'),('Equipos activos',str(len(inv)),'#F1F5F9'),('Listos para vender',str(sum(r[2]=='Disponible para venta' for r in inv)),'#F1F5F9')]
    st.markdown('<div class="tl-metrics">'+''.join(f'<div class="tl-metric"><small>{escape(label)}</small><strong style="color:{color}">{escape(value)}</strong></div>' for label,value,color in cards)+'</div>',unsafe_allow_html=True)
    with st.expander('Cómo se calculan estos valores'):
        st.caption('Caja estimada según Finanzas. Ganancia de ventas menos gastos generales registrados; no incluye impuestos ni pérdidas por devoluciones no registradas.')
    st.subheader('¿Qué quieres hacer?')
    actions=[('Negociar una compra','Negociaciones'),('Registrar equipo comprado','Inventario'),('Rastrear un envío','Envíos'),('Revisar equipo recibido','Inspección'),('Preparar publicación','Publicaciones'),('Registrar venta','Ventas'),('Compradores','Compradores'),('Agenda de entregas','Agenda')]
    for i in range(0,len(actions),2):
        for col,(label,target) in zip(st.columns(2),actions[i:i+2]):
            col.button(label,key='quick_'+target,on_click=navigate,args=(target,),use_container_width=True)
    pending=query("SELECT COUNT(*) FROM shipments WHERE state='Entregado' AND received IS NULL")[0][0]
    if pending: st.warning(f'{pending} envío(s) entregados pendientes de confirmar recepción.')
    due=query("SELECT COUNT(*) FROM protection WHERE state='En revisión' AND deadline<=?",(datetime.datetime.now(ZoneInfo('America/Bogota')).date().isoformat(),))[0][0]
    if due: st.warning(f'{due} plazo(s) de devolución vencen hoy o ya vencieron. Revisa Devoluciones.')
    alerts=query('SELECT COUNT(*) FROM seller_alerts WHERE sent=0')[0][0]
    if alerts: st.warning(f'{alerts} alerta(s) pendientes de Telegram.')
    st.button('Abrir centro de alertas',on_click=navigate,args=('Notificaciones',),use_container_width=True)
    st.subheader('Rendimiento mensual')
    if monthly:
        st.bar_chart(pd.DataFrame(sorted(monthly.items()),columns=['Mes','Ganancia COP']).set_index('Mes'))
    else: st.info('Aún no hay ventas ni gastos generales registrados.')
    st.subheader('Pendientes comerciales')
    for status in ('En tránsito','Recibido','En revisión técnica','En reparación o mantenimiento'):
        count=sum(r[2]==status for r in inv)
        if count: st.write(f'{status}: {count}')
    if negotiations:
        st.dataframe(pd.DataFrame(negotiations,columns=['Modelo','Estado']),hide_index=True,use_container_width=True)
    else: st.caption('Sin negociaciones abiertas.')
    st.caption(f'Modelos activos: {len(active_models)} · Mercado Libre: búsqueda real aún no habilitada.')
