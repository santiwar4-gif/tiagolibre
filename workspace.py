import json, io, base64
from html import escape
import streamlit as st
from urllib.parse import quote
ACTIONS={'Inventario':'Mis equipos','Negociaciones':'Negociar compra','Rentabilidad':'Evaluar oferta','Inspección':'Revisar equipo','Ventas':'Registrar venta','Agenda':'Agenda','Mi día':'Mis pendientes','Finanzas':'Mi dinero','Publicaciones':'Publicaciones','Envíos':'Envíos'}
DEFAULT=['Inventario','Rentabilidad','Inspección','Ventas','Agenda','Mi día']
def prefs(q):
    try:
        rows=q('SELECT value FROM settings WHERE key=?',('th_workspace_favorites',))
        v=json.loads(rows[0][0]) if rows else DEFAULT
        return [x for x in v if x in ACTIONS][:8] if isinstance(v,list) else DEFAULT
    except Exception:return DEFAULT

def shortcuts(q,nav):
    st.subheader('Acciones rápidas')
    selected=prefs(q)
    with st.container(key='workspace_actions'):
        for start in range(0,len(selected),2):
            for col,p in zip(st.columns(2),selected[start:start+2]):
                col.button(ACTIONS[p],key='ws_action_'+p,on_click=nav,args=(p,),use_container_width=True)
    with st.expander('Personalizar accesos'):
        chosen=st.multiselect('Favoritos (hasta 8)',list(ACTIONS),default=selected,format_func=ACTIONS.get,max_selections=8)
        if st.button('Guardar favoritos'):
            q('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=EXCLUDED.value',('th_workspace_favorites',json.dumps(chosen)));st.rerun()
    recent=st.session_state.get('ws_recent',[])[:5]
    if recent:
        st.caption('Equipos recientes')
        for oid in recent:
            rows=q('SELECT model,capacity FROM inventory WHERE id=?',(oid,))
            if rows: st.button(' · '.join(rows[0]),key='recent_'+oid,on_click=open_equipment,args=(oid,'Resumen'))
def open_equipment(oid,tab='Resumen'):
    st.session_state.update(tl_page='Inventario',tl_equipment_id=oid,tl_equipment_tab=tab)
    recent=st.session_state.get('ws_recent',[])
    st.session_state.ws_recent=[oid]+[x for x in recent if x!=oid][:4]
def thumbnail(secret,path):
    from gallery import api,BUCKET
    from PIL import Image
    cache=st.session_state.setdefault('ws_thumbs',{})
    if path not in cache:
        raw=api(secret,'GET','object/authenticated/'+BUCKET+'/'+quote(path,safe='/')).content
        with Image.open(io.BytesIO(raw)) as im:
            im.thumbnail((180,180)); out=io.BytesIO();im.convert('RGB').save(out,'JPEG',quality=75)
        if len(cache)>=30:cache.pop(next(iter(cache)))
        cache[path]=out.getvalue()
    return cache[path]
