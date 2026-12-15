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

# Preserve internal route names for existing callbacks.
GROUPS['Mi negocio'] += ['Rotación','Reinversión','Auditoría']
LABELS.update({'Rotación':'Rotación de inventario','Reinversión':'Simulador de reinversión','Auditoría':'Historial de cambios'})
NAV=[('Inicio','🏠','Inicio',['Inicio','Mi día','Buscar','Notificaciones']),('Compras','🛒','Comprar',GROUPS['Comprar']),('Mis equipos','📱','Mis equipos',GROUPS['Mis equipos']),('Ventas','🏷️','Vender',[p for p in GROUPS['Vender'] if p!='Notificaciones']),('Mi dinero','💰','Mi negocio',['Finanzas','Control financiero','Reinversión','Estadísticas']),('Inteligencia','📊','Mi negocio',['Inteligencia de precios','Rotación','Procesos','Auditoría']),('Configuración','⚙️','Configuración',GROUPS['Configuración'])]
BASIC={'Inicio','Mi día','Buscar','Notificaciones','Oportunidades','Negociaciones','Rentabilidad','Inventario','Envíos','Inspección','Devoluciones','Publicaciones','Compradores','Agenda','Ventas','Finanzas','Control financiero','Mis modelos','Optimización'}
def navigation():
    page=st.session_state.get('tl_page','Inicio')
    if page not in LABELS: page='Inicio'
    st.sidebar.image(branding.LOGO,width=64)
    st.sidebar.markdown('### '+branding.NAME)
    st.sidebar.caption('Smart Intelligence & Experience · v'+branding.VERSION)
    advanced=st.sidebar.toggle('Mostrar opciones avanzadas',key='th_advanced')
    st.sidebar.button('🔎 Buscar en TiagoHub',key='th_search',on_click=navigate,args=('Buscar',),use_container_width=True)
    for name,icon,group,pages in NAV:
        visible=[p for p in pages if advanced or p in BASIC or p==page]
        if not visible: continue
        with st.sidebar.expander(icon+' '+name,expanded=page in pages):
            for p in visible:
                st.button(LABELS[p],key='nav482_'+p,type='primary' if p==page else 'secondary',use_container_width=True,on_click=navigate,args=(p,))
    st.sidebar.caption('Las opciones avanzadas conservan todos los módulos.')
    if st.sidebar.button('Cerrar sesión',key='th_logout'):
        st.session_state.clear(); st.rerun()
    section=next((n for n,_,_,ps in NAV if page in ps),'Inicio')
    st.caption(section+' / '+LABELS[page])
    return page
