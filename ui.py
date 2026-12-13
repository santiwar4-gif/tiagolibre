import streamlit as st
GROUPS={'Inicio':['Inicio'],'Comprar':['Oportunidades','Negociaciones','Los más baratos','Rentabilidad','Historial'],'Mis equipos':['Inventario','Envíos','Inspección','Seguridad IMEI','Devoluciones'],'Vender':['Publicaciones','Ventas'],'Mi negocio':['Finanzas','Estadísticas'],'Configuración':['Mis modelos','Telegram','Alertas','Conexión','Monitor','Almacenamiento']}
LABELS={'Inicio':'Inicio','Oportunidades':'Buscar oportunidades','Negociaciones':'Negociar compras','Los más baratos':'Comparar precios','Rentabilidad':'Precios y ganancias','Historial':'Historial de ofertas','Inventario':'Registrar y ver equipos','Envíos':'Rastrear envíos','Inspección':'Revisar equipo','Seguridad IMEI':'Verificar IMEI','Devoluciones':'Controlar devoluciones','Publicaciones':'Preparar publicaciones','Ventas':'Registrar ventas','Finanzas':'Dinero y gastos','Estadísticas':'Resultados del negocio','Mis modelos':'Modelos y precios','Telegram':'Notificaciones Telegram','Alertas':'Alertas de compras','Conexión':'Conectar Mercado Libre','Monitor':'Monitor de compras','Almacenamiento':'Copias de seguridad'}
HELP={'Inicio':'Consulta tus pendientes y el estado de tu negocio.','Comprar':'Encuentra equipos y negocia su compra.','Mis equipos':'Desde la compra hasta la revisión y devolución.','Vender':'Prepara publicaciones y registra ventas cobradas.','Mi negocio':'Consulta dinero, gastos y ganancias.','Configuración':'Ajustes y herramientas avanzadas.'}
def navigate(page):
    st.session_state['tl_page']=page

def style():
    st.markdown('''<style>.block-container{max-width:1200px;padding-top:2rem;padding-bottom:3rem} [data-testid="stMetric"]{background:#1E293B;border:1px solid #334155;border-radius:14px;padding:1rem} [data-testid="stMetricValue"]{font-size:clamp(1.1rem,3vw,1.8rem);color:#38BDF8} [data-testid="stSidebar"]{border-right:1px solid #334155} .tl-brand{font-size:1.6rem;font-weight:800;color:#F1F5F9}.tl-brand span{color:#38BDF8} @media(max-width:640px){.block-container{padding-left:1rem;padding-right:1rem}} </style>''',unsafe_allow_html=True)
def navigation():
    page=st.session_state.get('tl_page','Inicio')
    group=next((g for g,p in GROUPS.items() if page in p),'Inicio')
    st.sidebar.markdown('<div class="tl-brand">TIAGO<span>LIBRE</span></div>',unsafe_allow_html=True)
    st.sidebar.caption('Tu negocio, paso a paso · v4.0')
    for g,pages in GROUPS.items():
        st.sidebar.button(g,key='group_'+g,type='primary' if g==group else 'secondary',use_container_width=True,on_click=navigate,args=(pages[0],))
    st.caption(group+' / '+LABELS.get(page,page))
    st.caption(HELP[group])
    if group!='Inicio':
        for start in range(0,len(GROUPS[group]),3):
            subset=GROUPS[group][start:start+3]
            for col,p in zip(st.columns(len(subset)),subset):
                col.button(LABELS[p],key='sub_'+p,type='primary' if p==page else 'secondary',use_container_width=True,on_click=navigate,args=(p,))
        st.divider()
    return page if page in LABELS else 'Inicio'
