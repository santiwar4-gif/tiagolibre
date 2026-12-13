import streamlit as st
GROUPS={'Inicio':['Inicio'],'Comprar':['Oportunidades','Negociaciones','Los más baratos','Rentabilidad','Historial'],'Mis equipos':['Inventario','Envíos','Inspección','Seguridad IMEI','Devoluciones'],'Vender':['Publicaciones','Ventas'],'Mi negocio':['Finanzas','Estadísticas'],'Configuración':['Mis modelos','Telegram','Alertas','Conexión','Monitor','Almacenamiento']}
LABELS={'Inicio':'Inicio','Oportunidades':'Buscar oportunidades','Negociaciones':'Negociar compras','Los más baratos':'Comparar precios','Rentabilidad':'Precios y ganancias','Historial':'Historial de ofertas','Inventario':'Registrar y ver equipos','Envíos':'Rastrear envíos','Inspección':'Revisar equipo','Seguridad IMEI':'Verificar IMEI','Devoluciones':'Controlar devoluciones','Publicaciones':'Preparar publicaciones','Ventas':'Registrar ventas','Finanzas':'Dinero y gastos','Estadísticas':'Resultados del negocio','Mis modelos':'Modelos y precios','Telegram':'Notificaciones Telegram','Alertas':'Alertas de compras','Conexión':'Conectar Mercado Libre','Monitor':'Monitor de compras','Almacenamiento':'Copias de seguridad'}
HELP={'Inicio':'Consulta tus pendientes y el estado de tu negocio.','Comprar':'Encuentra equipos y negocia su compra.','Mis equipos':'Desde la compra hasta la revisión y devolución.','Vender':'Prepara publicaciones y registra ventas cobradas.','Mi negocio':'Consulta dinero, gastos y ganancias.','Configuración':'Ajustes y herramientas avanzadas.'}
def navigate(page):
    st.session_state['tl_page']=page

def style():
    st.markdown("""<style>
    .block-container{max-width:1440px;padding-top:4rem;padding-bottom:6rem;padding-left:2rem;padding-right:2rem}
    [data-testid="stMetric"]{background:#1E293B;border:1px solid #334155;border-radius:14px;padding:.8rem;min-width:0}
    [data-testid="stMetricValue"]{font-size:clamp(1rem,2.5vw,1.7rem);color:#38BDF8}
    [data-testid="stSidebar"]{border-right:1px solid #334155}
    .tl-brand{font-size:1.4rem;font-weight:800;color:#F1F5F9}.tl-brand span{color:#38BDF8}
    h1{font-size:clamp(1.65rem,3vw,2.3rem)!important} h2{font-size:1.35rem!important}
    .st-key-tl_mobile_nav{display:none}
    .tl-metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:8px 0 16px}
    .tl-metric{background:#1E293B;border:1px solid #334155;border-radius:12px;padding:12px;min-width:0;overflow-wrap:anywhere}
    .tl-metric small{color:#CBD5E1;display:block;font-size:.8rem}.tl-metric strong{display:block;font-size:clamp(1rem,2vw,1.6rem);margin-top:5px}
    @media(max-width:768px){
      .block-container{padding:3.8rem .85rem 8rem!important}
      .tl-metrics{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
      .st-key-tl_mobile_nav{display:block;position:fixed;bottom:0;left:0;right:0;z-index:999;background:#111827;border-top:1px solid #334155;padding:6px 6px calc(8px + env(safe-area-inset-bottom));box-shadow:0 -4px 16px #0005}
      .st-key-tl_mobile_nav [data-testid="stHorizontalBlock"]{flex-wrap:nowrap!important;gap:4px!important}
      .st-key-tl_mobile_nav [data-testid="stColumn"]{width:0!important;min-width:0!important;flex:1 1 0!important}
      .st-key-tl_mobile_nav button{padding:4px 0!important;min-height:48px!important;font-size:.68rem!important;white-space:normal!important}
      .st-key-tl_mobile_nav button p{font-size:.68rem!important}
      .st-key-tl_subnav button{min-height:44px}
      [data-testid="stSidebar"]{display:none!important}
      [data-testid="stSidebarCollapsedControl"],[data-testid="stExpandSidebarButton"]{display:none!important}
    }
    </style>""",unsafe_allow_html=True)

def navigation():
    page=st.session_state.get('tl_page','Inicio')
    group=next((g for g,p in GROUPS.items() if page in p),'Inicio')
    icons={'Inicio':'🏠','Comprar':'🛒','Mis equipos':'📱','Vender':'🏷️','Mi negocio':'📊','Configuración':'⚙️'}
    st.sidebar.markdown('<div class="tl-brand">TIAGO<span>LIBRE</span></div>',unsafe_allow_html=True)
    st.sidebar.caption('Tu negocio, paso a paso · v4.1')
    for g,pages in GROUPS.items():
        st.sidebar.button(icons[g]+' '+g,key='group_'+g,type='primary' if g==group else 'secondary',use_container_width=True,on_click=navigate,args=(pages[0],))
    with st.container(key='tl_mobile_nav'):
        mobile=[('Inicio','Inicio','Inicio'),('Comprar','Comprar','Oportunidades'),('Equipos','Mis equipos','Inventario'),('Vender','Vender','Publicaciones'),('Más','Configuración','Finanzas')]
        for col,(label,g,target) in zip(st.columns(5),mobile):
            selected=group==g or (label=='Más' and group=='Mi negocio')
            col.button(('☰' if label=='Más' else icons[g])+' '+label,key='mobile_'+label,type='primary' if selected else 'secondary',use_container_width=True,on_click=navigate,args=(target,))
    if group!='Inicio':
        st.caption(group+' / '+LABELS.get(page,page))
        with st.container(key='tl_subnav'):
            options=GROUPS[group]
            if group in ('Mi negocio','Configuración'):
                options=GROUPS['Mi negocio']+GROUPS['Configuración']
            choice=st.selectbox('Ir a',options,index=options.index(page),format_func=lambda p:LABELS[p],key='tl_select_'+page)
            if choice!=page:
                navigate(choice); st.rerun()
    return page if page in LABELS else 'Inicio'
