import datetime as dt, json, re, unicodedata, uuid
from zoneinfo import ZoneInfo
import streamlit as st
from inspection import CHECKS
from publications import risks
import storage
from offer_parser import parse_offer
ZONE=ZoneInfo('America/Bogota')
DEFAULT={'address':'Riohacha, calle 14H #23-93','meeting':'Éxito de Riohacha','payment':'Efectivo y Nequi','warranty':'Cualquier inconveniente me escribes y revisamos qué sucede.','profit':100000,'retention':30}
def now(): return dt.datetime.now(ZONE).isoformat(timespec='seconds')
def uid(): return uuid.uuid4().hex
def norm(s): return ''.join(c for c in unicodedata.normalize('NFD',s.lower()) if not unicodedata.combining(c))
def profile(q):
    r=q("SELECT value FROM settings WHERE key='seller_profile'")
    return {**DEFAULT,**(json.loads(r[0][0]) if r else {})}
def settings(q):
    p=profile(q)
    with st.form('seller_profile'):
        for k,label in [('address','Ubicación habitual'),('meeting','Lugar alternativo'),('payment','Métodos de pago'),('warranty','Atención posventa')]: p[k]=st.text_input(label,p[k])
        p['profit']=st.number_input('Ganancia mínima de referencia',min_value=0,value=int(p['profit']),step=5000)
        p['retention']=st.number_input('Días mínimos de conservación multimedia',min_value=30,value=int(p['retention']))
        if st.form_submit_button('Guardar perfil'): q("INSERT INTO settings(key,value) VALUES('seller_profile',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(p,ensure_ascii=False),)); st.success('Guardado')
def alert(q,send,key,message):
    q('INSERT INTO seller_alerts(id,message,sent,created) VALUES(?,?,0,?) ON CONFLICT(id) DO NOTHING',(key,message,now()))
    retry(q,send,key)
def retry(q,send,key):
    r=q('SELECT message,sent FROM seller_alerts WHERE id=?',(key,))
    if r and not r[0][1]:
        if send(r[0][0]): q('UPDATE seller_alerts SET sent=1 WHERE id=?',(key,))
        else: st.warning('Telegram no confirmó el envío. Puedes reintentar desde Agenda.')
def suggest(message,offer,first,floor,previous,p,info,available):
    m=norm(message); tone=' bro' if re.search(r'\bbro\b',m) else ' mano' if re.search(r'\bmano\b',m) else ''
    if re.search(r'garant|reclam|problema',m): return 'manual',p['warranty']
    if not available: return 'manual','Déjame confirmar la disponibilidad y te aviso.'
    if re.search(r'reun|encontr|domicilio|nos vemos|puedo pasar|puedes venir|entrega|otro sitio|a las',m): return 'meeting',f'Podríamos encontrarnos en {p["meeting"]}. Déjame confirmar.'
    if offer:
        if offer>=first: return 'manual','Déjame confirmar y te aviso.'
        if previous and (floor is None or offer<floor): return 'approval','Déjame revisar el precio y te aviso.'
        if previous and floor is not None:
            target=max(offer,floor,(first+floor)//2); return 'price',f'Te lo podría dejar en {target/1000:g}{tone}.'
        return 'price',f'No llego a ese precio, te lo dejo en {first/1000:g}{tone}.'
    if re.search(r'minimo|dejas|precio',m): return 'price',f'Te lo dejo en {first/1000:g}{tone}.'
    if re.search(r'foto|video',m): return 'media','Claro'+tone+', mira.'
    if re.search(r'ubic|donde|direccion',m): return 'faq',p['address']
    if re.search(r'nequi|efectivo|pago',m): return 'faq','Puedes pagar en '+p['payment']+'.'
    if re.search(r'bater|caja|original|detalle|funcion|icloud|estado',m): return 'faq',info or 'Déjame confirmar los detalles y te aviso.'
    if 'disponible' in m: return 'faq','Sí'+tone+', está disponible.'
    return 'manual','Revisar mensaje antes de responder.'
def render(q,url,cash,send,oid=None):
    p=profile(q); st.caption('Registra mensajes recibidos y copia respuestas. No está conectado a Meta.')
    rows=q('SELECT id,model,capacity,status,purchase_price+shipping_cost+repair_cost+other_cost,resale_price FROM inventory'+(' WHERE id=?' if oid else '')+' ORDER BY created_at DESC',(oid,) if oid else ())
    if not rows: st.info('No hay equipos registrados.'); return
    r=rows[0] if oid else st.selectbox('Equipo',rows,format_func=lambda x:f'{x[1]} · {x[2]} · {x[0][:8]}')
    oid,model,cap,status,cost,resale=r
    threads=q('SELECT id,buyer,channel,first_price,floor,state FROM buyer_threads WHERE inventory_id=? ORDER BY created DESC',(oid,))
    with st.expander('Nuevo comprador',expanded=not threads):
        with st.form('newbuyer'+oid):
            buyer=st.text_input('Nombre o alias'); channel=st.selectbox('Canal',['Facebook Marketplace','WhatsApp']); first=st.number_input('Primera contraoferta privada',min_value=1,value=max(1,int(resale or cost+p['profit'])),step=5000)
            if st.form_submit_button('Registrar comprador'):
                if not buyer.strip(): st.error('Escribe un alias.')
                else: q('INSERT INTO buyer_threads VALUES(?,?,?,?,?,?,?,?)',(uid(),oid,buyer.strip(),channel,first,None,'Abierta',now())); st.rerun()
    if not threads:return
    tid,buyer,channel,first,floor,state=st.selectbox('Conversación',threads,format_func=lambda x:f'{x[1]} · {x[2]} · {x[5]}')
    pub=q('SELECT fees,details FROM publications WHERE inventory_id=? AND channel=?',(oid,channel)); fees=pub[0][0] if pub else 0
    ins=q('SELECT payload FROM inspections WHERE inventory_id=? ORDER BY created DESC LIMIT 1',(oid,)); payload=json.loads(ins[0][0]) if ins else {}; checks=payload.get('checks',{})
    hist=q('SELECT imei,source,result FROM imei_checks WHERE inventory_id=? ORDER BY checked DESC',(oid,)); prot=q('SELECT state FROM protection WHERE inventory_id=?',(oid,)); available=not risks(status,payload,hist,prot[0][0] if prot else '')
    info=[]
    if all(checks.get(k)=='Correcto' for k in CHECKS['Funcionamiento']):info.append('Funcional de todo')
    if all(checks.get(k)=='Correcto' for k in CHECKS['Componentes']):info.append('Todo original')
    if checks.get('iCloud / bloqueo de activación')=='Correcto':info.append('Libre de iCloud')
    if isinstance(payload.get('battery'),int) and 0<=payload['battery']<=100:info.append(f'Batería en {payload["battery"]}%')
    if pub:
        try:
            d=json.loads(pub[0][1]);
            if d.get('box'):info.append('Con caja')
            if d.get('text'):info.append(d['text'])
        except (ValueError,AttributeError):pass
    events=q('SELECT id,message,reply,offer,kind,created FROM buyer_events WHERE thread_id=? ORDER BY created DESC,id DESC',(tid,))
    st.write(f'Primera contraoferta: {cash(first)} · Ganancia: {cash(first-cost-fees)}'); st.caption('Límite privado: '+(cash(floor) if floor else 'Sin autorización adicional'))
    with st.form('incoming'+tid,clear_on_submit=True):
        msg=st.text_area('Mensaje recibido'); offer=st.number_input('Oferta manual (0 para detectar del mensaje)',min_value=0,step=5000)
        if st.form_submit_button('Preparar respuesta') and msg.strip():
            offer=offer or parse_offer(msg) or 0
            kind,reply=suggest(msg,offer,first,floor,any(e[4]=='price' for e in events),p,', '.join(info),available)
            eid=uid(); q('INSERT INTO buyer_events VALUES(?,?,?,?,?,?,?)',(eid,tid,msg,reply,offer or None,kind,now()))
            if kind in ('approval','meeting'):
                alert(q,send,eid,f'TiagoHub | {kind}\n{model} {cap} · {buyer}\n{msg}\nOferta: {cash(offer)} · Ganancia: {cash(offer-cost-fees) if offer else "Sin oferta"}\nhttps://tiagolibre-xsmddhzhpuqgyyb2da2esr.streamlit.app/')
            st.rerun()
    if events:
        e=events[0]; st.write('**Respuesta sugerida**'); st.code(e[2],language=None)
        if e[4]=='media': st.info('Abre Fotos del equipo para descargar y compartir los archivos.')
        if e[4]=='approval':
            with st.form('approve'+e[0]):
                f=st.number_input('Nuevo límite privado',min_value=1,max_value=first,value=min(first,max(1,cost+fees+p['profit'])),step=5000); confirm=st.checkbox('Confirmo el límite, incluso si reduce mi margen')
                if st.form_submit_button('Autorizar') and confirm:
                    q('UPDATE buyer_threads SET floor=? WHERE id=?',(f,tid)); q('INSERT INTO buyer_events VALUES(?,?,?,?,?,?,?)',(uid(),tid,'Autorización privada',f'Te lo podría dejar en {max(f,e[3] or 0,(first+f)//2)/1000:g}.',None,'authorized',now())); st.rerun()
        with st.expander('Historial'):
            for _,m,a,o,k,t in events: st.write(t+' · '+k); st.write(m); st.write(a)
    meeting_form(q,tid,p)
def meeting_form(q,tid,p):
    with st.expander('Coordinar encuentro'):
        with st.form('meeting'+tid):
            place=st.text_input('Lugar',p['meeting']); day=st.date_input('Fecha',dt.datetime.now(ZONE).date()); hour=st.time_input('Hora',dt.time(16)); ok=st.checkbox('Autorizo este encuentro')
            if st.form_submit_button('Confirmar encuentro') and ok:
                when=dt.datetime.combine(day,hour,ZONE); overlaps=q("SELECT scheduled FROM buyer_meetings WHERE state='Confirmado'")
                if when<=dt.datetime.now(ZONE) or any(abs((dt.datetime.fromisoformat(x[0])-when).total_seconds())<1800 for x in overlaps):st.error('Horario pasado o encuentro a menos de 30 minutos.')
                elif place.strip():q('INSERT INTO buyer_meetings VALUES(?,?,?,?,?,?)',(uid(),tid,place,when.isoformat(timespec='seconds'),'Confirmado',now())); st.success('Confirmado. Comunica el lugar y la hora al comprador.')
def agenda(q,send):
    for mid,buyer,model,place,when,state in q('SELECT m.id,t.buyer,i.model,m.place,m.scheduled,m.state FROM buyer_meetings m JOIN buyer_threads t ON t.id=m.thread_id JOIN inventory i ON i.id=t.inventory_id ORDER BY m.scheduled DESC LIMIT 100'):
        st.write(f'**{model} · {buyer}**'); st.write(f'{when} · {place} · {state}')
        if state=='Confirmado' and st.button('Cancelar encuentro',key=mid):q("UPDATE buyer_meetings SET state='Cancelado' WHERE id=?",(mid,));st.rerun()
    st.subheader('Alertas pendientes')
    for key,msg in q('SELECT id,message FROM seller_alerts WHERE sent=0 ORDER BY created DESC LIMIT 50'):
        st.write(msg)
        if st.button('Reintentar Telegram',key=key):retry(q,send,key);st.rerun()
