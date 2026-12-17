"""Manual, read-only diagnostic. Never schedules requests or stores credentials."""
import json,re,time,datetime
import requests
BASE='https://api.mercadolibre.com'

def plan(item='',product='',seller=''):
    p='/sites/MCO/search'
    out=[('Control identidad','/users/me',{}),('Búsqueda básica',p,{'limit':1}),('Texto',p,{'q':'iphone 13','limit':1}),('Categoría',p,{'category':'MCO1055','limit':1}),('Usados',p,{'category':'MCO1055','condition':'used','limit':1}),('Precio',p,{'category':'MCO1055','price':'0-1000000','limit':1}),('Combinada',p,{'q':'iphone 13','category':'MCO1055','condition':'used','price':'0-1000000','limit':1}),('Catálogo','/products/search',{'site_id':'MCO','status':'active','q':'iphone 13','limit':1})]
    if re.fullmatch(r'\d{1,20}',seller): out.append(('Vendedor',p,{'seller_id':seller,'limit':1}))
    if re.fullmatch(r'MCO\d{1,20}',item): out.extend([('Ítem','/items/'+item,{}),('Consulta múltiple','/items',{'ids':item})])
    if re.fullmatch(r'MCO\d{1,20}',product): out.extend([('Producto','/products/'+product,{}),('Ítems de catálogo','/products/'+product+'/items',{'limit':1})])
    return out

def probe(spec,tokens,secret='',get=requests.get):
    label,path,params=spec; start=time.monotonic(); row={'Prueba':label,'Recurso':path,'Parámetros':json.dumps(params),'HTTP':None,'Detalle':'','Total':None,'Request ID':''}
    def safe(value):
        s=str(value)
        for v in (tokens.get('access_token'),tokens.get('refresh_token'),secret):
            if v: s=s.replace(str(v),'[oculto]')
        s=re.sub(r'(?i)(?:APP_USR|TEST|TG)-[\w-]+','[oculto]',s)
        s=re.sub(r'https?://\S+','[URL omitida]',s)
        return s[:350]
    try:
        r=get(BASE+path,params=params,headers={'Authorization':'Bearer '+tokens['access_token'],'Accept':'application/json'},timeout=(5,12),allow_redirects=False)
        row['HTTP']=r.status_code
        row['Request ID']=safe(r.headers.get('x-request-id',r.headers.get('x-correlation-id','')))
        try: d=r.json()
        except ValueError: d=None
        if isinstance(d,dict):
            paging=d.get('paging'); results=d.get('results')
            if isinstance(paging,dict) and isinstance(paging.get('total'),int): row['Total']=paging['total']
            elif isinstance(results,list): row['Total']=len(results)
            row['Detalle']=' | '.join(safe(d[k]) for k in ('error','code','message','error_description','cause') if k in d) if r.status_code>=400 else 'JSON recibido; verificar tipo de recurso'
        elif isinstance(d,list):
            row['Detalle']='Códigos internos: '+safe([x.get('code') for x in d if isinstance(x,dict)])
        else: row['Detalle']='Respuesta no JSON; contenido omitido'
    except requests.RequestException: row['Detalle']='Error de red o tiempo de espera'
    row['ms']=round((time.monotonic()-start)*1000); return row

def render(st,tokens,expiry,secret):
    st.subheader('Smart Monitor Discovery · v4.8.8')
    st.caption('Pruebas manuales de solo lectura. Parámetros exploratorios; no activan el monitor ni envían alertas.')
    item=st.text_input('ID de publicación MCO (opcional, no MCOU)',key='md_item').strip().upper().replace('-','')
    product=st.text_input('ID de catálogo MCO (opcional)',key='md_product').strip().upper()
    seller=st.text_input('ID numérico de vendedor (opcional)',key='md_seller').strip()
    specs=plan(item,product,seller)
    choices=st.multiselect('Pruebas a ejecutar',[x[0] for x in specs],default=['Control identidad','Búsqueda básica','Texto','Categoría','Catálogo'],key='md_choices')
    if st.button('Ejecutar pruebas seleccionadas',key='md_run',disabled=not tokens or time.time()>=expiry or not choices):
        rows=[]
        with st.spinner('Consultando API oficial…'):
            for spec in specs:
                if spec[0] not in choices: continue
                row=probe(spec,tokens,secret); rows.append(row)
                if row['HTTP'] in (401,429) or row['HTTP'] is None: break
                time.sleep(.5)
        st.session_state.md_report={'fecha_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'pruebas':rows}
    report=st.session_state.get('md_report')
    if report:
        st.dataframe(report['pruebas'],use_container_width=True)
        st.download_button('Descargar informe técnico JSON',json.dumps(report,ensure_ascii=False,indent=2),'tiagohub_diagnostico.json','application/json',key='md_download')
        st.caption('HTTP 200 no garantiza publicaciones de terceros ni permiso de monitoreo periódico. Revisa el informe antes de compartirlo.')
