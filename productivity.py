"""Additive productivity tools; existing transaction forms remain authoritative."""
import datetime as dt, uuid, time, statistics, io, zipfile, json, hashlib
import streamlit as st

ROUTES={'Nueva negociación':'Negociaciones','Registrar venta':'Ventas','Registrar gasto o aporte':'Finanzas','Agendar entrega':'Agenda'}
def create(q,cash,nav):
    st.caption('Registra una compra o abre el formulario especializado.')
    for label,page in ROUTES.items():
        st.button(label,key='prod_'+page,on_click=nav,args=(page,),use_container_width=True)
    st.subheader('Compra rápida')
    rows=q('SELECT name,buy_ideal,resale_min,resale_max FROM models ORDER BY name')
    if not rows: st.info('Configura un modelo primero.'); return
    name,ideal,lo,hi=st.selectbox('Modelo',rows,format_func=lambda r:r[0])
    with st.form('prod_buy_'+name,clear_on_submit=False):
        capacity=st.selectbox('Capacidad',['64 GB','128 GB','256 GB','512 GB','1 TB','Otra / pendiente'])
        price=st.number_input('Compra real COP',min_value=1,max_value=100000000,value=int(ideal or 1))
        resale=st.number_input('Reventa estimada COP',min_value=0,max_value=100000000,value=int((lo+hi)//2 if lo and hi else 0))
        date=st.date_input('Fecha de compra',value=dt.datetime.now(dt.timezone(dt.timedelta(hours=-5))).date(),max_value=dt.datetime.now(dt.timezone(dt.timedelta(hours=-5))).date())
        with st.expander('Detalles y gastos'):
            seller=st.text_input('Vendedor'); color=st.text_input('Color'); notes=st.text_area('Observaciones')
            shipping=st.number_input('Transporte real',min_value=0,max_value=100000000)
            repair=st.number_input('Reparación real',min_value=0,max_value=100000000)
            other=st.number_input('Otros gastos reales',min_value=0,max_value=100000000)
        confirmed=st.checkbox('Confirmo compra real, no importada de una negociación')
        submit=st.form_submit_button('Registrar compra',type='primary')
    st.metric('Margen estimado',cash(resale-price-shipping-repair-other))
    if submit and confirmed:
        oid=st.session_state.setdefault('prod_purchase_id',uuid.uuid4().hex)
        try:
            q('INSERT INTO inventory(id,model,capacity,color,seller,purchase_date,purchase_price,shipping_cost,repair_cost,other_cost,resale_price,notes) VALUES(?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING',(oid,name,capacity,color,seller,date.isoformat(),price,shipping,repair,other,resale,notes))
        except Exception: st.error('No se confirmó la compra. Reintenta sin cambiar los datos.'); return
        st.session_state.pop('prod_purchase_id',None)
        from workspace import open_equipment
        open_equipment(oid,'Resumen'); st.rerun()
    elif submit: st.warning('Confirma la compra antes de guardar.')

def benchmark(q):
    st.subheader('Medición comparable de consultas')
    st.caption('Cinco lecturas por prueba; mide conexión y consulta, no renderizado ni red móvil.')
    if st.button('Medir rendimiento ahora'):
        samples=[]
        for _ in range(5):
            start=time.perf_counter(); q('SELECT COUNT(*) FROM inventory'); samples.append((time.perf_counter()-start)*1000)
        result=round(statistics.median(samples),2)
        previous=st.session_state.get('prod_benchmark')
        st.session_state.prod_benchmark=result
        st.metric('Mediana (ms)',result,delta=round(result-previous,2) if previous is not None else None,delta_color='inverse')
    elif 'prod_benchmark' in st.session_state: st.metric('Última mediana (ms)',st.session_state.prod_benchmark)
