import streamlit as st
GROUPS={'Panel':['Inicio'],'Comprar':['Oportunidades','Los más baratos','Historial','Negociaciones','Rentabilidad'],'Gestionar':['Inventario','Inspección','Seguridad IMEI','Devoluciones','Publicaciones','Ventas','Finanzas','Estadísticas'],'Configuración':['Mis modelos','Telegram','Alertas','Conexión','Monitor','Almacenamiento']}
def navigate(page):
    group=next(g for g,pages in GROUPS.items() if page in pages)
    st.session_state['nav_group']=group
    st.session_state['nav_'+group]=page

def style():
    st.markdown('''<style>
    .block-container {max-width: 1250px; padding-top: 2.6rem; padding-bottom: 3rem;}
    [data-testid="stMetric"] {background: #1E293B; border: 1px solid #334155; border-radius: 14px; padding: 1rem; color: #F1F5F9;}
    [data-testid="stMetricValue"] {font-size: clamp(1.15rem, 3vw, 1.9rem); color: #38BDF8;}
    [data-testid="stSidebar"] {border-right: 1px solid #334155;}
    .tl-brand {font-size: 1.45rem; font-weight: 800; letter-spacing: .07em; color: #F1F5F9;}
    .tl-brand span {color: #38BDF8;}
    @media(max-width: 640px) {.block-container {padding-left: 1rem; padding-right: 1rem;} [data-testid="stMetric"] {padding: .65rem;}}
    </style>''',unsafe_allow_html=True)
def navigation():
    st.sidebar.markdown('<div class="tl-brand">TIAGO<span>LIBRE</span></div>',unsafe_allow_html=True)
    st.sidebar.caption('DARK EDITION · V3.6')
    group=st.sidebar.radio('Área',list(GROUPS),key='nav_group')
    return st.sidebar.radio('Módulo',GROUPS[group],key='nav_'+group)
