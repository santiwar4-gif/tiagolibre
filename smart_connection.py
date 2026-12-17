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

def render(st,tokens,expiry,client_secret):
    st.caption('Diagnóstico de solo lectura. No activa el monitor ni registra ofertas.')
    st.write('Vigencia restante (minutos):',max(0,int((expiry-time.time())/60)))
    scope=tokens.get('scope','')
    st.write('Scopes:', ' '.join(s for s in str(scope).split() if s in ('read','write','offline_access')) or 'No informado')
    item=st.text_input('ID MCO de publicación o enlace directo (opcional)',key='ml485_item')
    product=st.text_input('ID MCO de producto de catálogo (opcional)',key='ml485_product')
    category=st.text_input('ID MCO de categoría (opcional)',key='ml485_category')
    if st.button('Ejecutar diagnóstico avanzado',disabled=time.time()>=expiry):
        rows=[]
        def run(label,path,params=None):
            row,data=probe(label,path,params or {},tokens,client_secret); rows.append(row); return data
        with st.spinner('Consultando recursos de Mercado Libre…'):
            me=run('Identidad','/users/me')
            uid=str(me.get('id','')) if isinstance(me,dict) else ''
            if uid.isdigit(): run('Publicaciones de mi cuenta',f'/users/{uid}/items/search',{'limit':1})
            run('Sitio Colombia','/sites/MCO')
            run('Búsqueda general (prueba de disponibilidad)','/sites/MCO/search',{'q':'iphone 13','condition':'used','limit':1})
            if item:
                ident=item_id(item)
                if ident: run('Publicación individual','/items/'+ident)
                else: st.warning('Usa un ID MCO o un enlace directo de artículo, no un enlace corto o de catálogo.')
            if product:
                if re.fullmatch(r'MCO\d+',product.strip().upper()): run('Producto de catálogo','/products/'+product.strip().upper())
                else: st.warning('ID de catálogo inválido.')
            if category:
                if re.fullmatch(r'MCO\d+',category.strip().upper()): run('Categoría','/categories/'+category.strip().upper())
                else: st.warning('ID de categoría inválido.')
        st.session_state.ml485_results=rows
    if st.session_state.get('ml485_results'):
        st.dataframe(st.session_state.ml485_results,use_container_width=True)
        st.info('403: acceso rechazado; no implica token inválido. 401: revisar sesión. 429: esperar. Un 200 no garantiza acceso a otras operaciones.')
