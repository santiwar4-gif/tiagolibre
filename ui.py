import streamlit as st
import branding
GROUPS={'Inicio':['Inicio','Mi día','Buscar'],'Comprar':['Oportunidades','Negociaciones','Los más baratos','Rentabilidad','Historial'],'Mis equipos':['Inventario','Edición rápida','Envíos','Inspección','Seguridad IMEI','Devoluciones'],'Vender':['Publicaciones','Compradores','Agenda','Notificaciones','Ventas'],'Mi negocio':['Finanzas','Estadísticas','Control financiero','Inteligencia de precios','Procesos'],'Configuración':['Mis modelos','Telegram','Alertas','Conexión','Monitor','Diagnóstico','Perfil comercial','Multimedia','Almacenamiento','Optimización']}
LABELS={'Notificaciones':'Centro de alertas','Compradores':'Conversaciones con compradores','Agenda':'Agenda de entregas','Perfil comercial':'Perfil comercial','Multimedia':'Almacenamiento multimedia','Inicio':'Inicio','Oportunidades':'Buscar oportunidades','Negociaciones':'Negociar compras','Los más baratos':'Comparar precios','Rentabilidad':'Precios y ganancias','Historial':'Historial de ofertas','Inventario':'Mis equipos y fichas','Envíos':'Rastrear envíos','Inspección':'Revisar equipo','Seguridad IMEI':'Verificar IMEI','Devoluciones':'Controlar devoluciones','Publicaciones':'Preparar publicaciones','Ventas':'Registrar ventas','Finanzas':'Dinero y gastos','Estadísticas':'Resultados del negocio','Mis modelos':'Modelos y precios','Telegram':'Notificaciones Telegram','Alertas':'Alertas de compras','Conexión':'Conectar Mercado Libre','Monitor':'Monitor de compras','Diagnóstico':'Estado del sistema','Almacenamiento':'Copias de seguridad'}
LABELS.update({p:p for p in ('Mi día','Buscar','Control financiero','Inteligencia de precios','Procesos','Edición rápida','Optimización')})
HELP={'Inicio':'Consulta tus pendientes y el estado de tu negocio.','Comprar':'Encuentra equipos y negocia su compra.','Mis equipos':'Desde la compra hasta la revisión y devolución.','Vender':'Prepara publicaciones y registra ventas cobradas.','Mi negocio':'Consulta dinero, gastos y ganancias.','Configuración':'Ajustes y herramientas avanzadas.'}
def navigate(page):
    st.session_state['tl_page']=page
    if page=='Inventario': st.session_state.pop('tl_equipment_id',None)

def style():
    st.markdown("""<style>
    .block-container{max-width:1440px;padding-top:4rem;padding-bottom:2rem;padding-left:2rem;padding-right:2rem}
    [data-testid="stMetric"]{background:#1E293B;border:1px solid #334155;border-radius:14px;padding:.8rem;min-width:0}
    [data-testid="stMetricValue"]{font-size:clamp(1rem,2.5vw,1.7rem);color:#38BDF8}
    [data-testid="stSidebar"]{border-right:1px solid #334155}
    .tl-brand{font-size:1.4rem;font-weight:800;color:#F1F5F9}.tl-brand span{color:#38BDF8}
    h1{font-size:clamp(1.65rem,3vw,2.3rem)!important} h2{font-size:1.35rem!important}
    .tl-metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:8px 0 16px}
    .tl-metric{background:#1E293B;border:1px solid #334155;border-radius:12px;padding:12px;min-width:0;overflow-wrap:anywhere}
    .tl-metric small{color:#CBD5E1;display:block;font-size:.8rem}.tl-metric strong{display:block;font-size:clamp(1rem,2vw,1.6rem);margin-top:5px}
    @media(max-width:768px){
      .block-container{padding:3.8rem .85rem 2rem!important}
      .tl-metrics{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
      .st-key-tl_subnav button{min-height:44px}
      [data-testid="stButton"] button,[data-testid="stFormSubmitButton"] button{min-height:44px}
      [data-testid="stTextInput"] input,[data-testid="stNumberInput"] input{font-size:16px}
      .tl-metric strong{font-size:1.15rem}
    }
    </style>""",unsafe_allow_html=True)

def navigation():
    page=st.session_state.get('tl_page','Inicio')
    group=next((g for g,p in GROUPS.items() if page in p),'Inicio')
    icons={'Inicio':'🏠','Comprar':'🛒','Mis equipos':'📱','Vender':'🏷️','Mi negocio':'📊','Configuración':'⚙️'}
    st.sidebar.image(branding.LOGO,width=64)
    st.sidebar.markdown('### '+branding.NAME)
    st.sidebar.caption(branding.TAGLINE+' · v'+branding.VERSION)
    for g,pages in GROUPS.items():
        st.sidebar.button(icons[g]+' '+g,key='group_'+g,type='primary' if g==group else 'secondary',use_container_width=True,on_click=navigate,args=(pages[0],))
    if True:
        st.caption(group+' / '+LABELS.get(page,page))
        with st.container(key='tl_subnav'):
            options=GROUPS[group]
            if group in ('Mi negocio','Configuración'):
                options=GROUPS['Mi negocio']+GROUPS['Configuración']
            choice=st.selectbox('Ir a',options,index=options.index(page),format_func=lambda p:LABELS[p],key='tl_select_'+page)
            if choice!=page:
                navigate(choice); st.rerun()
    return page if page in LABELS else 'Inicio'
