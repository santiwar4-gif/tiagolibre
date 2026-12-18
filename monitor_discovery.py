"""Manual, read-only diagnostic. Never schedules requests or stores credentials."""
import json,re,time,datetime
import requests
BASE='https://api.mercadolibre.com'

def plan(item='',product='',seller='',nickname='',user_product=''):
    p='/sites/MCO/search'
    out=[('Control identidad','/users/me',{}),('Búsqueda básica',p,{'limit':1}),('Texto',p,{'q':'iphone 13','limit':1}),('Categoría',p,{'category':'MCO1055','limit':1}),('Usados',p,{'category':'MCO1055','condition':'used','limit':1}),('Precio',p,{'category':'MCO1055','price':'0-1000000','limit':1}),('Combinada',p,{'q':'iphone 13','category':'MCO1055','condition':'used','price':'0-1000000','limit':1}),('Catálogo','/products/search',{'site_id':'MCO','status':'active','q':'iphone 13','limit':1})]
    if re.fullmatch(r'\d{1,20}',seller): out.append(('Vendedor',p,{'seller_id':seller,'limit':1}))
    if re.fullmatch(r'MCO\d{1,20}',item): out.extend([('Ítem','/items/'+item,{}),('Consulta Bulk','/items/bulk',{'ids':item}),('Bulk con atributos','/items/bulk',{'ids':item,'attributes':'body.id,body.price,body.seller_id'})])
    if re.fullmatch(r'MCO\d{1,20}',product): out.extend([('Producto','/products/'+product,{}),('Ítems de catálogo','/products/'+product+'/items',{'limit':1})])
    if re.fullmatch(r'[A-Za-z0-9_-]{1,60}',nickname): out.append(('Búsqueda por nickname',p,{'nickname':nickname,'limit':1}))
    if re.fullmatch(r'MCOU\d{1,20}',user_product): out.append(('User Product','/user-products/'+user_product,{}))
    return out

def probe(spec,tokens,secret='',get=requests.get):
    label,path,params=spec; start=time.monotonic(); row={'Prueba':label,'Recurso':path,'Parámetros':json.dumps(params),'HTTP':None,'Detalle':'','Total':None,'Request ID':'','Ítems válidos':0,'Seller IDs':[],'Precios':[],'Códigos internos':[]}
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
        def extract(obj):
            if not isinstance(obj,dict): return
            if not re.fullmatch(r'MCO\d{1,20}',str(obj.get('id',''))): return
            row['Ítems válidos']+=1
            seller_id=obj.get('seller_id'); price=obj.get('price')
            if type(seller_id) is int and seller_id>0 and seller_id not in row['Seller IDs']: row['Seller IDs'].append(seller_id)
            if type(price) in (int,float) and price>=0: row['Precios'].append({'id':obj['id'],'price':price,'currency':safe(obj.get('currency_id',''))})
        if isinstance(d,dict):
            paging=d.get('paging'); results=d.get('results')
            if r.status_code==200 and path!='/users/me':
                extract(d)
                if isinstance(results,list):
                    for obj in results[:10]: extract(obj)
                if isinstance(d.get('items'),list):
                    for obj in d['items'][:10]: extract(obj)
            if isinstance(paging,dict) and isinstance(paging.get('total'),int): row['Total']=paging['total']
            elif isinstance(results,list): row['Total']=len(results)
            row['Detalle']=' | '.join(safe(d[k]) for k in ('error','code','message','error_description','cause') if k in d) if r.status_code>=400 else 'JSON recibido; verificar tipo de recurso'
        elif isinstance(d,list):
            for x in d[:10]:
                if not isinstance(x,dict): continue
                code=x.get('code'); body=x.get('body')
                if type(code) is int: row['Códigos internos'].append(code)
                if code==200 and r.status_code==200: extract(body)
            row['Detalle']='Códigos internos: '+safe(row['Códigos internos'])
            if not row['Ítems válidos']: row['Detalle']+=' | Sin ítems válidos confirmados'
        else: row['Detalle']='Respuesta no JSON; contenido omitido'
    except requests.RequestException: row['Detalle']='Error de red o tiempo de espera'
    row['ms']=round((time.monotonic()-start)*1000); return row

def render(st,tokens,expiry,secret):
    st.subheader('Smart API Discovery II · v4.8.10')
    st.caption('Pruebas manuales de solo lectura. Parámetros exploratorios; no activan el monitor ni envían alertas.')
    item=st.text_input('ID de publicación MCO (opcional, no MCOU)',value='MCO2359109043',key='md2_item').strip().upper().replace('-','')
    product=st.text_input('ID de catálogo MCO (opcional)',key='md_product').strip().upper()
    seller=st.text_input('ID numérico de vendedor (opcional)',key='md_seller').strip()
    nickname=st.text_input('Nickname del vendedor',value='MESA8160559',key='md2_nickname').strip()
    user_product=st.text_input('User Product ID (MCOU)',value='MCOU5810074051',key='md2_user_product').strip().upper()
    specs=plan(item,product,seller,nickname,user_product)
    defaults=['Control identidad','Búsqueda por nickname','Ítem','Consulta Bulk','Bulk con atributos','User Product']
    if seller: defaults.append('Vendedor')
    choices=st.multiselect('Pruebas a ejecutar',[x[0] for x in specs],default=[x for x in defaults if x in [p[0] for p in specs]],key='md2_choices')
    if st.button('Ejecutar pruebas seleccionadas',key='md_run',disabled=not tokens or time.time()>=expiry or not choices):
        rows=[]
        with st.spinner('Consultando API oficial…'):
            for spec in specs:
                if spec[0] not in choices: continue
                row=probe(spec,tokens,secret); rows.append(row)
                if row['HTTP'] in (401,429) or row['HTTP'] is None or 429 in row['Códigos internos'] or 401 in row['Códigos internos']: break
                time.sleep(.5)
        st.session_state.md_report={'fecha_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'pruebas':rows}
    report=st.session_state.get('md_report')
    if report:
        st.dataframe([{**r, **{k:json.dumps(r.get(k,[]),ensure_ascii=False) for k in ('Seller IDs','Precios','Códigos internos')}} for r in report['pruebas']],use_container_width=True)
        st.download_button('Descargar informe técnico JSON',json.dumps(report,ensure_ascii=False,indent=2),'tiagohub_diagnostico.json','application/json',key='md_download')
        st.caption('HTTP 200 no garantiza publicaciones de terceros ni permiso de monitoreo periódico. Revisa el informe antes de compartirlo.')
