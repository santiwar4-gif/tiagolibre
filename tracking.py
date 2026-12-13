import datetime as dt
import uuid
from zoneinfo import ZoneInfo
import streamlit as st
import storage
import protect
CARRIERS={'Envía':'https://envia.co/','Servientrega':'https://www.servientrega.com/','Inter Rapidísimo':'https://interrapidisimo.com/'}
STATES=['Guía generada','Recibido por transportadora','Clasificado','En ruta','Llegó a Riohacha','En reparto','Novedad o retraso','Entregado','Cancelado']
DDL=["CREATE TABLE IF NOT EXISTS shipments (id TEXT PRIMARY KEY, inventory_id TEXT NOT NULL REFERENCES inventory(id), carrier TEXT NOT NULL, guide TEXT NOT NULL, state TEXT NOT NULL, location TEXT NOT NULL, updated TEXT NOT NULL, received DATE, UNIQUE(carrier,guide))", "CREATE TABLE IF NOT EXISTS shipment_events (id TEXT PRIMARY KEY, shipment_id TEXT NOT NULL REFERENCES shipments(id), state TEXT NOT NULL, location TEXT NOT NULL, event_time TEXT NOT NULL, recorded TEXT NOT NULL, notes TEXT NOT NULL)"]
def now(): return dt.datetime.now(ZoneInfo('America/Bogota'))
def save(url,oid,carrier,guide,state,location,event_time,notes,sid=None):
    if carrier not in CARRIERS or state not in STATES or not guide.isascii() or not guide.isdigit() or not 5<=len(guide)<=30: raise ValueError('Revisa transportadora, estado y número de guía.')
    stamp=now().isoformat(); sid=sid or uuid.uuid4().hex
    with storage.connect(url) as db:
        def q(s,a=()): return storage.run(db,s,a,bool(url))
        if not url: db.execute('BEGIN IMMEDIATE')
        old=q('SELECT state,location,received FROM shipments WHERE id=?'+(' FOR UPDATE' if url else ''),(sid,))
        if old and old[0][2]: raise ValueError('Recepción ya confirmada.')
        if old:
            q('UPDATE shipments SET state=?,location=?,updated=? WHERE id=?',(state,location,stamp,sid))
        else:
            q('INSERT INTO shipments VALUES(?,?,?,?,?,?,?,?)',(sid,oid,carrier,guide,state,location,stamp,None))
        if not old or old[0][:2]!=(state,location) or notes:
            q('INSERT INTO shipment_events VALUES(?,?,?,?,?,?,?)',(uuid.uuid4().hex,sid,state,location,event_time,stamp,notes))
        if state not in ('Guía generada','Cancelado','Entregado'):
            q("UPDATE inventory SET status='En tránsito',updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='Comprado'",(oid,))
    return sid

def receive(url,sid,received,due):
    with storage.connect(url) as db:
        def q(s,a=()): return storage.run(db,s,a,bool(url))
        if not url: db.execute('BEGIN IMMEDIATE')
        r=q('SELECT inventory_id,received,state FROM shipments WHERE id=?'+(' FOR UPDATE' if url else ''),(sid,))
        if not r or r[0][1] or r[0][2]=='Cancelado': raise ValueError('Envío no disponible para recepción.')
        oid=r[0][0]; inv=q('SELECT purchase_date,status FROM inventory WHERE id=?'+(' FOR UPDATE' if url else ''),(oid,))[0]
        if inv[1] not in ('Comprado','En tránsito','Recibido') or not dt.date.fromisoformat(str(inv[0]))<=received<=now().date() or due<received: raise ValueError('Revisa estado y fechas del equipo.')
        q('INSERT INTO protection VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(inventory_id) DO NOTHING',(oid,str(received),str(due),'En revisión',None,'','','Recepción desde Envíos',str(protect.two_days(due))))
        q("UPDATE inventory SET status='Recibido',updated_at=CURRENT_TIMESTAMP WHERE id=?",(oid,))
        q("UPDATE shipments SET received=?,state='Entregado',updated=? WHERE id=?",(str(received),now().isoformat(),sid))
        q('INSERT INTO shipment_events VALUES(?,?,?,?,?,?,?)',(uuid.uuid4().hex,sid,'Entregado','',str(received),now().isoformat(),'Recepción física confirmada'))

def render(query,url,cash,navigate,send, equipment_id=None):
    st.info('Seguimiento manual disponible. Consulta automática cada hora: pendiente de acceso autorizado a las transportadoras. No se simulan estados.')
    rows=query('SELECT s.id,s.inventory_id,s.carrier,s.guide,s.state,s.location,s.updated,s.received,i.model,i.capacity FROM shipments s JOIN inventory i ON i.id=s.inventory_id ORDER BY s.updated DESC')
    if equipment_id is not None: rows=[r for r in rows if r[1]==equipment_id]
    a,b,c=st.columns(3); a.metric('En camino',sum(r[4] not in ('Entregado','Cancelado') for r in rows)); b.metric('Por llegar',sum(r[4] in ('Llegó a Riohacha','En reparto') for r in rows)); c.metric('Por confirmar',sum(r[4]=='Entregado' and not r[7] for r in rows))
    candidates=query("SELECT id,model,capacity FROM inventory WHERE status IN ('Comprado','En tránsito','Recibido') ORDER BY created_at DESC")
    if equipment_id is not None: candidates=[r for r in candidates if r[0]==equipment_id]
    with st.expander('＋ Agregar una guía',expanded=not rows):
        if not candidates: st.caption('Primero registra el equipo en Inventario.'); st.button('Ir a inventario',on_click=navigate,args=('Inventario',))
        else:
            with st.form('new_ship'):
                item=candidates[0] if equipment_id is not None else st.selectbox('Equipo',candidates,format_func=lambda r:f'{r[1]} {r[2]} · {r[0][:8]}'); carrier=st.selectbox('Transportadora',list(CARRIERS)); guide=st.text_input('Número de guía (con ceros iniciales)'); state=st.selectbox('Estado que muestra la transportadora',STATES); location=st.text_input('Ciudad (opcional)')
                if st.form_submit_button('Guardar guía'):
                    try: save(url,item[0],carrier,''.join(guide.split()),state,location,'','')
                    except Exception: st.error('No se guardó. Revisa el número de guía y si ya existe.')
                    else: st.rerun()
    for sid,oid,carrier,guide,state,location,updated,received,model,capacity in rows:
        with st.expander(f'{model} {capacity} · {state}',expanded=state in ('En reparto','Llegó a Riohacha')):
            st.write(f'{carrier} · {guide}'); st.caption(f'Último registro manual: {updated} · {location}')
            st.link_button('Abrir página de la transportadora',CARRIERS[carrier]); st.caption('Copia la guía y consulta el rastreo en la página oficial.')
            if not received and state!='Cancelado':
                with st.form('update_'+sid):
                    new=st.selectbox('Estado actualizado',STATES,index=STATES.index(state)); loc=st.text_input('Ciudad',value=location); event=st.text_input('Fecha y hora que muestra el rastreo (opcional)'); note=st.text_input('Observaciones'); alert=st.checkbox('Enviar aviso por Telegram',value=True)
                    if st.form_submit_button('Guardar estado'):
                        try: save(url,oid,carrier,guide,new,loc,event,note,sid)
                        except ValueError as e: st.error(str(e))
                        else:
                            if alert and new!=state:
                                if not send(f'Tiagolibre | {model} {capacity}\n{new}\n{loc}'): st.warning('Estado guardado; Telegram no confirmó el envío.')
                                else: st.success('Estado guardado y aviso enviado.')
                            else: st.success('Estado guardado.')
                            st.caption('Vuelve a abrir Envíos para refrescar la lista.')
                if state=='Entregado':
                    with st.form('receive_'+sid):
                        day=st.date_input('Fecha de recepción física',value=now().date()); due=st.date_input('Fecha límite que indica Mercado Libre',value=None); confirm=st.checkbox('Confirmo que recibí físicamente el equipo')
                        if st.form_submit_button('Confirmar recepción y activar devoluciones'):
                            if not confirm or due is None: st.error('Confirma recepción y fecha límite de Mercado Libre.')
                            else:
                                try: receive(url,sid,day,due)
                                except ValueError as e: st.error(str(e))
                                else: st.rerun()
            if received: st.success(f'Recepción confirmada: {received}'); st.button('Revisar equipo',key='inspect_'+sid,on_click=navigate,args=('Inspección',)); st.button('Ver devoluciones',key='protect_'+sid,on_click=navigate,args=('Devoluciones',))
            st.caption('Historial de registros')
            for e in query('SELECT state,location,event_time,recorded,notes FROM shipment_events WHERE shipment_id=? ORDER BY recorded DESC',(sid,)): st.write(' · '.join(str(x) for x in e if x))
