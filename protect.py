import datetime as dt
import uuid
from zoneinfo import ZoneInfo
import storage

STATES=['En revisión','Sin devolución','Solicitada','Aprobada','Enviada','Reembolso pendiente','Cerrada','Rechazada']
def today(): return dt.datetime.now(ZoneInfo('America/Bogota')).date()
def deadline(received):
    import holidays
    co=holidays.Colombia(years=[received.year,received.year+1])
    day=received; n=0
    while n<5:
        day+=dt.timedelta(days=1)
        if day.weekday()<5 and day not in co: n+=1
    return day

def two_days(due):
    import holidays
    co=holidays.Colombia(years=[due.year-1,due.year])
    n=0
    while n<2:
        due-=dt.timedelta(days=1)
        if due.weekday()<5 and due not in co: n+=1
    return due

def refund(url,oid,amount,day,close,notes):
    if amount<=0 or day>today(): raise ValueError('Monto o fecha inválidos')
    with storage.connect(url) as db:
        def q(s,a=()): return storage.run(db,s,a,bool(url))
        if not url: db.execute('BEGIN IMMEDIATE')
        rows=q('SELECT received,state FROM protection WHERE inventory_id=?'+(' FOR UPDATE' if url else ''),(oid,))
        if not rows or rows[0][1] not in ('Solicitada','Aprobada','Enviada','Reembolso pendiente'): raise ValueError('No hay devolución activa')
        if str(day)<str(rows[0][0]): raise ValueError('Fecha anterior a recepción')
        cost=q('SELECT purchase_price+shipping_cost+repair_cost+other_cost FROM inventory WHERE id=?',(oid,))[0][0]
        total=q('SELECT COALESCE(SUM(amount),0) FROM protection_refunds WHERE inventory_id=?',(oid,))[0][0]
        if total+amount>cost: raise ValueError('Reembolso supera inversión registrada')
        ident=uuid.uuid4().hex
        q('INSERT INTO finance_movements VALUES(?,?,?,?,?)',(ident,str(day),'Reembolso compra',amount,'Protect '+oid+' '+notes))
        q('INSERT INTO protection_refunds VALUES(?,?,?,?)',(ident,oid,str(day),amount))
        if close:
            q("UPDATE protection SET state='Cerrada' WHERE inventory_id=?",(oid,))
            q("UPDATE inventory SET status='Devuelto',updated_at=CURRENT_TIMESTAMP WHERE id=?",(oid,))

def render(query,url,cash, equipment_id=None):
    import streamlit as st
    st.subheader('Tiagolibre Protect · v3.2')
    st.caption('Plazo estimado de 5 días hábiles desde el día siguiente a la recepción. Confirma la fecha real en Mercado Libre.')
    rows=query("SELECT id,model,capacity,purchase_date,status,purchase_price+shipping_cost+repair_cost+other_cost FROM inventory WHERE status NOT IN ('Vendido','Cancelado') AND id=? ORDER BY created_at DESC",(equipment_id,)) if equipment_id is not None else query("SELECT id,model,capacity,purchase_date,status,purchase_price+shipping_cost+repair_cost+other_cost FROM inventory WHERE status NOT IN ('Vendido','Cancelado') ORDER BY created_at DESC")
    if equipment_id is not None: rows=[r for r in rows if r[0]==equipment_id]
    if not rows: st.info('No hay equipos para seguimiento.'); return
    for r in query('SELECT p.inventory_id,i.model,p.deadline,p.state FROM protection p JOIN inventory i ON i.id=p.inventory_id ORDER BY p.deadline'):
        if equipment_id is None or r[0]==equipment_id: st.write(f'{r[1]} · {r[2]} · {r[3]}')
    r=rows[0] if equipment_id is not None else st.selectbox('Equipo',rows,format_func=lambda r:f'{r[1]} {r[2]} · {r[0][:8]} · {r[4]}'); oid=r[0]
    old=query('SELECT received,deadline,state,requested,claim,tracking,notes FROM protection WHERE inventory_id=?',(oid,))
    old=old[0] if old else None
    import json
    ins=query('SELECT payload FROM inspections WHERE inventory_id=? ORDER BY created DESC LIMIT 1',(oid,))
    suggested=dt.date.fromisoformat(json.loads(ins[0][0])['received']) if ins else today()
    received=st.date_input('Recepción real',value=dt.date.fromisoformat(str(old[0])) if old else suggested,key='pr'+oid)
    due=st.date_input('Fecha límite (editable)',value=dt.date.fromisoformat(str(old[1])) if old else deadline(received),key='pd'+oid+str(received))
    st.metric('Días calendario hasta vencimiento',(due-today()).days)
    state=st.selectbox('Estado',STATES,index=STATES.index(old[2]) if old else 0,key='ps'+oid)
    requested=st.date_input('Fecha de solicitud (si aplica)',value=dt.date.fromisoformat(str(old[3])) if old and old[3] else None,key='pq'+oid)
    claim=st.text_input('Número de reclamación',value=old[4] if old else '',key='pc'+oid)
    tracking=st.text_input('Guía',value=old[5] if old else '',key='pt'+oid)
    notes=st.text_area('Motivo y observaciones',value=old[6] if old else '',key='pn'+oid)
    if st.button('Guardar seguimiento',key='savep'+oid):
        if received>today() or received<dt.date.fromisoformat(str(r[3])) or due<received or (requested and not received<=requested<=today()) or (state in STATES[2:6] and not requested): st.error('Revisa fechas y solicitud.'); return
        if state=='Cerrada' and (not old or old[2]!='Cerrada'): st.error('Cierra mediante el registro de reembolso.'); return
        if old and old[2]=='Cerrada': st.error('Caso cerrado.'); return
        query('INSERT INTO protection VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(inventory_id) DO UPDATE SET received=excluded.received,deadline=excluded.deadline,state=excluded.state,requested=excluded.requested,claim=excluded.claim,tracking=excluded.tracking,notes=excluded.notes,alert_day=excluded.alert_day',(oid,str(received),str(due),state,str(requested) if requested else None,claim,tracking,notes,str(two_days(due)))); st.rerun()
    refunds=query('SELECT day,amount FROM protection_refunds WHERE inventory_id=?',(oid,)); total=sum(x[1] for x in refunds)
    st.metric('Reembolso confirmado',cash(total)); st.metric('Inversión no recuperada',cash(r[5]-total))
    if old and old[2] in STATES[2:6]:
        with st.form('refund'+oid):
            amount=st.number_input('Monto realmente recibido',min_value=1,step=1000); day=st.date_input('Fecha de abono',value=today()); note=st.text_input('Referencia'); close=st.checkbox('Equipo devuelto y caso cerrado'); confirm=st.checkbox('Confirmo que recibí el dinero y no lo registré antes en Finanzas')
            if st.form_submit_button('Registrar reembolso'):
                if not confirm: st.error('Confirma el abono.')
                else:
                    try: refund(url,oid,amount,day,close,note)
                    except ValueError as e: st.error(str(e))
                    else: st.rerun()
