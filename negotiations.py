import datetime, uuid
from urllib.parse import urlsplit
import streamlit as st
import conversation
import evaluation
import bargaining
STATES=['Oportunidad encontrada','Vendedor contactado','Esperando respuesta','En negociación','Oferta aceptada','Equipo comprado','Equipo vendido','Rechazada','Cancelada']
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def valid_url(value):
    try:
        u=urlsplit(value); h=u.hostname or ''
        return u.scheme=='https' and not u.username and not u.password and (h=='mercadolibre.com.co' or h.endswith('.mercadolibre.com.co'))
    except ValueError: return False

def render(query,models,commercial,cash):
    st.subheader('Mis negociaciones · Mercado Libre Colombia')
    st.caption('Registro manual de operaciones reales. No envía preguntas ni ofertas al vendedor.')
    names=[m[0] for m in models]
    if names:
        name=st.selectbox('Modelo para nueva negociación',names)
        lo,hi,sl,sh=commercial.get(name,(None,)*4)
        st.write('Compra máxima de referencia:',cash(hi) if hi else 'Sin configurar')
        with st.form('neg_new',clear_on_submit=True):
            link=st.text_input('Enlace de publicación HTTPS'); seller=st.text_input('Vendedor'); capacity=st.text_input('Almacenamiento'); battery=st.text_input('Salud de batería (opcional)'); condition=st.text_area('Estado del equipo y observaciones')
            published=st.number_input('Precio publicado',min_value=1,value=next(m[1] for m in models if m[0]==name),step=10000)
            sale=st.number_input('Reventa estimada',min_value=0,value=(sl+sh)//2 if sl and sh else 0,step=10000)
            if st.form_submit_button('Registrar oportunidad'):
                if not valid_url(link.strip()): st.error('Introduce un enlace HTTPS de Mercado Libre Colombia.')
                else:
                    query('INSERT INTO negotiations(id,model,link,seller,capacity,battery,notes,published,resale,costs,agreed,status,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,name,link.strip(),seller,capacity,battery,condition,published,sale,0,None,STATES[0],now(),now())); st.rerun()
    rows=query('SELECT id,model,link,seller,capacity,battery,notes,published,resale,costs,agreed,status,created,updated FROM negotiations ORDER BY updated DESC')
    st.metric('Negociaciones activas',sum(r[11] not in STATES[5:] for r in rows))
    filt=st.selectbox('Filtrar estado',['Todos']+STATES); search=st.text_input('Buscar modelo o vendedor')
    for oid,name,link,seller,capacity,battery,notes,published,sale,costs,agreed,status,created,updated in rows:
        if (filt!='Todos' and status!=filt) or search.lower() not in (name+' '+seller).lower(): continue
        with st.expander(f'{name} · {status} · {cash(published)}'):
            if valid_url(link): st.link_button('Abrir publicación',link)
            st.write('Vendedor:',seller or 'Sin registrar','| Almacenamiento:',capacity or '—','| Batería:',battery or '—')
            lo,hi,sl,sh=commercial.get(name,(None,)*4)
            conversation.render(query,oid,battery,lo,hi,cash,status,name)
            evaluation.render(query,oid,name,battery,published,sale,costs,agreed,lo,hi,cash)
            bargaining.render(query,oid,name,published,sale,costs,lo,hi,cash,status)
            events=query('SELECT kind,amount,notes,created FROM negotiation_events WHERE negotiation_id=? ORDER BY created,id',(oid,))
            for kind,amount,note,dt in events: st.write(dt[:19],kind,cash(amount) if amount is not None else '',note)
            with st.form('event'+oid):
                kind=st.selectbox('Movimiento',['Mi oferta','Contraoferta del vendedor','Nota']); amount=st.number_input('Importe COP (0 para nota)',min_value=0,step=10000); note=st.text_input('Comentario')
                if st.form_submit_button('Guardar movimiento'):
                    if kind!='Nota' and amount<=0: st.error('Introduce un importe positivo.')
                    elif kind=='Nota' and not note.strip(): st.error('Escribe una nota.')
                    else: query('INSERT INTO negotiation_events(id,negotiation_id,kind,amount,notes,created) VALUES(?,?,?,?,?,?)',(uuid.uuid4().hex,oid,kind,None if kind=='Nota' else amount,note,now())); st.rerun()
            with st.form('editneg'+oid):
                state=st.selectbox('Estado',STATES,index=STATES.index(status)); a=st.number_input('Precio acordado (0 si pendiente)',min_value=0,value=agreed or 0,step=10000); s=st.number_input('Reventa estimada',min_value=0,value=sale,step=10000); c=st.number_input('Gastos estimados',min_value=0,value=costs,step=5000); n=st.text_area('Observaciones',value=notes)
                if st.form_submit_button('Actualizar negociación'):
                    if state in STATES[4:7] and not a: st.error('Registra el precio acordado.')
                    else: query('UPDATE negotiations SET status=?,agreed=?,resale=?,costs=?,notes=?,updated=? WHERE id=?',(state,a or None,s,c,n,now(),oid)); st.rerun()
            basis=agreed or lo
            if basis and sale:
                profit=sale-basis-costs; st.metric('Ganancia neta estimada',cash(profit)); st.caption(f'Rentabilidad: {profit/(basis+costs):.2%}. Base: '+('precio acordado' if agreed else 'compra ideal hipotética'))
            if agreed and hi and agreed>hi: st.warning('Precio acordado superior a tu máximo configurado.')
