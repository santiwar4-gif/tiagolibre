import uuid
from datetime import datetime, timezone
from evaluation import read_setting, save, assess

def limits(resale,cost,goal,maximum):
    cap=max(0,resale-cost-max(100000,goal))
    return min(maximum,cap) if maximum and maximum>0 else None,cap

def suggest(initial,second,exceptional,last,counter,cap,maximum,exception=False):
    ceiling=min(cap,exceptional) if exception else min(cap,maximum or 0)
    if ceiling<=0 or last>=ceiling: return None
    target=initial if not last else second if last<second else exceptional if exception else maximum
    target=min(target or ceiling,ceiling)
    if counter and counter>0: target=min(target,counter)
    return target if target>last else None

def render(query,oid,name,published,sale,costs,ideal,maximum,cash,status):
    import streamlit as st
    st.markdown('#### Estrategia de negociación v2.4')
    key='bargaining_v24:'+name
    default={'initial':630000,'alternative':640000,'second':680000,'exceptional':720000} if name.lower().strip()=='iphone 13' else {'initial':ideal or 0,'alternative':ideal or 0,'second':maximum or 0,'exceptional':maximum or 0}
    cfg=read_setting(query,key,default)
    with st.expander('Configurar ofertas para '+name):
        with st.form('bargcfg'+oid):
            new={k:st.number_input(label,min_value=0,value=int(cfg[k]),step=5000) for k,label in [('initial','Oferta inicial'),('alternative','Oferta inicial alternativa'),('second','Segunda oferta habitual'),('exceptional','Tope excepcional personal')]}
            if st.form_submit_button('Guardar estrategia del modelo'):
                if not 0<new['initial']<=new['alternative']<=new['second']<=new['exceptional']: st.error('Los importes deben ser positivos y estar en orden ascendente.')
                else: save(query,key,new); st.rerun()
    if name.lower().strip()!='iphone 13' and cfg==default: st.caption('Valores provisionales derivados de tus precios configurados. Ajusta la estrategia del modelo.')
    ev=read_setting(query,'evaluation_v23:'+oid,{})
    resale=int(ev.get('resale',sale)); cost=costs+int(ev.get('extra',0)); goal=max(100000,int(ev.get('goal',100000)))
    normal,cap=limits(resale,cost,goal,maximum)
    st.write('Máximo habitual rentable:',cash(normal) if normal is not None else 'Sin configurar','| Límite rentable interno:',cash(cap))
    st.caption('Basado en la evaluación guardada o los datos de la negociación. Ganancia estimada, no garantizada.')
    if status in ('Equipo comprado','Equipo vendido','Rechazada','Cancelada','Oferta aceptada'): return
    rows=query('SELECT kind,amount,notes,created FROM negotiation_events WHERE negotiation_id=? ORDER BY created,id',(oid,))
    last=next((int(r[1]) for r in reversed(rows) if r[0]=='Mi oferta' and r[1]),0)
    counter=next((int(r[1]) for r in reversed(rows) if r[0]=='Contraoferta del vendedor' and r[1]),0)
    conv=query('SELECT id,stage,question,answer,outcome,created FROM conversation_events WHERE negotiation_id=? ORDER BY created,id',(oid,))
    from conversation import next_stage
    if any(not r[3].strip() for r in conv): st.info('Espera la respuesta pendiente antes de aumentar la oferta.'); return
    if not ev: st.info('Guarda primero una evaluación comercial.'); return
    result,_,_=assess(ev['price'],resale,cost,ideal,maximum,goal,ev['battery'] if ev['known'] else None,ev['Pantalla'],ev['Tipo de batería'],ev['Defectos'],read_setting(query,'battery_policy_v23:'+name,'Revisar'),ev['minimum'])
    if result=='No recomendable': st.error('La evaluación incumple un criterio técnico.'); return
    if not ev['known'] or ev['Pantalla']!='Original' or ev['Tipo de batería']=='Sin confirmar' or ev['Defectos']=='Sin confirmar': st.warning('Completa los datos técnicos antes de negociar.'); return
    if not any(r[1]=='offer' for r in conv): st.info('Realiza la primera oferta en el asistente de conversación.'); return
    if any(r[1]=='offer' and r[4]=='Aceptada' for r in conv): st.info('La oferta fue aceptada. Revisa el cierre.'); return
    if not last: st.info('Registra el importe de tu primera oferta en Movimiento para continuar.'); return
    st.write('Última oferta:',cash(last),'| Última contraoferta registrada:',cash(counter) if counter else 'Sin registrar')
    exceptional=st.checkbox('Considerar oferta excepcional',key='exception'+oid)
    if exceptional: st.warning('No revelar el límite interno al vendedor. Cada oferta excepcional requiere aprobación.')
    target=suggest(cfg['initial'],cfg['second'],cfg['exceptional'],last,counter,cap,maximum,exceptional)
    if target is None: st.info('Mantén tu oferta o espera; no hay aumento sugerido dentro del límite seleccionado.'); return
    ceiling=min(cap,cfg['exceptional']) if exceptional else min(cap,maximum or 0)
    amount=st.number_input('Siguiente oferta COP',min_value=1,value=target,step=5000,key='bargamount'+oid+str(last)+str(target))
    label=f'{amount//1000}k' if amount%1000==0 else cash(amount)
    message=st.text_area('Respuesta sugerida editable',value=f'Me interesa bastante, ¿podrías hasta {label} para compra inmediata?',key='bargmsg'+oid+str(amount))
    st.metric('Ganancia potencial',cash(resale-cost-amount))
    valid=last<amount<=ceiling and (not counter or amount<=counter)
    if not valid: st.warning('Importe fuera del margen de aumento o superior a la contraoferta registrada.')
    if st.button('Registrar oferta enviada manualmente',key='bargsent'+oid,disabled=not valid or not message.strip()):
        query('INSERT INTO negotiation_events(id,negotiation_id,kind,amount,notes,created) VALUES(?,?,?,?,?,?)',(uuid.uuid4().hex,oid,'Mi oferta',amount,message.strip(),datetime.now(timezone.utc).isoformat())); st.rerun()
    st.caption('No envía mensajes ni compra. Registra la respuesta del vendedor en Movimiento antes de continuar.')
