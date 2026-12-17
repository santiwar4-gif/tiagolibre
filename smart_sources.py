"""Manual discovery and authenticated, read-only catalog queries."""
import re, uuid, datetime, time
from urllib.parse import urlsplit, quote
from smart_connection import probe, profit, identify

def canonical(value):
    try:
        u=urlsplit(value.strip())
        if u.scheme!='https' or u.hostname not in ('www.mercadolibre.com.co','mercadolibre.com.co','articulo.mercadolibre.com.co') or u.username or u.password or u.port not in (None,443) or not u.path.strip('/'): return None
        ref=identify(value)
        return ('https://www.mercadolibre.com.co/'+('up/' if ref[0]=='user' else 'p/')+ref[1] if ref[0]!='item' else 'https://articulo.mercadolibre.com.co/MCO-'+ref[1][3:]) if ref else 'https://'+u.hostname+u.path.rstrip('/')
    except ValueError: return None

def capture(text,names):
    matches=[]
    for name in sorted(names,key=len,reverse=True):
        if re.search(r'(?<!\w)'+re.escape(name)+r'(?!\w)',text,re.I): matches.append(name)
    model=matches[0] if matches else None
    if re.search(r'iphone\s+\d+\s+mini\b',text,re.I): model=None
    cap=re.search(r'\b(64|128|256|512)\s*gb\b|\b([12])\s*tb\b',text,re.I)
    bat=re.search(r'\b(?:bater[ií]a|bat\.?|battery(?: health)?)\s*(?:en|al|de|:)?\s*(\d{1,3})(?!\d)\s*(?:%|(?=$|[,.);\s]))',text,re.I)
    color=re.search(r'\b(blanco estelar|negro medianoche|azul|rosa|rosado|verde|rojo|morado|blanco|negro|dorado|plata|grafito)\b',text,re.I)
    condition=re.search(r'\b(usado|nuevo|reacondicionado)\b',text,re.I)
    prices=re.findall(r'(?:\$\s*|COP\s*)(\d{1,3}(?:[. ]\d{3})+|\d{5,9})(?!\d)',text,re.I)
    values={int(re.sub(r'\D','',p)) for p in prices}
    return dict(color=color.group(0) if color else "",condition=condition.group(0) if condition else "",model=model,capacity=(cap.group(1)+' GB' if cap.group(1) else cap.group(2)+' TB') if cap else '',battery=bat.group(1)+'%' if bat and 0<int(bat.group(1))<=100 else '',price=next(iter(values)) if len(values)==1 else 0)

def search_url(model,ceiling):
    return 'https://listado.mercadolibre.com.co/celulares-telefonos/celulares-smartphones/apple/usado/'+quote('-'.join(model.lower().split()),safe='-')+'_PriceRange_0COP-'+str(int(ceiling))+'COP_NoIndex_True'

def save(query,link,model,seller,capacity,battery,notes,price,resale,cost):
    key=canonical(link)
    if not key or price<=0 or resale<0 or cost<0: return 'invalid'
    if any(canonical(r[0])==key for r in query('SELECT link FROM negotiations')): return 'duplicate'
    now=datetime.datetime.now(datetime.timezone.utc).isoformat()
    query('INSERT INTO negotiations(id,model,link,seller,capacity,battery,notes,published,resale,costs,agreed,status,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(uuid.uuid4().hex,model,link.strip(),seller,capacity,battery,notes,price,resale,cost,None,'Oportunidad encontrada',now,now))
    return 'saved'

def render_catalog(st,tokens,expiry,secret):
    st.caption('Catálogo oficial: no representa todas las ofertas usadas ni confirma precios de vendedores.')
    if not tokens or time.time()>=expiry:
        st.info('Autoriza o renueva Mercado Libre para consultar el catálogo.'); return
    q=st.text_input('Buscar en catálogo',value='iPhone 13',key='ss_q')
    if st.button('Buscar catálogo',key='ss_search') and q.strip():
        row,data=probe('Buscar catálogo','/products/search',{'site_id':'MCO','status':'active','q':q.strip(),'limit':10},tokens,secret)
        st.session_state.ss_catalog=(row,data)
    if 'ss_catalog' in st.session_state:
        row,data=st.session_state.ss_catalog; st.dataframe([row])
        results=data.get('results',[]) if isinstance(data,dict) else []
        if isinstance(results,list): st.dataframe([{'ID':r.get('id'),'Nombre':r.get('name'),'Estado':r.get('status')} for r in results if isinstance(r,dict)])
    ident=st.text_input('ID de catálogo MCO',key='ss_id').strip().upper()
    if st.button('Consultar producto y publicaciones',key='ss_detail'):
        if not re.fullmatch(r'MCO\d+',ident): st.warning('Introduce un ID de catálogo válido.')
        else:
            rows=[]
            for label,path in [('Producto','/products/'+ident),('Publicaciones de catálogo','/products/'+ident+'/items')]:
                row,data=probe(label,path,{'limit':5} if label.startswith('Publicaciones') else {},tokens,secret); rows.append(row)
                if isinstance(data,dict):
                    st.write({k:data[k] for k in ('id','name','status','attributes','results','buy_box_winner') if k in data})
            st.dataframe(rows)

def render(st,query,models,commercial,tokens,expiry,secret):
    st.subheader('Smart Sources · v4.8.7.2')
    a,b,c=st.tabs(['Smart Catalog','Smart Search','Smart Capture'])
    with a: render_catalog(st,tokens,expiry,secret)
    with b:
        st.caption('Abre Mercado Libre en tu navegador. Enlaces con condición Usado y rango de 0 al límite de búsqueda configurado; verifica que Mercado Libre los aplique; no se extraen datos automáticamente.')
        for name,ceiling,on in models:
            if on and ceiling>0 and 'mini' not in name.lower(): st.link_button(f'{name} · Usado · hasta ${ceiling:,}'.replace(',','.'),search_url(name,ceiling))
    with c:
        names=[m[0] for m in models if 'mini' not in m[0].lower()]
        if not names: st.info('Configura modelos primero.'); return
        raw=st.text_area('Pega el texto de la publicación',key='ss_raw')
        if st.button('Detectar datos',key='ss_detect'):
            d=capture(raw,names)
            for k in ('capacity','battery','price','color','condition'): st.session_state['ss_'+k]=d[k]
            if d['model']: st.session_state.ss_model=d['model']
            else: st.warning('Modelo no identificado: selecciona manualmente.')
        model=st.selectbox('Modelo confirmado',names,key='ss_model')
        lo,hi,sl,sh=commercial.get(model,(None,)*4)
        link=st.text_input('Enlace de publicación',key='ss_link')
        seller=st.text_input('Vendedor',key='ss_seller')
        capacity=st.text_input('Capacidad',key='ss_capacity')
        battery=st.text_input('Batería',key='ss_battery')
        color=st.text_input('Color',key='ss_color')
        condition=st.text_input('Condición declarada',key='ss_condition')
        bm=re.fullmatch(r'\s*(\d{1,3})\s*%?\s*',battery)
        if bm and 0<int(bm.group(1))<75: st.error('Batería inferior al mínimo de 75%. No cumple el criterio técnico.')
        elif not bm or not 0<int(bm.group(1))<=100: st.warning('Batería pendiente de confirmar.')
        price=st.number_input('Precio publicado COP' ,min_value=0,step=10000,key='ss_price')
        resale=st.number_input('Reventa COP',min_value=0,value=sl or 0,step=10000,key='ss_resale_'+model)
        cost=st.number_input('Gastos COP',min_value=0,step=5000,key='ss_cost')
        target=st.number_input('Ganancia objetivo COP',min_value=0,value=100000,step=10000,key='ss_target')
        notes=st.text_area('Observaciones y estado por verificar',key='ss_notes')
        if price and resale and lo and hi:
            gain,cap=profit(price,resale,cost,target,hi); st.metric('Ganancia al precio publicado',f'${gain:,}'); st.write('Máximo a pagar:',cap)
            offer=min(price,lo,cap)
            if offer>0: st.code(f'¿Está original y funcional de todo? ¿En cuánto está la batería %? ¿Aceptas ${offer:,} para compra inmediata?'.replace(',','.'))
            st.caption('Evaluación económica únicamente. Verifica batería mínima, pantalla original e iCloud antes de comprar.')
        confirmed=st.checkbox('Confirmé los datos y quiero registrar una oportunidad real',key='ss_confirm')
        if st.button('Registrar en Negociaciones',disabled=not confirmed,key='ss_save'):
            try: result=save(query,link,model,seller,capacity,battery,notes+f"\nColor: {color}; condición declarada: {condition}",price,resale,cost)
            except Exception: st.error('No se pudo guardar. Revisa Negociaciones antes de reintentar.')
            else:
                if result=='saved': st.success('Oportunidad registrada en Compras → Negociaciones.')
                elif result=='duplicate': st.warning('Ya existe una negociación con ese enlace.')
                else: st.error('Confirma un enlace HTTPS de Mercado Libre y un precio positivo.')
