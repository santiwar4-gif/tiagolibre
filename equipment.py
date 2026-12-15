import json
from html import escape
import streamlit as st
import inventory

TABS=['Resumen','Compra','Envío','Inspección','Seguridad IMEI','Devolución','Publicación','Fotos','Compradores','Venta']

def summary(query,oid):
    rows=query('''SELECT i.model,i.capacity,i.color,i.battery,i.status,i.purchase_date,
        i.purchase_price+i.shipping_cost+i.repair_cost+i.other_cost,i.resale_price,
        (SELECT payload FROM inspections WHERE inventory_id=i.id ORDER BY created DESC LIMIT 1),
        (SELECT state FROM shipments WHERE inventory_id=i.id ORDER BY updated DESC LIMIT 1),
        (SELECT deadline FROM protection WHERE inventory_id=i.id),
        (SELECT state FROM protection WHERE inventory_id=i.id),
        (SELECT COUNT(*) FROM publications WHERE inventory_id=i.id AND state='Publicada'),
        (SELECT price-cost-fees FROM sales WHERE inventory_id=i.id),
        (SELECT COUNT(*) FROM shipments WHERE inventory_id=i.id AND state='Entregado' AND received IS NULL)
        FROM inventory i WHERE i.id=?''',(oid,))
    return rows[0] if rows else None

def next_step(r,issues):
    if r[4] in ('Vendido','Devuelto','Cancelado') or r[13] is not None: return None
    if r[11] in ('Solicitada','Aprobada','Enviada','Reembolso pendiente'): return 'Devolución'
    if r[14] or r[4] in ('Comprado','En tránsito'): return 'Envío'
    if not r[8]: return 'Inspección'
    if any('IMEI' in x for x in issues): return 'Seguridad IMEI'
    if any('Devolución' in x or 'devolución' in x for x in issues): return 'Devolución'
    if issues: return 'Compra' if issues==['El equipo no está disponible para venta.'] else 'Inspección'
    return 'Venta' if r[12] else 'Publicación'

def render(query,url,cash,models,commercial,send,secret):
    oid=st.session_state.get('tl_equipment_id')
    if not oid:
        with st.expander('＋ Registrar equipo comprado'):
            inventory.render(query,models,commercial,cash,registration_only=True)
        search=st.text_input('Buscar equipo',placeholder='Modelo, capacidad o código')
        states=['Activos','Todos']+inventory.STATES
        state=st.selectbox('Estado',states)
        conditions=[]; args=[]
        if state=='Activos': conditions.append("status NOT IN ('Vendido','Devuelto','Cancelado')")
        elif state!='Todos': conditions.append('status=?'); args.append(state)
        if search.strip():
            conditions.append("LOWER(model || ' ' || capacity || ' ' || id) LIKE ?"); args.append('%'+search.strip().lower().replace('tl-','')+'%')
        where=' WHERE '+' AND '.join(conditions) if conditions else ''
        count=query('SELECT COUNT(*) FROM inventory'+where,tuple(args))[0][0]
        page=st.number_input('Página',min_value=1,max_value=max(1,(count+9)//10),value=1,key='equipment_page_'+state+search)
        rows=query('SELECT id,model,capacity,status,purchase_price+shipping_cost+repair_cost+other_cost,resale_price FROM inventory'+where+' ORDER BY created_at DESC,id LIMIT 10 OFFSET ?',tuple(args)+((page-1)*10,))
        st.caption(f'{count} equipos encontrados')
        import workspace
        view=st.radio('Vista',['Tarjetas','Tabla'],horizontal=True,key='ws_inventory_view')
        if view=='Tabla':
            import pandas as pd
            st.dataframe(pd.DataFrame([(m,c,t,cash(k),cash(v),cash(v-k)) for _,m,c,t,k,v in rows],columns=['Modelo','Capacidad','Estado','Inversión','Reventa','Margen estimado']),hide_index=True,use_container_width=True)
            if rows:
                chosen=st.selectbox('Abrir equipo',rows,format_func=lambda r:f'{r[1]} · {r[2]} · {r[0][:8]}')
                st.button('Abrir ficha',on_click=workspace.open_equipment,args=(chosen[0],))
        else:
            photos=st.checkbox('Mostrar fotografías reales',value=False,key='ws_photos')
            paths={}
            if photos and rows:
                ids=[r[0] for r in rows]
                paths=dict(query("SELECT DISTINCT ON (inventory_id) inventory_id,path FROM commercial_media WHERE mime='image/jpeg' AND inventory_id IN ("+','.join('?' for _ in ids)+") ORDER BY inventory_id,created DESC,id",tuple(ids)))
            for ident,model,cap,status,cost,resale in rows:
                with st.container(border=True):
                    if ident in paths:
                        try: st.image(workspace.thumbnail(secret,paths[ident]),width=100)
                        except Exception: st.caption('Fotografía no disponible')
                    st.markdown('**'+escape(model)+' · '+escape(cap)+'**'); st.caption(status+' · TL-'+ident[:8])
                    st.markdown('Inversión: **'+cash(cost)+'** · Reventa: **'+cash(resale)+'** · Margen estimado: **'+cash(resale-cost)+'**')
                    action={'Comprado':'Registrar envío','Reservado':'Gestionar compradores','Vendido':'Consultar venta','Recibido':'Revisar equipo','En revisión técnica':'Revisar equipo','En tránsito':'Rastrear envío','Disponible para venta':'Preparar venta'}.get(status,'Abrir ficha')
                    tab={'Comprado':'Envío','Reservado':'Compradores','Vendido':'Venta','Recibido':'Inspección','En revisión técnica':'Inspección','En tránsito':'Envío','Disponible para venta':'Publicación'}.get(status,'Resumen')
                    st.button(action,key='open_'+ident,on_click=workspace.open_equipment,args=(ident,tab),use_container_width=True)
        return
    if st.button('← Volver a mis equipos'):
        st.session_state.pop('tl_equipment_id',None); st.rerun()
    recent=st.session_state.get('ws_recent',[])
    st.session_state.ws_recent=[oid]+[x for x in recent if x!=oid][:4]
    r=summary(query,oid)
    if not r:
        st.warning('El equipo ya no existe. Vuelve a la lista.'); return
    st.subheader(f'{r[0]} · {r[1]}'); st.caption(f'{r[2]} · {r[4]} · TL-{oid[:8]}')
    payload=json.loads(r[8]) if r[8] else {}
    battery=payload.get('battery',-1)
    cards=[('Inversión',cash(r[6])),('Ganancia real' if r[13] is not None else 'Ganancia estimada',cash(r[13] if r[13] is not None else r[7]-r[6])),('Batería',str(battery)+'%' if isinstance(battery,int) and 0<=battery<=100 else 'Sin verificar'),('Devolución',str(r[10]) if r[10] else 'Sin fecha')]
    st.markdown('<div class="tl-metrics">'+''.join('<div class="tl-metric"><small>'+escape(k)+'</small><strong>'+escape(v)+'</strong></div>' for k,v in cards)+'</div>',unsafe_allow_html=True)
    tab=st.selectbox('Gestionar equipo',TABS,key='tl_equipment_tab')
    if tab=='Resumen':
        import publications
        history=query('SELECT imei,source,result FROM imei_checks WHERE inventory_id=? ORDER BY checked DESC',(oid,))
        issues=publications.risks(r[4],payload,history,r[11] or '')
        step=next_step(r,issues)
        if r[4] in ('Recibido','En revisión técnica','En reparación o mantenimiento') and st.button('Habilitar para venta',key='ready'+oid):
            from readiness import enable
            missing=enable(query,oid,payload)
            if missing: st.warning('; '.join(missing))
            else: st.rerun()
        st.write('**Progreso del equipo**')
        for label,done in [('Compra registrada',True),('Inspección registrada',bool(payload)),('Seguridad favorable',bool(payload) and not any('IMEI' in x for x in issues)),('Publicación activa',bool(r[12])),('Venta registrada',r[13] is not None)]: st.write(('✓ ' if done else '○ ')+label)
        if r[9]: st.caption('Envío: '+r[9])
        if r[11]: st.caption('Devolución: '+r[11])
        if step:
            st.button('Continuar: '+step,on_click=lambda: st.session_state.update(tl_equipment_tab=step),use_container_width=True)
        if issues and step:
            with st.expander('Qué falta revisar'):
                for issue in issues: st.write(issue)
        events=query('''SELECT CAST(purchase_date AS TEXT),'Compra registrada' FROM inventory WHERE id=? UNION ALL SELECT created,'Inspección registrada' FROM inspections WHERE inventory_id=? UNION ALL SELECT e.recorded,'Envío: ' || e.state FROM shipment_events e JOIN shipments s ON s.id=e.shipment_id WHERE s.inventory_id=? UNION ALL SELECT checked,'Consulta IMEI' FROM imei_checks WHERE inventory_id=? UNION ALL SELECT updated,'Publicación: ' || state FROM publications WHERE inventory_id=? UNION ALL SELECT CAST(sold_date AS TEXT),'Venta registrada' FROM sales WHERE inventory_id=? ORDER BY 1 DESC LIMIT 30''',(oid,)*6)
        with st.expander('Historial reciente'):
            for day,event in events: st.write(str(day)[:16]+' · '+event)
    elif tab=='Compra': inventory.edit_equipment(query,cash,oid)
    elif tab=='Envío':
        import tracking
        def navigate(page):
            mapping={'Inspección':'Inspección','Devoluciones':'Devolución'}
            if page in mapping: st.session_state.tl_equipment_tab=mapping[page]
            else: st.session_state.pop('tl_equipment_id',None)
        tracking.render(query,url,cash,navigate,send,oid)
    elif tab=='Inspección':
        import inspection
        inspection.render(query,cash,oid)
    elif tab=='Seguridad IMEI':
        import security
        security.render(query,oid)
    elif tab=='Devolución':
        import protect
        protect.render(query,url,cash,oid)
    elif tab=='Publicación':
        import publications
        publications.render(query,cash,oid)
    elif tab=='Fotos':
        import gallery
        gallery.render(query,secret,oid)
    elif tab=='Compradores':
        import seller
        seller.render(query,url,cash,send,oid)
    elif tab=='Venta':
        import finance
        finance.sales(query,url,cash,oid)
