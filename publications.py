import datetime as dt
import json
import re
from urllib.parse import urlparse, quote
import streamlit as st
from inspection import valid_imei, CHECKS

DDL = '''CREATE TABLE IF NOT EXISTS publications (
 inventory_id TEXT NOT NULL REFERENCES inventory(id), channel TEXT NOT NULL,
 asking INTEGER NOT NULL, target INTEGER NOT NULL, minimum INTEGER NOT NULL,
 fees INTEGER NOT NULL, state TEXT NOT NULL, link TEXT NOT NULL,
 details TEXT NOT NULL, updated TEXT NOT NULL, PRIMARY KEY(inventory_id,channel))'''
CHANNELS=['Facebook Marketplace','WhatsApp']
STATES=['Borrador','Publicada','Pausada','Retirada']

def risks(status, payload, history, protection):
    issues=[]
    if status!='Disponible para venta': issues.append('El equipo no está disponible para venta.')
    if protection in ('Solicitada','Aprobada','Enviada','Reembolso pendiente'): issues.append('Devolución activa.')
    if not payload: return issues+['Inspección pendiente.']
    checks=payload.get('checks',{})
    for k in ('Pantalla original','iCloud / bloqueo de activación','MDM','Bloqueo de operador'):
        if checks.get(k)!='Correcto': issues.append(k+': sin verificación favorable.')
    if payload.get('decision')=='Evaluar devolución': issues.append('Inspección propone devolución.')
    ids=[payload.get('imei1',''),payload.get('imei2','')]
    if not valid_imei(ids[0]) or (ids[1] and (not valid_imei(ids[1]) or ids[0]==ids[1])): issues.append('IMEI inválido o pendiente.')
    for imei in filter(None,ids):
        latest={}
        for i,source,result in history:
            if i==imei: latest.setdefault(source,result)
        if any(v in ('Reportado por hurto o pérdida','Bloqueado / irregular') for v in latest.values()): issues.append('IMEI terminado en '+imei[-4:]+': irregularidad.')
        elif latest.get('IMEI Colombia')!='Sin reporte negativo': issues.append('Consulta nacional pendiente: IMEI '+imei[-4:])
    return issues

def texts(model,capacity,battery,asking,details,cash,functional=False,original=False,icloud=False,has_box=False):
    cap=re.sub(r'\s+','',str(capacity or '')).upper()
    title=str(model).strip() + (' de '+cap if cap else '')
    lines=[]
    if functional: lines.append('Funcional de todo')
    if original: lines.append('Todo original')
    if isinstance(battery,int) and 0<=battery<=100: lines.append(f'Batería en {battery}%')
    if icloud: lines.append('Libre de iCloud')
    if has_box: lines.append('Con caja')
    if details.strip(): lines.append(details.strip())
    fb='\n'.join(lines)
    return title,fb,title+'\n\n'+fb+'\n\nPrecio: '+cash(asking)

def render(query,cash, equipment_id=None):
    st.caption('Publicación manual. Los precios de negociación son privados y no registran una venta.')
    rows=query('SELECT id,model,capacity,color,purchase_price,shipping_cost,repair_cost,other_cost,resale_price,status FROM inventory WHERE id=? ORDER BY created_at DESC',(equipment_id,)) if equipment_id is not None else query('SELECT id,model,capacity,color,purchase_price,shipping_cost,repair_cost,other_cost,resale_price,status FROM inventory ORDER BY created_at DESC')
    if equipment_id is not None: rows=[r for r in rows if r[0]==equipment_id]
    if not rows: st.info('Registra un equipo en Inventario.'); return
    oid,model,capacity,color,buy,shipping,repair,other,resale,status=rows[0] if equipment_id is not None else st.selectbox('Equipo',rows,format_func=lambda r:f'{r[1]} · {r[2]} · TL-{r[0][:8]} · {r[9]}')
    cost=sum(int(v or 0) for v in (buy,shipping,repair,other))
    ins=query('SELECT payload FROM inspections WHERE inventory_id=? ORDER BY created DESC LIMIT 1',(oid,))
    payload=json.loads(ins[0][0]) if ins else {}
    history=query('SELECT imei,source,result FROM imei_checks WHERE inventory_id=? ORDER BY checked DESC',(oid,))
    p=query('SELECT state FROM protection WHERE inventory_id=?',(oid,))
    issues=risks(status,payload,history,p[0][0] if p else '')
    for issue in issues: st.warning(issue)
    if payload and 0<=payload.get('battery',-1)<75: st.warning('Batería inferior al 75%.')
    defects=[k for k,v in payload.get('checks',{}).items() if v=='Falla']
    if defects: st.warning('Fallas registradas: '+', '.join(defects)+'. Decláralas al comprador.')
    channel=st.radio('Canal',CHANNELS,horizontal=True)
    key=oid+channel
    old=query('SELECT asking,target,minimum,fees,state,link,details FROM publications WHERE inventory_id=? AND channel=?',(oid,channel))
    default=max(int(resale or 0),cost+100000)
    a,t,m,f,s,l,d=old[0] if old else (default,default,cost+100000,0,'Borrador','','')
    asking=st.number_input('Precio de publicación',min_value=1,value=int(a),step=10000,key=key+'a')
    target=st.number_input('Precio objetivo privado',min_value=1,value=int(t),step=10000,key=key+'t')
    minimum=st.number_input('Precio mínimo privado',min_value=1,value=int(m),step=10000,key=key+'m')
    fees=st.number_input('Gastos de venta estimados',min_value=0,value=int(f),step=5000,key=key+'f')
    c=st.columns(3)
    for col,label,value in zip(c,['Ganancia publicada','Ganancia objetivo','Ganancia mínima'],[asking,target,minimum]): col.metric(label,cash(value-cost-fees))
    if minimum<cost+fees+100000: st.warning('El mínimo no conserva $100.000 de ganancia.')
    # Keep the existing database schema: store template options with the draft text.
    try:
        saved=json.loads(d)
        if not isinstance(saved,dict) or saved.get('template')!=1: saved={'text':d}
    except (ValueError,TypeError): saved={'text':d}
    checks=payload.get('checks',{})
    function_ok=all(checks.get(k)=='Correcto' for k in CHECKS['Funcionamiento'])
    original_ok=all(checks.get(k)=='Correcto' for k in CHECKS['Componentes'])
    icloud_ok=checks.get('iCloud / bloqueo de activación')=='Correcto'
    functional=st.checkbox('Funcional de todo',value=function_ok and saved.get('functional',True),disabled=not function_ok,key=key+'functional') and function_ok
    original=st.checkbox('Todo original',value=original_ok and saved.get('original',True),disabled=not original_ok,key=key+'original') and original_ok
    icloud=st.checkbox('Libre de iCloud',value=icloud_ok and saved.get('icloud',True),disabled=not icloud_ok,key=key+'icloud') and icloud_ok
    has_box=st.checkbox('Con caja',value=bool(saved.get('box',False)),key=key+'box')
    st.caption('Las afirmaciones técnicas requieren una inspección favorable. La caja se confirma manualmente.')
    details=st.text_area('Detalles adicionales o defectos reales (sin IMEI, serial ni datos privados)',value=saved.get('text',''),key=key+'d')
    if defects:
        details_public='\n'.join(filter(None,[details.strip(),'Detalles de inspección: '+', '.join(defects)]))
    else: details_public=details
    stored=json.dumps(dict(template=1,text=details,functional=functional,original=original,icloud=icloud,box=has_box),ensure_ascii=False)
    state=st.selectbox('Estado de publicación',STATES,index=STATES.index(s),key=key+'s')
    link=st.text_input('Enlace de publicación (opcional)',value=l,key=key+'l')
    title,fb,wa=texts(model,capacity,payload.get('battery'),asking,details_public,cash,functional,original,icloud,has_box)
    private=[payload.get(k,'') for k in ('imei1','imei2','serial')]
    leak=any(v and v.lower() in (title+fb+link).lower() for v in private) or bool(re.search(r'(?<!\d)\d{15}(?!\d)',title+fb))
    confirmed=st.checkbox('Confirmo que la descripción refleja el estado real y declara los defectos conocidos',key=key+'confirm')
    if leak: st.error('Retira identificadores privados antes de continuar.')
    elif not issues and confirmed:
        st.code(title,language=None); st.metric('Precio de publicación',cash(asking)); st.code(fb if channel==CHANNELS[0] else wa,language=None)
        st.download_button('Descargar texto',fb if channel==CHANNELS[0] else wa,file_name='publicacion.txt',key=key+'download')
        st.link_button('Abrir Marketplace' if channel==CHANNELS[0] else 'Compartir por WhatsApp','https://www.facebook.com/marketplace/create/item' if channel==CHANNELS[0] else 'https://wa.me/?text='+quote(wa))
    else: st.info('Puedes guardar un borrador privado; completa las verificaciones antes de exportar o marcar como publicada.')
    if st.button('Guardar publicación',key=key+'save'):
        if not asking>=target>=minimum: st.error('Precio publicado ≥ objetivo ≥ mínimo.'); return
        if leak or (link and (urlparse(link).scheme!='https' or not urlparse(link).hostname)): st.error('Revisa el texto y enlace HTTPS.'); return
        if state=='Publicada' and (issues or not confirmed): st.error('Completa verificaciones y confirma descripción.'); return
        query('INSERT INTO publications VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(inventory_id,channel) DO UPDATE SET asking=excluded.asking,target=excluded.target,minimum=excluded.minimum,fees=excluded.fees,state=excluded.state,link=excluded.link,details=excluded.details,updated=excluded.updated',(oid,channel,asking,target,minimum,fees,state,link,stored,dt.datetime.now(dt.timezone.utc).isoformat()))
        st.success('Publicación guardada. No se ha enviado a ninguna plataforma.')
    st.caption('Los estados son manuales. Registra la venta real en Ventas y retira las publicaciones externas cuando corresponda.')
    if equipment_id is not None: return
    st.dataframe(query('SELECT i.model,p.channel,p.asking,p.state,i.status FROM publications p JOIN inventory i ON i.id=p.inventory_id ORDER BY p.updated DESC'),column_config=None,use_container_width=True)
