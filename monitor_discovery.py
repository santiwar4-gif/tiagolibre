"""Manual, read-only diagnostic. Never schedules requests or stores credentials."""
import json,re,time,datetime
import requests
BASE='https://api.mercadolibre.com'

def plan(item='',product='',seller='',nickname='',user_product='',bulk_ids='MCO2359109043,MCO4582024554'):
    p='/sites/MCO/search'
    out=[('Control identidad','/users/me',{}),('Búsqueda básica',p,{'limit':1}),('Texto',p,{'q':'iphone 13','limit':1}),('Categoría',p,{'category':'MCO1055','limit':1}),('Usados',p,{'category':'MCO1055','condition':'used','limit':1}),('Precio',p,{'category':'MCO1055','price':'0-1000000','limit':1}),('Combinada',p,{'q':'iphone 13','category':'MCO1055','condition':'used','price':'0-1000000','limit':1}),('Catálogo','/products/search',{'site_id':'MCO','status':'active','q':'iphone 13','limit':1})]
    if re.fullmatch(r'\d{1,20}',seller): out.append(('Vendedor',p,{'seller_id':seller,'limit':1}))
    if re.fullmatch(r'MCO\d{1,20}',item): out.extend([('Ítem','/items/'+item,{}),('Consulta Bulk','/items/bulk',{'ids':item}),('Bulk con atributos','/items/bulk',{'ids':item,'attributes':'body.id,body.price,body.seller_id'})])
    if re.fullmatch(r'MCO\d{1,20}',product): out.extend([('Producto','/products/'+product,{}),('Ítems de catálogo','/products/'+product+'/items',{'limit':1})])
    if re.fullmatch(r'[A-Za-z0-9_-]{1,60}',nickname): out.append(('Búsqueda por nickname',p,{'nickname':nickname,'limit':1}))
    if re.fullmatch(r'MCOU\d{1,20}',user_product): out.append(('User Product','/user-products/'+user_product,{}))
    ids=[x.strip().upper() for x in bulk_ids.split(',')]
    if 1<=len(ids)<=2 and all(re.fullmatch(r'MCO\d{1,20}',x) for x in ids):
        out.append(('Bulk dos publicaciones','/items/bulk',{'ids':','.join(dict.fromkeys(ids))}))
    return out


# Only export structural information and explicitly allowed commercial fields.
def bulk_preview(value, safe, depth=0):
    if depth>=6: return '[límite de profundidad]'
    if isinstance(value,list):
        return {'tipo':'lista','longitud':len(value),'muestra':[bulk_preview(x,safe,depth+1) for x in value[:5]]}
    if isinstance(value,dict):
        allowed={'id','price','seller_id','currency_id','status','code','error','message','title','body','items','results','data','errors','cause','status_code','item_id'}
        result={'tipo':'objeto','campos':[safe(k) for k in list(value)[:40]],'valores':{}}
        for k,v in value.items():
            if k not in allowed: continue
            if isinstance(v,(dict,list)): result['valores'][k]=bulk_preview(v,safe,depth+1)
            elif k in {'title','message','error','cause'}: result['valores'][k]='[texto omitido por privacidad]'
            elif isinstance(v,str): result['valores'][k]=safe(v) if re.fullmatch(r'[A-Za-z0-9_. -]{1,80}',v) else '[omitido]'
            elif v is None or type(v) in (int,float,bool): result['valores'][k]=v
        return result
    return {'tipo':type(value).__name__,'valor':'[omitido]'}

def bulk_entries(value, depth=0):
    if depth>=6: return
    if isinstance(value,list):
        for x in value[:20]: yield from bulk_entries(x,depth+1)
    elif isinstance(value,dict):
        yield value
        for k in ('body','items','results','data','errors'):
            if isinstance(value.get(k),(list,dict)): yield from bulk_entries(value[k],depth+1)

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
        if path=='/items/bulk':
            row['Inspección Bulk']={'content_type':safe(r.headers.get('content-type','')),'estructura':bulk_preview(d,safe)}
            seen=set()
            requested=set(params.get('ids','').split(','))
            for obj in bulk_entries(d):
                code=obj.get('code',obj.get('status_code'))
                if type(code) is int: row['Códigos internos'].append(code)
                item_id=obj.get('id')
                if isinstance(item_id,str) and item_id in requested and item_id not in seen and r.status_code==200 and (code is None or code==200) and type(obj.get('price')) in (int,float) and obj['price']>0:
                    extract(obj); seen.add(item_id)
            row['Detalle']='Bulk: '+type(d).__name__+' | Ítems con precio: '+str(row['Ítems válidos'])+' | Códigos internos: '+safe(row['Códigos internos'])
        elif isinstance(d,dict):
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
    st.subheader('Smart Bulk Inspector · v4.8.10.1')
    st.caption('Pruebas manuales de solo lectura. Parámetros exploratorios; no activan el monitor ni envían alertas.')
    item=st.text_input('ID de publicación MCO (opcional, no MCOU)',value='MCO2359109043',key='md2_item').strip().upper().replace('-','')
    product=st.text_input('ID de catálogo MCO (opcional)',key='md_product').strip().upper()
    seller=st.text_input('ID numérico de vendedor (opcional)',key='md_seller').strip()
    nickname=st.text_input('Nickname del vendedor',value='MESA8160559',key='md2_nickname').strip()
    user_product=st.text_input('User Product ID (MCOU)',value='MCOU5810074051',key='md2_user_product').strip().upper()
    bulk_ids=st.text_input('IDs Bulk (hasta dos, separados por coma)',value='MCO2359109043,MCO4582024554',key='md_bulk_ids')
    specs=plan(item,product,seller,nickname,user_product,bulk_ids)
    defaults=['Control identidad','Consulta Bulk','Bulk con atributos','Bulk dos publicaciones']
    if seller: defaults.append('Vendedor')
    choices=st.multiselect('Pruebas a ejecutar',[x[0] for x in specs],default=[x for x in defaults if x in [p[0] for p in specs]],key='md_bulk_choices')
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
        st.dataframe([{**{k:v for k,v in r.items() if k!='Inspección Bulk'}, **{k:json.dumps(r.get(k,[]),ensure_ascii=False) for k in ('Seller IDs','Precios','Códigos internos')}} for r in report['pruebas']],use_container_width=True)
        for r in report['pruebas']:
            if 'Inspección Bulk' in r:
                with st.expander(r['Prueba']+' — estructura y campos permitidos'):
                    st.json(r['Inspección Bulk'])
        st.download_button('Descargar informe técnico JSON',json.dumps(report,ensure_ascii=False,indent=2),'tiagohub_diagnostico.json','application/json',key='md_download')
        st.caption('HTTP 200 no garantiza publicaciones de terceros ni permiso de monitoreo periódico. Revisa el informe antes de compartirlo.')
