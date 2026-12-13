import uuid
from datetime import datetime, timezone
import streamlit as st

QUESTIONS={'original':'¿Está original y funcional de todo?', 'battery':'¿En cuánto está la batería %?', 'details':'¿Qué detalle tiene o qué pieza tiene cambiada?'}
DDL="CREATE TABLE IF NOT EXISTS conversation_events(id TEXT PRIMARY KEY, negotiation_id TEXT NOT NULL REFERENCES negotiations(id) ON DELETE CASCADE, stage TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL DEFAULT '', outcome TEXT NOT NULL DEFAULT '', created TEXT NOT NULL)"

def next_stage(rows, battery=''):
    if any(not r[3].strip() for r in rows): return 'waiting'
    outcomes={r[1]:r[4] for r in rows}
    if 'original' not in outcomes: return 'original'
    if outcomes['original']=='Detalles' and 'details' not in outcomes: return 'details'
    if outcomes['original']=='Sin aclarar' or outcomes.get('details')=='Sin aclarar': return 'review'
    if 'battery' not in outcomes and not battery.strip(): return 'battery'
    if outcomes.get('battery')=='Sin aclarar': return 'review'
    return 'offer' if 'offer' not in outcomes else 'done'

def render(query, oid, battery, ideal, maximum, cash, status, name=None):
    st.markdown('#### Asistente de conversación')
    st.caption('Una pregunta a la vez. Envío manual; registra únicamente respuestas reales.')
    rows=query('SELECT id,stage,question,answer,outcome,created FROM conversation_events WHERE negotiation_id=? ORDER BY created,id',(oid,))
    for rid,stage,q,a,out,dt in rows:
        st.write('**Tú:**',q)
        if a: st.write('**Vendedor:**',a)
    if status in ('Equipo comprado','Equipo vendido','Rechazada','Cancelada'):
        st.caption('Negociación cerrada: historial disponible.'); return
    pending=next((r for r in rows if not r[3].strip()),None)
    if pending:
        rid,stage,q,*_=pending
        st.info('Esperando respuesta del vendedor.'); st.code(q,language=None)
        with st.form('reply'+rid):
            answer=st.text_area('Respuesta del vendedor')
            opts={'original':['Original y funcional','Detalles','Sin aclarar'],'details':['Detalles aclarados','Sin aclarar'],'battery':['Porcentaje informado','Sin aclarar'],'offer':['Aceptada','Rechazada','Contraoferta','Sin aclarar']}[stage]
            outcome=st.selectbox('Clasificación manual',opts)
            pct=st.number_input('Porcentaje confirmado',0,100,85) if stage=='battery' else None
            if st.form_submit_button('Guardar respuesta'):
                if not answer.strip(): st.error('Escribe la respuesta real.')
                else:
                    query('UPDATE conversation_events SET answer=?,outcome=? WHERE id=?',(answer.strip(),outcome,rid))
                    if stage=='battery' and outcome=='Porcentaje informado': query('UPDATE negotiations SET battery=? WHERE id=?',(str(pct)+'%',oid))
                    st.rerun()
        return
    stage=next_stage(rows,battery)
    if stage=='review':
        st.warning('Respuesta sin aclarar. Revisa antes de ofrecer dinero.')
        last=next((r for r in reversed(rows) if r[4]=='Sin aclarar'),None)
        if last:
            with st.form('clarify'+last[0]):
                a=st.text_area('Aclaración recibida'); opts={'original':['Original y funcional','Detalles'],'details':['Detalles aclarados'],'battery':['Porcentaje informado'],'offer':['Aceptada','Rechazada','Contraoferta']}[last[1]]
                out=st.selectbox('Resultado',opts)
                if st.form_submit_button('Registrar aclaración') and a.strip():
                    query('UPDATE conversation_events SET answer=?,outcome=? WHERE id=?',(last[3]+'\nAclaración: '+a.strip(),out,last[0])); st.rerun()
        return
    if stage=='done': st.success('Oferta respondida. Continúa en el registro de movimientos de negociación.'); return
    if stage=='offer':
        from evaluation import read_setting
        cfg=read_setting(query,'bargaining_v24:'+str(name),{'initial':630000 if str(name).lower()=='iphone 13' else ideal or 1})
        amount=st.number_input('Valor de oferta COP',min_value=1,value=max(1,int(cfg['initial'])),step=10000,key='offer'+oid)
        if maximum and amount>maximum: st.warning('Supera tu máximo de compra.')
        label=f'{amount//1000}k' if amount%1000==0 else cash(amount)
        q=f'¿Aceptas {label} para compra inmediata?'
    else: q=QUESTIONS[stage]
    q=st.text_input('Siguiente pregunta sugerida',value=q,key='question'+oid+stage+str(q))
    st.code(q,language=None)
    if st.button('Confirmar que envié esta pregunta',key='sent'+oid+stage):
        if q.strip():
            query('INSERT INTO conversation_events(id,negotiation_id,stage,question,answer,outcome,created) VALUES(?,?,?,?,?,?,?)',(uuid.uuid4().hex,oid,stage,q.strip(),'','',datetime.now(timezone.utc).isoformat())); st.rerun()
