import json,re

def assess(price,resale,cost,ideal,maximum,goal,battery,screen,bat_type,defect,policy='Revisar',minimum=75):
    cap=resale-cost-max(100000,goal) if maximum and maximum>0 else None
    profit=resale-price-cost
    reasons=[]
    if screen=='Cambiada' or (battery is not None and battery<minimum) or (bat_type=='Cambiada' and policy=='No aceptar'):
        return 'No recomendable',cap,profit
    if cap is None or not resale: return 'Información económica pendiente',cap,profit
    if cap<=0: return 'Sin margen suficiente',cap,profit
    if price>cap: return 'Requiere negociación',cap,profit
    if screen!='Original' or battery is None or bat_type=='Sin confirmar' or defect=='Sin confirmar': return 'Información técnica pendiente',cap,profit
    if defect!='Ninguno' or (bat_type=='Cambiada' and policy!='Aceptar'): return 'Oportunidad especial · revisar',cap,profit
    if price>maximum: return 'Compra excepcional · revisar',cap,profit
    return ('Excelente oportunidad' if ideal and price<=ideal else 'Buena oportunidad'),cap,profit

def read_setting(query,key,default):
    rows=query('SELECT value FROM settings WHERE key=?',(key,))
    try: return json.loads(rows[0][0]) if rows else default
    except (ValueError,TypeError): return default

def save(query,key,value):
    query('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',(key,json.dumps(value,ensure_ascii=False)))

def pct_from(text):
    m=re.fullmatch(r'\s*(\d{1,3})\s*%?\s*',text or '')
    return int(m[1]) if m and 0<=int(m[1])<=100 else None

def render(query,oid,name,battery,published,sale,costs,agreed,ideal,maximum,cash):
    import streamlit as st
    st.markdown('#### Evaluación comercial v2.4')
    rows=query('SELECT stage,answer,outcome FROM conversation_events WHERE negotiation_id=? ORDER BY created,id',(oid,))
    original=any(s=='original' and o=='Original y funcional' for s,a,o in rows)
    pct=pct_from(battery)
    if pct is None:
        for s,a,o in reversed(rows):
            if s=='battery' and o=='Porcentaje informado':
                matches=re.findall(r'(?<!\d)(\d{1,3})\s*%',a)
                if len(matches)==1: pct=pct_from(matches[0])
                break
    key='evaluation_v23:'+oid; policykey='battery_policy_v23:'+name
    saved=read_setting(query,key,{})
    policy=read_setting(query,policykey,'Revisar')
    if original: st.caption('El vendedor declaró que el equipo es original y funcional. No es una inspección técnica.')
    for s,a,o in rows:
        if a and s in ('original','details','battery'): st.caption(s+': '+a)
    st.caption('Confirma o corrige los datos sugeridos. Los gastos adicionales se suman a los gastos ya registrados en la negociación.')
    with st.form('evaluation'+oid):
        def pick(label,opts,default):
            v=saved.get(label,default); return st.selectbox(label,opts,index=opts.index(v) if v in opts else 0)
        screen=pick('Pantalla',['Sin confirmar','Original','Cambiada'],'Original' if original else 'Sin confirmar')
        bat=pick('Tipo de batería',['Sin confirmar','Original','Cambiada'],'Original' if original else 'Sin confirmar')
        defect=pick('Defectos',['Sin confirmar','Ninguno','Con defectos'],'Ninguno' if original else 'Sin confirmar')
        details=st.text_input('Detalle del defecto',value=saved.get('details',''))
        known=st.checkbox('Porcentaje de batería conocido',value=saved.get('known',pct is not None))
        b=st.number_input('Batería %',0,100,value=int(saved.get('battery',pct if pct is not None else 75)))
        opts=['Revisar','Aceptar','No aceptar']; pol=st.selectbox('Batería cambiada: política para '+name,opts,index=opts.index(policy) if policy in opts else 0)
        price=st.number_input('Precio a evaluar (COP)',min_value=1,value=int(saved.get('price',agreed or published)),step=10000)
        resale=st.number_input('Reventa para esta evaluación',min_value=0,value=int(saved.get('resale',sale)),step=10000)
        extra=st.number_input('Gastos adicionales a los registrados',min_value=0,value=int(saved.get('extra',0)),step=5000)
        goal=st.number_input('Ganancia objetivo',min_value=0,value=int(saved.get('goal',100000)),step=10000)
        minimum=st.number_input('Batería mínima %',0,100,value=int(saved.get('minimum',75)))
        if st.form_submit_button('Guardar evaluación'):
            save(query,key,{'Pantalla':screen,'Tipo de batería':bat,'Defectos':defect,'details':details,'known':known,'battery':b,'price':price,'resale':resale,'extra':extra,'goal':goal,'minimum':minimum})
            save(query,policykey,pol); st.rerun()
    if not saved: st.info('Guarda la evaluación para obtener el resultado.'); return
    result,cap,profit=assess(saved['price'],saved['resale'],costs+saved['extra'],ideal,maximum,saved['goal'],saved['battery'] if saved['known'] else None,saved['Pantalla'],saved['Tipo de batería'],saved['Defectos'],policy,saved['minimum'])
    st.write('**'+result+'**'); st.metric('Ganancia estimada',cash(profit)); st.metric('Límite rentable excepcional',cash(max(0,cap)) if cap is not None else 'Sin configurar')
    if cap is not None and saved['price']>cap: st.caption('Reducción necesaria: '+cash(saved['price']-max(0,cap)))
    st.caption('Evaluación guardada; revisa los datos si cambian las respuestas o el precio. No autoriza compras ni verifica físicamente el equipo.')
