import datetime, uuid
import streamlit as st
from negotiations import valid_url
STATES=['Comprado','En tránsito','Recibido','En revisión técnica','En reparación o mantenimiento','Disponible para venta','Reservado','Vendido','Devuelto','Cancelado']
COLS='id,negotiation_id,model,capacity,color,battery,seller,link,source,purchase_date,purchase_price,shipping_cost,repair_cost,other_cost,resale_price,status,notes,created_at,updated_at'
def render(query,models,commercial,cash,equipment_id=None, registration_only=False):
    if equipment_id is None:
        register(query,models,commercial,cash)
    if registration_only: return
    edit_equipment(query,cash,equipment_id)

def register(query,models,commercial,cash):
    st.subheader('Mi inventario · Mercado Libre Colombia')
    candidates=query("SELECT n.id,n.model,n.capacity,n.battery,n.seller,n.link,n.agreed,n.resale,n.costs,n.notes FROM negotiations n WHERE n.status='Equipo comprado' AND n.agreed>0 AND NOT EXISTS (SELECT 1 FROM inventory i WHERE i.negotiation_id=n.id)")
    names=[m[0] for m in models]
    mode=st.radio('Origen del registro',['Desde negociación','Compra manual'])
    selected=None
    if mode=='Desde negociación':
        if candidates:
            selected=st.selectbox('Negociación comprada',candidates,format_func=lambda r:f'{r[1]} · {r[4]} · {cash(r[6])}')
        else: st.info('No hay negociaciones compradas pendientes de importar.')
    elif names: name=st.selectbox('Modelo',names)
    if selected or (mode=='Compra manual' and names):
        r=selected
        if r: name=r[1]
        lo,hi,sl,sh=commercial.get(name,(None,)*4)
        with st.form('inventory_new'+(r[0] if r else name)):
            capacity=st.text_input('Almacenamiento',value=r[2] if r else '')
            color=st.text_input('Color'); battery=st.text_input('Batería',value=r[3] if r else '')
            seller=st.text_input('Vendedor',value=r[4] if r else '')
            link=st.text_input('Enlace Mercado Libre (opcional)',value=r[5] if r else '')
            date=st.date_input('Fecha de compra',value=datetime.date.today())
            price=st.number_input('Precio real de compra',min_value=1,value=r[6] if r else (lo or 1),step=10000)
            shipping=st.number_input('Transporte real',min_value=0,step=5000); repair=st.number_input('Reparación real',min_value=0,step=5000); other=st.number_input('Otros gastos reales',min_value=0,step=5000)
            if r: st.caption(f'Gastos estimados de negociación: {cash(r[8])}. Introduce únicamente los gastos reales arriba.')
            sale=st.number_input('Reventa estimada',min_value=0,value=r[7] if r else ((sl+sh)//2 if sl and sh else 0),step=10000)
            notes=st.text_area('Observaciones',value=r[9] if r else '')
            if st.form_submit_button('Registrar equipo'):
                if link.strip() and not valid_url(link.strip()): st.error('Enlace inválido.')
                else:
                    try:
                        query('INSERT INTO inventory(id,negotiation_id,model,capacity,color,battery,seller,link,purchase_date,purchase_price,shipping_cost,repair_cost,other_cost,resale_price,notes) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,r[0] if r else None,name,capacity,color,battery,seller,link.strip(),date.isoformat(),price,shipping,repair,other,sale,notes))
                    except Exception: st.error('No se pudo registrar. Comprueba si ya fue importado y revisa la conexión.')
                    else: st.rerun()
def edit_equipment(query,cash,equipment_id=None):
    rows=query('SELECT '+COLS+' FROM inventory WHERE id=?',(equipment_id,)) if equipment_id is not None else query('SELECT '+COLS+' FROM inventory ORDER BY created_at DESC')
    active=[r for r in rows if r[15] not in STATES[-3:]]
    invested=sum(sum(r[10:14]) for r in active); expected=sum(r[14] for r in active)
    a,b,c,d=st.columns(4); a.metric('Equipos activos',len(active)); b.metric('Capital invertido',cash(invested)); c.metric('Reventa estimada',cash(expected)); d.metric('Ganancia potencial',cash(expected-invested))
    filt='Todos' if equipment_id is not None else st.selectbox('Filtrar inventario',['Todos']+STATES)
    for r in rows:
        oid,nid,name,capacity,color,battery,seller,link,source,date,price,shipping,repair,other,sale,status,notes,created,updated=r
        if filt!='Todos' and filt!=status: continue
        with st.expander(f'{name} · TL-{oid[:8]} · {status}',expanded=equipment_id is not None):
            st.write(capacity,color,battery,seller,str(date)); st.caption(source)
            if valid_url(link): st.link_button('Abrir publicación',link)
            total=price+shipping+repair+other; st.metric('Costo total',cash(total)); st.metric('Ganancia estimada',cash(sale-total)); st.caption(f'Rentabilidad estimada: {(sale-total)/total:.2%}')
            if query('SELECT 1 FROM sales WHERE inventory_id=?',(oid,)):
                st.info('Venta registrada: costos y estado bloqueados.')
                continue
            with st.form('inv_edit'+oid):
                state=st.selectbox('Estado',[x for x in STATES if x!='Vendido' or status=='Vendido'],index=[x for x in STATES if x!='Vendido' or status=='Vendido'].index(status)); p=st.number_input('Compra real',min_value=1,value=price); sh=st.number_input('Transporte',min_value=0,value=shipping); re=st.number_input('Reparación',min_value=0,value=repair); ot=st.number_input('Otros gastos',min_value=0,value=other); s=st.number_input('Reventa estimada',min_value=0,value=sale); n=st.text_area('Observaciones',value=notes)
                if st.form_submit_button('Guardar equipo'):
                    query('UPDATE inventory SET status=?,purchase_price=?,shipping_cost=?,repair_cost=?,other_cost=?,resale_price=?,notes=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(state,p,sh,re,ot,s,n,oid)); st.rerun()
            st.caption('Registra las ventas cobradas en el menú Ventas.')
