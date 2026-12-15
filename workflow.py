"""Read-only operational views; existing modules remain authoritative."""
import datetime as dt
import streamlit as st
import pandas as pd
from zoneinfo import ZoneInfo

ACTIVE_RETURN=('Solicitada','Aprobada','Enviada','Reembolso pendiente')
TERMINAL=('Vendido','Devuelto','Cancelado')
def today(): return dt.datetime.now(ZoneInfo('America/Bogota')).date()
def date(v): return dt.date.fromisoformat(str(v)[:10]) if v else None
def open_equipment(oid,tab):
    st.session_state.update(tl_page='Inventario',tl_equipment_id=oid,tl_equipment_tab=tab)
def rows(q):
    return q('''SELECT i.id,i.model,i.capacity,i.status,i.purchase_date,
    i.purchase_price+i.shipping_cost+i.repair_cost+i.other_cost,i.resale_price,
    p.received,p.deadline,p.state,s.sold_date,s.price,s.cost,s.fees,
    (SELECT MIN(created) FROM inspections WHERE inventory_id=i.id),
    (SELECT MIN(updated) FROM publications WHERE inventory_id=i.id AND state='Publicada'),
    (SELECT COUNT(*) FROM commercial_media WHERE inventory_id=i.id),
    (SELECT COALESCE(SUM(amount),0) FROM protection_refunds WHERE inventory_id=i.id)
    FROM inventory i LEFT JOIN protection p ON p.inventory_id=i.id LEFT JOIN sales s ON s.inventory_id=i.id ORDER BY i.created_at DESC''')
def step(r):
    if r[10] or r[3] in TERMINAL: return None
    if r[9] in ACTIVE_RETURN: return 'Devolución'
    if r[3] in ('Comprado','En tránsito'): return 'Envío'
    if not r[14] or r[3] not in ('Disponible para venta','Reservado'): return 'Inspección'
    if not r[16]: return 'Fotos'
    if not r[15]: return 'Publicación'
    return 'Compradores' if r[3]!='Reservado' else 'Venta'
def tasks(q,cash):
    data=rows(q); pending=[]
    for r in data:
        nxt=step(r)
        if not nxt: continue
        if r[9]=='En revisión' and r[8]:
            days=(date(r[8])-today()).days
            if days<=2: pending.append((0,r,'Devolución',f'Plazo de devolución: {r[8]}'))
        pending.append((1 if nxt=='Devolución' else 2,r,nxt,'Siguiente actividad'))
    st.metric('Actividades pendientes',len(pending))
    for k,(_,r,tab,label) in enumerate(sorted(pending,key=lambda x:x[0])[:100]):
        with st.container(border=True):
            st.write(f'{r[1]} · {r[2]} — {tab}'); st.caption(label+' · '+r[3]); st.button('Abrir ficha',key=f'task{k}',on_click=open_equipment,args=(r[0],tab))
    st.subheader('Agenda registrada')
    for place,scheduled,state in q('SELECT place,scheduled,state FROM buyer_meetings ORDER BY scheduled DESC LIMIT 30'):
        st.write(f'{scheduled} · {place} · {state}')
    st.caption('Hasta 100 tareas y 30 encuentros; no consulta mensajes externos.')
def financial_values(data,moves,initial):
    sums={k:sum(int(m[1]) for m in moves if m[0]==k) for k in ('Aporte','Retiro','Gasto general','Reembolso compra')}
    sold=[r for r in data if r[10]]; unsold=[r for r in data if not r[10]]
    stock=sum(r[5] for r in unsold if r[3] not in TERMINAL and r[9] not in ACTIVE_RETURN)
    returns=sum(max(0,r[5]-r[17]) for r in unsold if r[9] in ACTIVE_RETURN)
    realized=sum(r[11]-r[12]-r[13] for r in sold)-sums['Gasto general']
    cash=initial+sums['Aporte']-sums['Retiro']-sums['Gasto general']+sums['Reembolso compra']-sum(r[5] for r in unsold)+sum(r[11]-r[12]-r[13] for r in sold)
    potential=sum(r[6]-r[5] for r in unsold if r[3] not in TERMINAL and r[9] not in ACTIVE_RETURN)
    return cash,stock,returns,realized,potential

def finance(q,cash):
    vals=financial_values(rows(q),q('SELECT kind,amount FROM finance_movements'),int(dict(q("SELECT key,value FROM settings WHERE key='capital_initial'")).get('capital_initial','0')))
    for label,v in zip(('Caja estimada','Inventario activo al costo','Costo pendiente de recuperar en devoluciones','Resultado de ventas menos gastos generales','Margen potencial bruto'),vals): st.metric(label,cash(v))
    st.caption('Caja según registros pagados/cobrados; devoluciones estimadas al costo menos reembolsos vinculados, no derechos de cobro confirmados. Resultado excluye pérdidas de devoluciones, impuestos y gastos no registrados. No es balance contable.')
def pricing(q,cash):
    st.subheader('Simulador de compra')
    a=st.number_input('Compra COP',min_value=0,value=680000,step=10000); b=st.number_input('Reventa COP',min_value=0,value=850000,step=10000); c=st.number_input('Gastos COP',min_value=0,step=1000); target=st.number_input('Ganancia objetivo COP',min_value=0,value=100000,step=10000)
    st.metric('Ganancia estimada',cash(b-a-c)); st.metric('Compra máxima para objetivo',cash(max(0,b-c-target)))
    if b<c+target: st.warning('No es posible alcanzar el objetivo con esta reventa y gastos.')
    st.metric('ROI estimado',f'{(b-a-c)/(a+c):.1%}' if a+c else 'Sin costo')
    df=pd.DataFrame(q('''SELECT i.model,COUNT(*),AVG(s.price),AVG(s.price-s.cost-s.fees) FROM sales s JOIN inventory i ON i.id=s.inventory_id GROUP BY i.model ORDER BY i.model'''),columns=['Modelo','Ventas','Reventa media','Ganancia media'])
    st.dataframe(df,hide_index=True); st.caption('Historial propio, no cotización de mercado. No se cambian precios automáticamente; muestras pequeñas no permiten predicciones fiables.')
def search(q):
    term=st.text_input('Modelo, capacidad, vendedor, comprador, guía, IMEI o precio',max_chars=100).strip().lower()
    if len(term)<2: return
    pattern='%'+term+'%'
    result=q('''SELECT i.id,i.model,i.capacity,i.status FROM inventory i WHERE LOWER(i.model||' '||i.capacity||' '||i.seller||' '||i.id||' '||i.status||' '||CAST(i.purchase_price AS TEXT)||' '||CAST(i.resale_price AS TEXT)) LIKE ? OR EXISTS(SELECT 1 FROM shipments sh WHERE sh.inventory_id=i.id AND sh.guide LIKE ?) OR EXISTS(SELECT 1 FROM imei_checks c WHERE c.inventory_id=i.id AND c.imei=?) OR EXISTS(SELECT 1 FROM buyer_threads b WHERE b.inventory_id=i.id AND LOWER(b.buyer) LIKE ?) ORDER BY i.created_at DESC LIMIT 50''',(pattern,pattern,term,pattern))
    for oid,model,cap,status in result:
        st.write(f'{model} · {cap} · {status}'); st.button('Abrir equipo',key='find'+oid,on_click=open_equipment,args=(oid,'Resumen'))
    st.caption(f'{len(result)} resultados (máximo 50). IMEI por coincidencia exacta; no se muestra en resultados.')
def metrics(q):
    data=rows(q); out=[]
    for r in data:
        purchase,received,sold,inspection,pub=map(date,(r[4],r[7],r[10],r[14],r[15]))
        def delta(a,b): return (b-a).days if a and b and b>=a else None
        cycle=delta(purchase,sold)
        out.append([r[1],delta(purchase,received),delta(received,inspection),delta(received,pub),delta(pub,sold),cycle,(r[11]-r[12]-r[13])/cycle if cycle else None])
    df=pd.DataFrame(out,columns=['Modelo','Compra a recepción','Recepción a inspección','Recepción a publicación*','Publicación a venta*','Ciclo completo','Ganancia/día'])
    for col in df.columns[1:]:
        vals=df[col].dropna(); st.metric(col, f'{vals.mean():.1f}' if len(vals) else 'Sin datos',help=f'{len(vals)} registros válidos')
    st.caption('Días calendario. *La fecha updated de publicación es una aproximación, no la primera publicación histórica. Se excluyen fechas faltantes o inconsistentes y ciclos de cero días para ganancia/día.')
    st.dataframe(df,hide_index=True); st.download_button('Exportar indicadores',df.to_csv(index=False),'indicadores.csv')
