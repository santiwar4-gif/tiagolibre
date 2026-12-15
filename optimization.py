"""Conservative operational tools; no automatic destructive actions."""
import datetime as dt, hashlib, io, json, zipfile, statistics
import streamlit as st
import storage
from gallery import api, BUCKET
from urllib.parse import quote

LIMIT=40_000_000

def backup(url,secret):
    data=storage.snapshot(url)
    # Settings are deliberately excluded: arbitrary keys could contain credentials.
    settings=data.pop('settings',[])
    data['workspace_preferences']=[r for r in settings if r[0]=='th_workspace_favorites']
    data['th_audit']=storage.query('SELECT id,happened,table_name,operation,record_key,changes FROM th_audit ORDER BY id',(),url)
    data['th_drafts']=storage.query('SELECT inventory_id,notes,price,base_version FROM th_drafts',(),url)
    if url:
        data['monitor_runs']=storage.query('SELECT id,started_at,finished_at,mode,status,models_checked,offers_found,new_offers,duplicates,alerts_sent,error_message FROM monitor_runs ORDER BY id',(),url)
    files={'records.json':json.dumps(data,default=str,ensure_ascii=False).encode()}
    total=len(files['records.json'])
    if total>LIMIT: raise ValueError('Registros superan 40 MB.')
    for row in data['commercial_media']:
        ident,oid,path,mime,size,*_=row
        if total+size>LIMIT: raise ValueError('Respaldo supera 40 MB; descarga archivos por equipo.')
        raw=api(secret,'GET','object/authenticated/'+BUCKET+'/'+quote(path,safe='/')).content
        if len(raw)!=size: raise ValueError('Tamaño multimedia inconsistente.')
        total+=len(raw)
        if total>LIMIT: raise ValueError('Respaldo supera 40 MB.')
        files['media/'+ident+('.jpg' if mime=='image/jpeg' else '.mp4')]=raw
    manifest={k:hashlib.sha256(v).hexdigest() for k,v in files.items()}
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for k,v in files.items(): z.writestr(k,v)
        z.writestr('manifest.json',json.dumps(manifest))
    result=out.getvalue()
    with zipfile.ZipFile(io.BytesIO(result)) as z:
        if z.testzip() or any(hashlib.sha256(z.read(k)).hexdigest()!=v for k,v in manifest.items()): raise ValueError('Integridad incorrecta')
    return result

def backup_panel(url,secret):
    st.subheader('Respaldo multimedia verificable')
    st.caption('ZIP de registros y archivos comerciales, con hashes SHA-256. Incluye auditoría, borradores y favoritos; excluye otros ajustes y secretos; no es una copia restaurable automáticamente. Contiene datos privados: guárdalo localmente.')
    if st.button('Preparar respaldo ZIP'):
        st.session_state.pop('opt_backup',None)
        try:
            with st.spinner('Verificando archivos…'): st.session_state.opt_backup=backup(url,secret)
        except Exception: st.error('No se completó el respaldo: archivo faltante, conexión o límite de 40 MB. No se generó copia parcial.')
    if 'opt_backup' in st.session_state:
        st.download_button('Descargar ZIP verificado',st.session_state.opt_backup,'tiagohub_respaldo.zip','application/zip')
        if st.button('Descartar ZIP'): st.session_state.pop('opt_backup'); st.rerun()

def media_panel(q):
    st.subheader('Uso registrado de multimedia')
    for mime,count,size in q('SELECT mime,COUNT(*),COALESCE(SUM(bytes),0) FROM commercial_media GROUP BY mime'):
        st.metric(mime,f'{size/1e6:.2f} MB',help=f'{count} archivos')
    st.caption('No representa la cuota total de Supabase. Los duplicados exactos por equipo ya se evitan al subir fotos.')
    st.write('Archivos comerciales de equipos vendidos (revisión, sin borrado)')
    rows=q("SELECT i.model,COUNT(*),SUM(m.bytes) FROM commercial_media m JOIN inventory i ON i.id=m.inventory_id WHERE i.status='Vendido' AND m.keep=0 GROUP BY i.model")
    st.dataframe(rows,column_config={0:'Modelo',1:'Archivos',2:'Bytes'})

def quick(q):
    st.caption('Edición rápida de notas y reventa estimada. No cambia estado, costos ni ventas.')
    rows=q("SELECT id,model,capacity,notes,resale_price,updated_at FROM inventory WHERE status NOT IN ('Vendido','Devuelto','Cancelado') ORDER BY created_at DESC LIMIT 100")
    if not rows: st.info('Sin equipos activos'); return
    oid,model,cap,notes,price,version=st.selectbox('Equipo activo',rows,format_func=lambda r:f'{r[1]} · {r[2]} · {r[0][:8]}')
    key='opt_draft_'+oid
    if st.session_state.pop(key+'_reset',False):
        for k in (key,key+'_n',key+'_p'): st.session_state.pop(k,None)
    try:
        persisted=q('SELECT notes,price,base_version FROM th_drafts WHERE inventory_id=?',(oid,))
    except Exception:
        persisted=[]
    initial=dict(zip(('notes','price','version'),persisted[0])) if persisted else {'notes':notes,'price':price,'version':version}
    draft=st.session_state.setdefault(key,initial)
    def save_draft():
        draft.update(notes=st.session_state[key+'_n'],price=st.session_state[key+'_p'])
    st.text_area('Notas',value=draft['notes'],key=key+'_n',on_change=save_draft)
    st.number_input('Reventa estimada COP',min_value=0,max_value=100000000,value=int(draft['price']),key=key+'_p',on_change=save_draft)
    st.caption('Borrador de sesión. Puedes conservarlo en Supabase explícitamente.')
    if st.button('Conservar borrador en Supabase'):
        try:
            q('INSERT INTO th_drafts(inventory_id,notes,price,base_version) VALUES(?,?,?,?) ON CONFLICT(inventory_id) DO UPDATE SET notes=EXCLUDED.notes,price=EXCLUDED.price,base_version=EXCLUDED.base_version',(oid,draft['notes'],draft['price'],draft['version']))
            st.success('Borrador persistente guardado.')
        except Exception: st.error('No se guardó el borrador permanente. Revisa la migración.')
    if st.button('Guardar cambios rápidos'):
        result=q("UPDATE inventory SET notes=?,resale_price=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND updated_at=? AND status NOT IN ('Vendido','Devuelto','Cancelado') RETURNING id",(draft['notes'],draft['price'],oid,draft['version']))
        if result:
            q('DELETE FROM th_drafts WHERE inventory_id=?',(oid,))
            st.session_state[key+'_reset']=True; st.success('Cambios guardados.'); st.rerun()
        else: st.warning('El registro cambió. Descarta el borrador y revisa los datos actuales.')
    if st.button('Descartar borrador'):
        q('DELETE FROM th_drafts WHERE inventory_id=?',(oid,))
        st.session_state[key+'_reset']=True
        st.rerun()

def performance():
    vals=st.session_state.get('tl_query_stats',[])
    if vals: st.metric('Mediana de consultas recientes',f'{statistics.median(vals):.1f} ms'); st.caption(f'{len(vals)} consultas; incluye espera de conexión, no renderizado.')
