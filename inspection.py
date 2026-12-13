import datetime, uuid, json, base64, re
import streamlit as st

CHECKS={'Seguridad':['IMEI 1 sin reporte','IMEI 2 sin reporte','iCloud / bloqueo de activación','Bloqueo de operador','MDM'],'Componentes':['Pantalla original','Batería original','Placa base','Cámara frontal original','Cámara trasera original','Historial de piezas'],'Funcionamiento':['Face ID','True Tone','Táctil','Cámaras','Flash','Altavoces','Micrófonos','Puerto de carga','Carga inalámbrica','Wi-Fi / Bluetooth','Señal móvil','Botones','Proximidad'],'Estado físico':['Cristal frontal','Marco','Cristal trasero','Lentes','Coincide con publicación']}
OPTIONS=['Pendiente','Correcto','Falla','No aplica']
def valid_imei(s):
    if not re.fullmatch(r'[0-9]{15}',s): return False
    nums=[int(x)*(2 if i%2 else 1) for i,x in enumerate(s)]
    return sum(x//10+x%10 for x in nums)%10==0

def render(query,cash, equipment_id=None):
    st.subheader('Revisión del equipo')
    st.caption('Registro manual de 3uTools y pruebas físicas. No realiza consultas externas.')
    rows=query('SELECT id,model,capacity,status,purchase_date FROM inventory WHERE id=? ORDER BY created_at DESC',(equipment_id,)) if equipment_id is not None else query('SELECT id,model,capacity,status,purchase_date FROM inventory ORDER BY created_at DESC')
    if equipment_id is not None: rows=[r for r in rows if r[0]==equipment_id]
    if not rows: st.info('Registra primero un equipo en Inventario.'); return
    r=rows[0] if equipment_id is not None else st.selectbox('Equipo',rows,format_func=lambda x:f'{x[1]} · {x[2]} · TL-{x[0][:8]} · {x[3]}')
    oid=r[0]
    pricing=query('SELECT purchase_price,shipping_cost,repair_cost,other_cost,resale_price FROM inventory WHERE id=?',(oid,))
    if not pricing or len(pricing[0]) != 5:
        st.error('No se pudieron recuperar los precios del equipo. Revisa Inventario.')
        return
    purchase_price, shipping_cost, repair_cost, other_cost, resale_price = pricing[0]
    invested=sum(int(v or 0) for v in (purchase_price,shipping_cost,repair_cost,other_cost))
    history=query('SELECT id,created,payload,evidence_name,evidence_data FROM inspections WHERE inventory_id=? ORDER BY created DESC',(oid,))
    if history:
        st.caption(f'{len(history)} inspecciones guardadas')
        with st.expander('Historial de inspecciones'):
            for ident,created,payload,filename,data in history:
                p=json.loads(payload); st.write(str(created),p.get('decision'),p.get('battery')); st.json({k:v for k,v in p.items() if k not in ('imei1','imei2','serial')})
                if data: st.download_button('Descargar evidencia',base64.b64decode(data),file_name=filename,key='ev'+ident)
    if r[3] in ('Comprado','En tránsito','Vendido','Devuelto','Cancelado'):
        st.info('Para registrar una revisión nueva, el equipo debe estar recibido o en revisión/gestión activa. Actualiza su estado en Inventario.'); return
    old=json.loads(history[0][2]) if history else {}
    mode=st.radio('Modo de revisión',['Rápida','Detallada'],horizontal=True,key='mode'+oid)
    with st.form('inspect'+oid):
        received=st.date_input('Fecha real de recepción',value=datetime.date.fromisoformat(old['received']) if old.get('received') else datetime.date.today())
        imei1=st.text_input('IMEI 1',value=old.get('imei1',''),type='password',max_chars=15).strip()
        imei2=st.text_input('IMEI 2 (si aplica)',value=old.get('imei2',''),type='password',max_chars=15).strip()
        serial=st.text_input('Número de serie',value=old.get('serial',''),type='password')
        battery=st.number_input('Salud de batería (%; -1 = desconocida)',min_value=-1,max_value=100,value=old.get('battery',-1))
        cycles=st.number_input('Ciclos de carga (-1 = desconocidos)',min_value=-1,value=old.get('cycles',-1))
        version=st.text_input('Versión iOS',value=old.get('ios',''))
        report=st.text_area('Hallazgos de 3uTools (no equivalen a certificación)',value=old.get('report',''))
        evidence=st.file_uploader('Evidencia privada (PNG, JPG o PDF; máximo 3 MB)',type=['png','jpg','jpeg','pdf'])
        checks={}
        for group,items in CHECKS.items():
            st.markdown('**'+group+'**')
            if mode=='Rápida' and group!='Seguridad':
                confirmed=st.checkbox('Confirmo que revisé '+group.lower(),key=oid+group+'all')
                exceptions=st.multiselect('Fallas encontradas',items,default=[k for k in items if old.get('checks',{}).get(k)=='Falla'],key=oid+group+'fail')
                pending=st.multiselect('Sin revisar o no aplica (quedarán pendientes)',[k for k in items],key=oid+group+'pending')
                for name in items: checks[name]='Falla' if name in exceptions else 'Pendiente' if name in pending else 'Correcto' if confirmed else old.get('checks',{}).get(name,'Pendiente')
            else:
                for name in items: checks[name]=st.selectbox(name,OPTIONS,index=OPTIONS.index(old.get('checks',{}).get(name,'Pendiente')),key=oid+name)
        repair=st.number_input('Reparación adicional estimada (no contabilizada)',min_value=0,value=old.get('repair',0))
        resale=st.number_input('Reventa revisada estimada',min_value=0,value=int(old.get('resale',resale_price) or 0))
        notes=st.text_area('Observaciones',value=old.get('notes',''))
        decisions=['Pendiente','Evaluar venta','Evaluar reparación','Evaluar devolución']
        decision=st.selectbox('Decisión propuesta',decisions,index=decisions.index(old.get('decision','Pendiente')))
        ready=st.checkbox('Habilitar para venta si cumple los requisitos')
        submit=st.form_submit_button('Guardar revisión')
    if ready: decision='Evaluar venta'
    profit=resale-invested-repair
    st.metric('Ganancia proyectada',cash(profit)); st.caption('Estimación; no modifica finanzas ni inventario.')
    if profit<100000: st.warning('Ganancia inferior a $100.000.')
    if battery!=-1 and battery<75: st.warning('Batería inferior al 75%.')
    if checks['Pantalla original']=='Falla': st.error('Pantalla no original: evaluar devolución.')
    if any(checks[k]=='Falla' for k in CHECKS['Seguridad']): st.error('Problema de seguridad: no comercializar hasta resolver.')
    if not submit: return
    if received<datetime.date.fromisoformat(str(r[4])[:10]) or received>datetime.date.today(): st.error('Fecha de recepción inválida.'); return
    if not valid_imei(imei1) or (imei2 and (not valid_imei(imei2) or imei1==imei2)): st.error('Revisa los IMEI: 15 dígitos, dígito de control válido y distintos.'); return
    for other,payload in query('SELECT inventory_id,payload FROM inspections WHERE inventory_id<>?',(oid,)):
        p=json.loads(payload)
        if {imei1,imei2}-{''} & {p.get('imei1'),p.get('imei2')}: st.error('IMEI registrado en otro equipo. Revisa el historial antes de continuar.'); return
    if evidence and evidence.size>3*1024*1024: st.error('Evidencia demasiado grande.'); return
    if decision=='Evaluar venta' and (any(v!='Correcto' for k,v in checks.items() if k in ('IMEI 1 sin reporte','iCloud / bloqueo de activación','Pantalla original','MDM','Bloqueo de operador')) or (imei2 and checks['IMEI 2 sin reporte']!='Correcto')): st.error('Completa las verificaciones críticas antes de proponer venta.'); return
    payload=dict(received=received.isoformat(),imei1=imei1,imei2=imei2,serial=serial,battery=battery,cycles=cycles,ios=version,report=report,checks=checks,repair=repair,resale=resale,notes=notes,decision=decision)
    query('INSERT INTO inspections(id,inventory_id,created,payload,evidence_name,evidence_data) VALUES(?,?,?,?,?,?)',(uuid.uuid4().hex,oid,datetime.datetime.now(datetime.timezone.utc).isoformat(),json.dumps(payload,ensure_ascii=False),evidence.name if evidence else '',base64.b64encode(evidence.getvalue()).decode() if evidence else ''))
    if ready:
        from readiness import enable
        issues=enable(query,oid,payload)
        if issues:
            st.warning('Revisión guardada. Falta: '+'; '.join(issues)); return
        st.success('Equipo habilitado para venta.')
    else: st.success('Inspección guardada.')
    st.rerun()
