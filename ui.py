import streamlit as st
import branding
GROUPS={'Inicio':['Inicio','Mi día','Buscar'],'Comprar':['Smart Monitor','Oportunidades','Negociaciones','Los más baratos','Rentabilidad','Historial'],'Mis equipos':['Inventario','Edición rápida','Envíos','Inspección','Seguridad IMEI','Devoluciones'],'Vender':['Publicaciones','Compradores','Agenda','Notificaciones','Ventas'],'Mi negocio':['Finanzas','Estadísticas','Control financiero','Inteligencia de precios','Procesos'],'Configuración':['Mis modelos','Telegram','Alertas','Conexión','Monitor','Diagnóstico','Perfil comercial','Multimedia','Almacenamiento','Optimización']}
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
    .ws-brand{display:flex;align-items:center;gap:10px;margin-bottom:12px}.ws-brand img{width:42px;height:42px;object-fit:contain}.ws-brand b{font-size:1.2rem}.ws-brand small{display:block;color:#94A3B8;font-size:.72rem}
    .st-key-ws_nav [data-testid="stVerticalBlock"]{gap:3px}
    .st-key-ws_nav button{border:0;justify-content:flex-start;text-align:left;min-height:40px;padding:6px 10px;background:transparent}
    .st-key-ws_nav button[kind="primary"]{background:#164E63;color:#7DD3FC}
    .st-key-ws_nav button:hover{background:#25364b}
    .st-key-ws_subnav{padding-left:14px;border-left:1px solid #334155;margin-left:12px}
    .st-key-ws_subnav button{font-size:.85rem;min-height:38px}
    @media(max-width:768px){.st-key-ws_nav button{min-height:44px}.st-key-workspace_actions [data-testid="stHorizontalBlock"]{flex-wrap:nowrap!important;gap:8px}.st-key-workspace_actions [data-testid="stColumn"]{flex:1 1 0!important;min-width:0!important;width:0!important}.st-key-workspace_actions button{font-size:.85rem;white-space:normal}}
    </style>""",unsafe_allow_html=True)

# Preserve internal route names for existing callbacks.
GROUPS['Mi negocio'] += ['Rotación','Reinversión','Auditoría']
LABELS.update({'Rotación':'Rotación de inventario','Reinversión':'Simulador de reinversión','Auditoría':'Historial de cambios'})
NAV=[('Inicio','🏠','Inicio',['Inicio','Mi día','Buscar','Notificaciones']),('Compras','🛒','Comprar',GROUPS['Comprar']),('Mis equipos','📱','Mis equipos',GROUPS['Mis equipos']),('Ventas','🏷️','Vender',[p for p in GROUPS['Vender'] if p!='Notificaciones']),('Mi dinero','💰','Mi negocio',['Finanzas','Control financiero','Reinversión','Estadísticas']),('Inteligencia','📊','Mi negocio',['Inteligencia de precios','Rotación','Procesos','Auditoría']),('Configuración','⚙️','Configuración',GROUPS['Configuración'])]
BASIC={'Inicio','Mi día','Buscar','Notificaciones','Oportunidades','Negociaciones','Rentabilidad','Inventario','Envíos','Inspección','Devoluciones','Publicaciones','Compradores','Agenda','Ventas','Finanzas','Control financiero','Mis modelos','Optimización'}
LABELS['Crear nuevo']='Crear nuevo'
LABELS['Smart Monitor']='Smart Monitor'
BASIC.add('Smart Monitor')
def navigation():
    page=st.session_state.get('tl_page','Inicio')
    if page not in LABELS: page='Inicio'
    import base64
    from pathlib import Path
    logo=base64.b64encode(Path(branding.LOGO).read_bytes()).decode()
    st.sidebar.markdown(f'<div class="ws-brand"><img src="data:image/png;base64,{logo}"><div><b>TiagoHub</b><small>Smart Workspace · {branding.VERSION}</small></div></div>',unsafe_allow_html=True)
    advanced=st.sidebar.toggle('Opciones avanzadas',key='th_advanced')
    with st.sidebar.container(key='ws_nav'):
        st.button('Crear nuevo',icon=':material/add_circle:',key='prod_create',on_click=navigate,args=('Crear nuevo',),use_container_width=True)
        st.button('Buscar en TiagoHub',icon=':material/search:',key='th_search',on_click=navigate,args=('Buscar',),use_container_width=True)
        for p,ic in [('Inicio','home'),('Mi día','today'),('Notificaciones','notifications')]:
            st.button(LABELS[p],icon=':material/'+ic+':',key='ws_direct_'+p,type='primary' if p==page else 'secondary',on_click=navigate,args=(p,),use_container_width=True)
        icons=['shopping_cart','smartphone','storefront','account_balance_wallet','analytics','settings']
        available=[]
        for (name,_,group,pages),ic in zip(NAV[1:],icons):
            visible=[p for p in pages if advanced or p in BASIC or p==page]
            if visible: available.append((name,ic,visible))
        current=next((n for n,_,ps in available if page in ps),'')
        if st.session_state.get('ws_last_page')!=page:
            st.session_state.ws_group=current
            st.session_state.ws_last_page=page
        for name,ic,pages in available:
            if name=='Mi dinero': st.caption('ADMINISTRACIÓN')
            opened=st.session_state.get('ws_group')==name
            if st.button(name+('  ▾' if opened else '  ›'),icon=':material/'+ic+':',key='ws_group_'+name,use_container_width=True):
                st.session_state.ws_group='' if opened else name;st.rerun()
            if opened:
                with st.container(key='ws_subnav'):
                    for p in pages:
                        st.button(LABELS[p],key='nav483_'+p,type='primary' if p==page else 'secondary',use_container_width=True,on_click=navigate,args=(p,))
    if st.sidebar.button('Cerrar sesión',key='th_logout'):
        st.session_state.clear();st.rerun()
    section=next((n for n,_,_,ps in NAV if page in ps),'Inicio')
    if page!='Inicio':st.caption(section+' / '+LABELS[page])
    return page
