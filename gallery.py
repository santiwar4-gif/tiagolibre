import io, uuid, hashlib, datetime as dt
import requests, streamlit as st
from PIL import Image, ImageOps
from urllib.parse import quote
from seller import now,profile
BUCKET='tiagolibre-commercial'
def api(secret,method,path,**kwargs):
    base=str(secret('SUPABASE_URL')).rstrip('/'); key=str(secret('SUPABASE_SERVICE_ROLE_KEY'))
    if not base or not key: raise ValueError('Configura SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY en Streamlit Secrets.')
    headers={'Authorization':'Bearer '+key,'apikey':key,**kwargs.pop('headers',{})}
    r=requests.request(method,base+'/storage/v1/'+path,headers=headers,timeout=40,**kwargs)
    if not 200 <= r.status_code < 300: raise ValueError(f'Storage: {method} HTTP {r.status_code}. Revisa la conexión y los permisos del servidor.')
    return r

def compress(data):
    from pillow_heif import register_heif_opener
    register_heif_opener(); Image.MAX_IMAGE_PIXELS=40_000_000
    with Image.open(io.BytesIO(data)) as im:
        if im.width*im.height>40_000_000:raise ValueError('Imagen demasiado grande')
        im=ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((1600,1600))
        for quality in (82,72,60,48):
            out=io.BytesIO(); im.save(out,'JPEG',quality=quality,optimize=True)
            if out.tell()<=300000:break
        return out.getvalue()
def render(q,secret,oid=None):
    rows=q('SELECT id,model,capacity,status FROM inventory'+(' WHERE id=?' if oid else '')+' ORDER BY created_at DESC',(oid,) if oid else ())
    if not rows:st.info('Sin equipos');return
    oid,model,cap,status=rows[0] if oid else st.selectbox('Equipo',rows,format_func=lambda x:f'{x[1]} · {x[2]} · {x[0][:8]}')
    st.caption('Solo material comercial. No subas IMEI, números de serie ni datos personales. Las fotos se convierten a JPEG sin metadatos.')
    with st.form('gallery'+oid):
        files=st.file_uploader('Fotos o videos MP4 ya comprimidos',type=['jpg','jpeg','png','webp','heic','heif','mp4'],accept_multiple_files=True); keep=st.checkbox('Conservar como evidencia histórica'); label=st.text_input('Descripción'); ok=st.checkbox('Revisé que no contienen datos privados')
        submitted=st.form_submit_button('Guardar archivos')
        if submitted and not ok: st.warning('Confirma que los archivos no contienen datos privados.')
        elif submitted and not files: st.warning('Selecciona al menos un archivo.')
        elif submitted:
            for f in files:
                try:
                    raw=f.getvalue()
                    if f.name.lower().endswith('.mp4'):
                        if len(raw)>5_000_000 or raw[4:8]!=b'ftyp':raise ValueError('MP4 válido de máximo 5 MB; comprímelo antes de subir.')
                        data=raw; mime='video/mp4'; ext='mp4'
                    else:data=compress(raw);mime='image/jpeg';ext='jpg'
                    ident=hashlib.sha256(oid.encode()+data).hexdigest(); path=oid+'/'+ident+'.'+ext
                    existing=q('SELECT path FROM commercial_media WHERE id=?',(ident,))
                    if existing and existing[0][0]!=path:
                        raise ValueError('La ruta registrada no coincide. No se modificó el registro.')
                    # Reupload identical content also repairs missing objects.
                    api(secret,'POST','object/'+BUCKET+'/'+quote(path,safe='/'),files={'file':(ident+'.'+ext,data,mime)},headers={'x-upsert':'true','Cache-Control':'no-cache'})
                    response=api(secret,'GET','object/authenticated/'+BUCKET+'/'+quote(path,safe='/'),headers={'Cache-Control':'no-cache','Accept-Encoding':'identity'})
                    stored=response.content
                    if stored!=data:
                        content_type=response.headers.get('Content-Type','desconocido').split(';')[0]
                        raise ValueError(f'Storage devolvió contenido diferente. Enviado: {len(data)} bytes; recibido: {len(stored)} bytes; tipo: {content_type}. No se creó un registro nuevo.')
                    q('INSERT INTO commercial_media (id,inventory_id,path,mime,bytes,label,keep,created) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT (id) DO NOTHING',(ident,oid,path,mime,len(data),label,int(keep),now()))
                    if not q('SELECT id FROM commercial_media WHERE id=?',(ident,)):
                        raise ValueError('Archivo subido, pero no se confirmó el registro. Reintenta con el mismo archivo.')
                    st.success(('Archivo verificado o recuperado: ' if existing else 'Guardado y verificado: ')+f.name)
                except requests.RequestException:
                    st.error('No se pudo conectar con Storage. Revisa la conexión del servidor y vuelve a intentar.')
                except Exception as e:
                    st.error(str(e) if isinstance(e,ValueError) else 'No se pudo completar el guardado. Reintenta con el mismo archivo.')
    for ident,path,mime,size,label,keep in q('SELECT id,path,mime,bytes,label,keep FROM commercial_media WHERE inventory_id=? ORDER BY created DESC',(oid,)):
        st.write(f'{label or mime} · {size/1024:.0f} KB'+(' · Protegido' if keep else ''))
        if st.button('Preparar descarga',key='media'+ident):
            try:
                data=api(secret,'GET','object/authenticated/'+BUCKET+'/'+quote(path,safe='/')).content
                if mime=='image/jpeg':st.image(data,width=240)
                st.download_button('Descargar archivo',data,file_name=ident[:12]+('.jpg' if mime=='image/jpeg' else '.mp4'),mime=mime,key='dl'+ident)
            except Exception:st.error('No se pudo recuperar el archivo.')
        if not keep and st.button('Proteger archivo',key='keep'+ident):q('UPDATE commercial_media SET keep=1 WHERE id=?',(ident,));st.rerun()
def storage_panel(q,secret):
    total=q('SELECT COALESCE(SUM(bytes),0) FROM commercial_media')[0][0];st.metric('Material comercial registrado',f'{total/1e6:.2f} MB');st.caption('No incluye otros buckets ni archivos huérfanos.')
    cutoff=(dt.date.today()-dt.timedelta(days=profile(q)['retention'])).isoformat()
    rows=q("SELECT m.id,m.path,m.bytes,i.model FROM commercial_media m JOIN inventory i ON i.id=m.inventory_id JOIN sales s ON s.inventory_id=i.id WHERE m.keep=0 AND s.sold_date<=? AND i.status='Vendido' ORDER BY m.created DESC",(cutoff,))
    st.warning('Limpieza manual: protege antes las fotos históricas y comprueba garantías, reclamaciones y obligaciones de conservación. No se eliminan archivos automáticamente.')
    for ident,path,size,model in rows:
        with st.expander(f'{model} · {size/1024:.0f} KB · {ident[:8]}'):
            ok=st.checkbox('Tengo respaldo y no hay reclamaciones ni obligación de conservar',key='confirm'+ident)
            if st.button('Eliminar definitivamente',key='delete'+ident,disabled=not ok):
                try:api(secret,'DELETE','object/'+BUCKET,json={'prefixes':[path]});q('DELETE FROM commercial_media WHERE id=? AND keep=0',(ident,));st.rerun()
                except Exception:st.error('No se confirmó la eliminación.')
