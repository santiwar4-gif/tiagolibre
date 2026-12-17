"""Read-only API probes; no database writes or credential logging."""
import re, time
import requests
BASE='https://api.mercadolibre.com'

def error_detail(response, secrets=()):
    try: data=response.json()
    except ValueError: return 'Respuesta no JSON; contenido omitido.'
    if not isinstance(data,dict): return 'Respuesta inesperada.'
    parts=[]
    for key in ('error','message','error_description'):
        val=data.get(key)
        if isinstance(val,str):
            for secret in secrets:
                if secret: val=val.replace(str(secret),'[oculto]')
            val=re.sub(r'(?i)(?:APP_USR|TG|TEST)-[\w-]+','[oculto]',val)
            val=re.sub(r'https?://\S+','[URL omitida]',val)
            parts.append(f'{key}: {val[:250]}')
    return ' | '.join(parts) or 'Sin detalle de error.'

def item_id(value):
    value=value.strip().upper()
    if re.fullmatch(r'MCO-?\d+',value): return value.replace('-','')
    from urllib.parse import urlsplit
    try: url=urlsplit(value.lower())
    except ValueError: return None
    if url.scheme!='https' or url.hostname not in ('articulo.mercadolibre.com.co','www.mercadolibre.com.co','mercadolibre.com.co'): return None
    match=re.search(r'(?i)(?:^|/)MCO-(\d+)(?:[-/]|$)',url.path)
    return 'MCO'+match.group(1) if match else None

def probe(label,path,params,tokens,client_secret=''):
    start=time.monotonic()
    row={'Prueba':label,'Recurso':path}
    try:
        r=requests.get(BASE+path,params=params,headers={'Authorization':'Bearer '+tokens['access_token'],'Accept':'application/json'},timeout=(5,12),allow_redirects=False)
        row['HTTP']=r.status_code
        data=None
        if 200<=r.status_code<300:
            try: data=r.json()
            except ValueError: pass
            row['Detalle']='Respuesta JSON recibida' if data is not None else 'Respuesta no JSON'
            if isinstance(data,dict) and isinstance(data.get('paging'),dict): row['Detalle']+='; total: '+str(data['paging'].get('total','no informado'))
        else: row['Detalle']=error_detail(r,(tokens.get('access_token'),tokens.get('refresh_token'),client_secret))
        row['ms']=round((time.monotonic()-start)*1000)
        return row,data
    except requests.RequestException:
        row.update(HTTP='Sin respuesta',Detalle='Error de red o tiempo de espera',ms=round((time.monotonic()-start)*1000))
        return row,None

def identify(value, kind='auto'):
    from urllib.parse import urlsplit
    value=value.strip()
    if re.fullmatch(r'MCOU\d+',value,re.I): return ('user',value.upper())
    if re.fullmatch(r'MCO-?\d+',value,re.I):
        return ('catalog' if kind=='catalog' else 'item',value.upper().replace('-','')) if kind!='auto' or '-' in value else None
    try: u=urlsplit(value)
    except ValueError: return None
    if u.scheme!='https' or u.hostname not in ('www.mercadolibre.com.co','mercadolibre.com.co','articulo.mercadolibre.com.co') or u.username or u.password: return None
    for pattern,k in [(r'/up/(MCOU\d+)(?:/|$)','user'),(r'/p/(MCO\d+)(?:/|$)','catalog'),(r'/(MCO-\d+)(?:[-/]|$)','item')]:
        m=re.search(pattern,u.path,re.I)
        if m: return k,m.group(1).upper().replace('-','')
    return None

def discover(run,ref):
    kind,ident=ref
    data=run({'user':'Producto de usuario','catalog':'Catálogo','item':'Publicación individual'}[kind],{'user':'/user-products/','catalog':'/products/','item':'/items/'}[kind]+ident)
    records=[]
    if not isinstance(data,dict): return records
    records.append((kind,data))
    if kind=='user':
        seller=str(data.get('user_id',''))
        if seller.isdigit():
            found=run('Publicaciones asociadas',f'/users/{seller}/items/search',{'user_product_id':ident,'limit':5})
            ids=found.get('results',[]) if isinstance(found,dict) else []
            if isinstance(ids,list):
                for item in ids[:5]:
                    if isinstance(item,str) and re.fullmatch(r'MCO\d+',item):
                        detail=run('Publicación asociada','/items/'+item)
                        if isinstance(detail,dict): records.append(('item',detail))
    return records

def profit(price,resale,cost,target,maximum):
    return resale-price-cost,max(0,min(maximum,resale-cost-target))

def render(st,tokens,expiry,client_secret,commercial=None):
    st.caption('Smart Discovery · Solo lectura · Monitor en simulación')
    st.write('Vigencia restante (minutos):',max(0,int((expiry-time.time())/60)))
    st.write('Scopes:', ' '.join(s for s in str(tokens.get('scope','')).split() if s in ('read','write','offline_access')) or 'No informado')
    value=st.text_input('Enlace o identificador MCO / MCOU (opcional)',key='ml486_ref')
    mode=st.selectbox('Tipo de identificador', ['Automático','Publicación','Catálogo'])
    category=st.text_input('ID de categoría (opcional)',value='MCO1055')
    if st.button('Ejecutar diagnóstico avanzado',disabled=time.time()>=expiry):
        rows=[]; records=[]
        def run(label,path,params=None):
            row,data=probe(label,path,params or {},tokens,client_secret); rows.append(row); return data
        with st.spinner('Consultando recursos oficiales…'):
            me=run('Identidad','/users/me'); uid=str(me.get('id','')) if isinstance(me,dict) else ''
            if uid.isdigit(): run('Publicaciones de mi cuenta',f'/users/{uid}/items/search',{'limit':1})
            run('Sitio Colombia','/sites/MCO')
            run('Búsqueda general','/sites/MCO/search',{'q':'iphone 13','condition':'used','limit':1})
            if category:
                if re.fullmatch(r'MCO\d+',category.strip().upper()): run('Categoría','/categories/'+category.strip().upper())
                else: st.warning('ID de categoría inválido.')
            if value:
                ref=identify(value,{'Automático':'auto','Publicación':'item','Catálogo':'catalog'}[mode])
                if ref: records=discover(run,ref)
                else: st.warning('Enlace no reconocido. Para MCO sin guion selecciona Publicación o Catálogo. No elimines la U.')
        st.session_state.ml485_results=rows
        st.session_state.ml486_records=records
    if st.session_state.get('ml485_results'):
        st.dataframe(st.session_state.ml485_results,use_container_width=True)
        st.info('403: acceso rechazado. 401: revisar sesión. 429: esperar. Un 200 no garantiza acceso a otros recursos.')
    for kind,data in st.session_state.get('ml486_records',[]):
        st.write(str(data.get('title') or data.get('name') or data.get('id') or 'Producto'))
        st.write('Tipo:',kind,'| Estado:',str(data.get('status','No informado')))
        attrs=data.get('attributes',[])
        if isinstance(attrs,list):
            st.dataframe([{'Característica':a.get('name',a.get('id','')),'Valor':a.get('value_name','No informado')} for a in attrs if isinstance(a,dict)],use_container_width=True)
        st.write('Condición:',str(data.get('condition','Consultar atributos')))
        st.write('Precio:',data.get('price','No informado'),data.get('currency_id',''))
    st.subheader('Evaluar oportunidad')
    st.caption('Selecciona el modelo y confirma el precio manualmente. No verifica batería, originalidad ni disponibilidad.')
    if commercial:
        model=st.selectbox('Modelo comercial',list(commercial))
        lo,hi,sl,sh=commercial[model]
        if all(isinstance(x,int) and x>0 for x in (lo,hi,sl,sh)) and lo<=hi and sl<=sh:
            price=st.number_input('Precio de compra COP',min_value=0,step=10000,value=0)
            resale=st.number_input('Reventa estimada COP',min_value=0,step=10000,value=sl)
            cost=st.number_input('Costos adicionales COP',min_value=0,step=10000,value=0)
            target=st.number_input('Ganancia objetivo COP',min_value=0,step=10000,value=100000)
            if price>0:
                gain,cap=profit(price,resale,cost,target,hi)
                st.metric('Ganancia estimada COP',f'{gain:,}')
                st.write('Máximo a pagar COP:',cap,'| Oferta inicial de referencia:',min(price,lo,cap))
                st.write('Cumple objetivo financiero' if price<=cap else 'Requiere negociación o descarte')
        else: st.warning('Configura los precios comerciales del modelo.')
