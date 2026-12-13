import datetime, uuid, base64, json
import streamlit as st
from inspection import valid_imei
SOURCES={'IMEI Colombia':'https://www.imeicolombia.com.co/ConsultaPublicaIMEI/','CRC - Estado del equipo':'https://tramitescrcom.gov.co/consultaestadoequipo/'}
RESULTS=['Sin confirmar','Sin reporte negativo','Reportado por hurto o pérdida','Bloqueado / irregular','Consulta no concluyente']
DDL="CREATE TABLE IF NOT EXISTS imei_checks(id TEXT PRIMARY KEY, inventory_id TEXT NOT NULL REFERENCES inventory(id), imei TEXT NOT NULL, source TEXT NOT NULL, result TEXT NOT NULL, checked TEXT NOT NULL, notes TEXT NOT NULL, evidence_name TEXT NOT NULL, evidence_data TEXT NOT NULL)"
def render(query, equipment_id=None):
    st.subheader('Tiagolibre Security · v3.3')
    st.caption('Consulta manual asistida. No hay conexión automática con las bases nacionales.')
    rows=query('SELECT id,model,capacity,status FROM inventory WHERE id=? ORDER BY created_at DESC',(equipment_id,)) if equipment_id is not None else query('SELECT id,model,capacity,status FROM inventory ORDER BY created_at DESC')
    if equipment_id is not None: rows=[r for r in rows if r[0]==equipment_id]
    if not rows: st.info('Registra un equipo primero.'); return
    r=rows[0] if equipment_id is not None else st.selectbox('Equipo',rows,format_func=lambda x:f'{x[1]} · {x[2]} · TL-{x[0][:8]} · {x[3]}')
    oid=r[0]
    ins=query('SELECT payload FROM inspections WHERE inventory_id=? ORDER BY created DESC LIMIT 1',(oid,))
    if not ins: st.warning('Guarda primero los IMEI en Inspección.'); return
    p=json.loads(ins[0][0]); ids=[p.get(k,'') for k in ('imei1','imei2')]; ids=[i for i in ids if i and valid_imei(i)]
    if not ids: st.warning('No hay IMEI válidos registrados.'); return
    history=query('SELECT id,imei,source,result,checked,notes,evidence_name,evidence_data FROM imei_checks WHERE inventory_id=? ORDER BY checked DESC',(oid,))
    for i in ids:
        st.markdown('**IMEI terminado en '+i[-4:]+'**')
        latest={}
        for h in history:
            if h[1]==i and h[2] not in latest: latest[h[2]]=h
        if any(h[3] in RESULTS[2:4] for h in latest.values()): st.error('Reporte o irregularidad registrada: no comercializar; revisar devolución.')
        elif latest.get('IMEI Colombia') and latest['IMEI Colombia'][3]==RESULTS[1]: st.success('Sin reporte negativo según última consulta manual: '+latest['IMEI Colombia'][4][:10])
        else: st.warning('Consulta nacional pendiente o no concluyente.')
    deadline=query('SELECT deadline,state FROM protection WHERE inventory_id=?',(oid,))
    if deadline: st.info(f'Plazo registrado de devolución: {deadline[0][0]} · {deadline[0][1]}')
    i=st.selectbox('IMEI a consultar',ids,format_func=lambda x:'•••••••••••'+x[-4:])
    if st.checkbox('Mostrar IMEI para copiar',key='reveal'+oid): st.code(i)
    source=st.selectbox('Fuente',list(SOURCES)); st.link_button('Abrir consulta oficial',SOURCES[source])
    with st.form('security'+oid):
        result=st.selectbox('Resultado observado',RESULTS)
        notes=st.text_area('Texto del resultado / observaciones')
        ev=st.file_uploader('Evidencia privada (máximo 3 MB)',type=['png','jpg','jpeg','pdf'])
        confirm=st.checkbox('Confirmo que consulté este IMEI y registré el resultado real')
        submit=st.form_submit_button('Guardar consulta')
    if submit:
        if not confirm or result==RESULTS[0]: st.error('Confirma la consulta y selecciona un resultado.'); return
        if ev and ev.size>3*1024*1024: st.error('Evidencia demasiado grande.'); return
        query('INSERT INTO imei_checks VALUES(?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,oid,i,source,result,datetime.datetime.now(datetime.timezone.utc).isoformat(),notes,ev.name if ev else '',base64.b64encode(ev.getvalue()).decode() if ev else ''))
        st.rerun()
    with st.expander('Historial de consultas'):
        for h in history:
            st.write('••••'+h[1][-4:],h[2],h[3],h[4],h[5])
            if h[7]: st.download_button('Descargar evidencia',base64.b64decode(h[7]),file_name=h[6],key='sec'+h[0])
    st.caption('Sin reporte no acredita propiedad, originalidad ni ausencia de bloqueos futuros. Repite antes de vender.')
