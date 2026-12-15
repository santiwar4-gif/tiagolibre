import datetime as dt
from zoneinfo import ZoneInfo
import streamlit as st
import pandas as pd

def shortcuts(nav):
    st.subheader('Acciones rápidas')
    actions=[('Registrar compra','Inventario'),('Evaluar oferta','Rentabilidad'),('Revisar equipo','Inspección'),('Registrar venta','Ventas'),('Ver agenda','Agenda'),('Mis pendientes','Mi día')]
    for start in (0,3):
        for col,(label,page) in zip(st.columns(3),actions[start:start+3]):
            col.button(label,key='home482_'+page,on_click=nav,args=(page,),use_container_width=True)

def render(page,q,cash):
    if page=='Rotación':
        limit=st.number_input('Días para revisar inventario',min_value=1,value=20)
        today=dt.datetime.now(ZoneInfo('America/Bogota')).date()
        rows=q("SELECT id,model,capacity,status,purchase_date,purchase_price+shipping_cost+repair_cost+other_cost FROM inventory WHERE status NOT IN ('Vendido','Devuelto','Cancelado') ORDER BY purchase_date LIMIT 500")
        for oid,model,cap,status,day,cost in rows:
            age=(today-dt.date.fromisoformat(str(day)[:10])).days
            with st.container(border=True):
                st.write(f'{model} · {cap} · {age} días desde compra');st.caption(status+' · '+cash(cost))
                if age>=limit: st.warning('Revisar rotación')
                st.button('Abrir ficha',key='age_'+oid,on_click=lambda x=oid:st.session_state.update(tl_page='Inventario',tl_equipment_id=x,tl_equipment_tab='Resumen'))
        st.caption('Antigüedad desde compra, no desde publicación. Máximo 500 equipos.')
        df=pd.DataFrame(q('SELECT i.model,COUNT(*),AVG(s.sold_date-i.purchase_date),AVG(s.price-s.cost-s.fees) FROM sales s JOIN inventory i ON i.id=s.inventory_id WHERE s.sold_date>=i.purchase_date GROUP BY i.model'),columns=['Modelo','Ventas','Días medios','Margen medio COP'])
        st.dataframe(df,hide_index=True)
    elif page=='Reinversión':
        models=q('SELECT name,buy_max,resale_min,resale_max FROM models WHERE active=1 AND buy_max>0 AND resale_min>0 AND resale_max>=resale_min ORDER BY name')
        if not models: st.info('Configura precios comerciales primero.');return
        name,buy,lo,hi=st.selectbox('Modelo',models,format_func=lambda r:r[0])
        capital=st.number_input('Capital para simular COP',min_value=0,value=0,step=100000)
        cost=st.number_input('Compra por equipo',min_value=1,value=int(buy),key='reinv_cost_'+name)
        extra=st.number_input('Gastos por equipo',min_value=0,value=0)
        sale=st.number_input('Reventa estimada',min_value=0,value=int((lo+hi)//2),key='reinv_sale_'+name)
        qty=capital//(cost+extra);margin=sale-cost-extra
        st.metric('Equipos posibles',qty);st.metric('Margen potencial',cash(qty*margin));st.metric('Capital restante',cash(capital-qty*(cost+extra)))
        if margin<100000: st.warning('Margen unitario inferior a $100.000.')
        st.caption('Simulación, no reserva dinero ni modifica precios. No predice demanda.')
    else:
        try: rows=q('SELECT happened,table_name,operation,record_key,changes FROM th_audit ORDER BY id DESC LIMIT 100')
        except Exception: st.info('Ejecuta la migración 12_experience.sql para activar auditoría.');return
        for when,table,op,key,changes in rows:
            with st.expander(f'{when} · {table} · {op}'):
                st.caption(str(key));st.json(changes)
        st.caption('Últimos 100 eventos desde la instalación; no reconstruye el pasado.')

def thumbnails(q,secret):
    from gallery import api,BUCKET
    from urllib.parse import quote
    from PIL import Image
    import io
    with st.expander('Vista previa multimedia bajo demanda'):
        rows=q("SELECT m.id,m.path,i.model FROM commercial_media m JOIN inventory i ON i.id=m.inventory_id WHERE m.mime='image/jpeg' ORDER BY m.created DESC LIMIT 50")
        if not rows: st.caption('Sin fotografías');return
        ident,path,model=st.selectbox('Fotografía',rows,format_func=lambda r:r[2]+' · '+r[0][:8])
        if st.button('Cargar miniatura'):
            try:
                raw=api(secret,'GET','object/authenticated/'+BUCKET+'/'+quote(path,safe='/')).content
                with Image.open(io.BytesIO(raw)) as im:
                    im.thumbnail((240,240));st.image(im.copy())
            except Exception: st.error('No se pudo cargar la fotografía.')
        st.caption('Miniatura local bajo demanda; no reduce la descarga original ni crea archivos adicionales.')
