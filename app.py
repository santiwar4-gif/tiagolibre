import streamlit as st
import sqlite3, requests, re, os
from pathlib import Path
st.set_page_config(page_title='Tiagolibre v1.0',page_icon='📱',layout='wide')
db=sqlite3.connect(Path(__file__).with_name('tiagolibre.db'))
db.execute('CREATE TABLE IF NOT EXISTS models(name TEXT PRIMARY KEY, price INTEGER, active INTEGER)')
db.execute('CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT)')
db.execute('CREATE TABLE IF NOT EXISTS offers(id TEXT PRIMARY KEY,model TEXT,title TEXT,price INTEGER,url TEXT)')
if not db.execute("SELECT 1 FROM settings WHERE key='initialized'").fetchone():
 db.executemany('INSERT INTO models VALUES(?,?,1)', [('iPhone '+n,p) for n,p in [('11',600000),('12',700000),('13',1000000),('14',1200000),('15',1700000),('15 Pro',2000000),('16',2000000)]])
 db.execute("INSERT INTO settings VALUES('initialized','1')");db.commit()
def money(p): return '$'+f'{p:,}'.replace(',','.')
def match(title,model):
 m=re.search(r'\biphone\s*(\d+)\s*(pro\s*max|pro|plus|mini|e)?\b',title.lower())
 return bool(m and ('iphone '+m[1]+(' '+re.sub(r'\s+',' ',m[2]) if m[2] else '')).strip()==model.lower() and not re.search(r'\b(repuesto[s]?|bypass|replica|réplica|clon|bloqueado|no enciende|solo caja)\b',title.lower()))
st.title('📱 Tiagolibre v1.0');st.caption('Radar de oportunidades · Mercado Libre Colombia')
page=st.sidebar.radio('Menú',['Oportunidades','Mis modelos','Conexión y alertas'])
models=db.execute('SELECT * FROM models ORDER BY name').fetchall()
if page=='Mis modelos':
 for name,price,active in models:
  with st.form('edit'+name):
   a,b,c,d,e=st.columns([3,2,1,1,1]);a.write(name);p=b.number_input('Máximo COP',min_value=1,value=price,step=10000);on=c.checkbox('Activo',bool(active));save=d.form_submit_button('Guardar');delete=e.form_submit_button('Eliminar')
   if save or delete:
    if delete: db.execute('DELETE FROM models WHERE name=?',(name,))
    else: db.execute('UPDATE models SET price=?,active=? WHERE name=?',(p,int(on),name))
    db.commit();st.rerun()
 with st.form('add'):
  n=st.text_input('Nuevo modelo');p=st.number_input('Precio máximo COP',min_value=1,value=1000000,step=10000)
  if st.form_submit_button('Agregar'):
   n=n.strip()
   if not n or 'mini' in n.lower(): st.error('Nombre inválido o modelo Mini excluido.')
   elif any(x[0].lower()==n.lower() for x in models):st.error('Ya existe.')
   else: db.execute('INSERT INTO models VALUES(?,?,1)',(n,p));db.commit();st.rerun()
elif page=='Conexión y alertas':
 st.info('La búsqueda requiere acceso autorizado al endpoint de Mercado Libre. Las credenciales se mantienen en la sesión, no en la base de datos.')
 for key,label in [('access','Token de acceso Mercado Libre'),('bot','Token del bot Telegram'),('chat','Chat ID Telegram')]:
  st.text_input(label,type='password',key='widget_'+key,value=st.session_state.get(key,''),on_change=lambda k=key: st.session_state.update({k:st.session_state['widget_'+k]}))
 if st.button('Probar Telegram'):
  try:
   r=requests.post('https://api.telegram.org/bot'+st.session_state.bot+'/sendMessage',json={'chat_id':st.session_state.chat,'text':'Tiagolibre: prueba de conexión'},timeout=15);st.success('Mensaje enviado') if r.ok else st.error('Telegram rechazó la solicitud.')
  except requests.RequestException:st.error('No se pudo conectar.')
else:
 st.warning('Versión inicial: búsqueda manual de prueba. No monitorea en segundo plano ni garantiza cobertura completa.')
 if st.button('Consultar Mercado Libre'):
  token=st.session_state.get('access',''); headers={'Authorization':'Bearer '+token} if token else {}
  for name,cap,active in models:
   if not active:continue
   try:
    r=requests.get('https://api.mercadolibre.com/sites/MCO/search',params={'q':name,'condition':'used','sort':'price_asc','limit':50},headers=headers,timeout=20)
    if not r.ok:st.error(f'{name}: acceso HTTP {r.status_code}. No se pudo consultar.');continue
    rows=[x for x in r.json().get('results',[]) if x.get('condition')=='used' and x.get('currency_id')=='COP' and match(x.get('title',''),name) and x.get('price',0)>0 and x.get('id')]
    for x in rows:
     p=int(x['price']);old=db.execute('SELECT price FROM offers WHERE id=?',(x['id'],)).fetchone();url=x.get('permalink','');title=x['title']
     low=db.execute('SELECT MIN(price) FROM offers WHERE model=?',(name,)).fetchone()[0]
     alert=('Nuevo mínimo' if low is None or p<low else 'Nueva publicación') if not old else ('Rebaja' if p<old[0] else '')
     db.execute('INSERT OR REPLACE INTO offers VALUES(?,?,?,?,?)',(x['id'],name,title,p,url));db.commit()
     if alert and p<=cap and st.session_state.get('bot') and st.session_state.get('chat'):
      try:
       rr=requests.post('https://api.telegram.org/bot'+st.session_state.bot+'/sendMessage',json={'chat_id':st.session_state.chat,'text':f'{alert}: {title}\n{money(p)}\n{url}'},timeout=10)
       if not rr.ok:st.warning('Una alerta no pudo enviarse.')
      except requests.RequestException:st.warning('Error enviando alerta.')
    st.write(f'{name}: {len(rows)} coincidencias consultadas.')
   except (requests.RequestException,ValueError):st.error(f'{name}: error de conexión o respuesta.')
 for name,cap,active in models:
  if not active:continue
  st.subheader(name+' · '+money(cap)); rows=db.execute('SELECT title,price,url FROM offers WHERE model=? ORDER BY price LIMIT 5',(name,)).fetchall()
  if not rows:st.caption('Sin resultados guardados.')
  for title,p,url in rows:
   st.write(f'{money(p)} — {title}'+(' · Dentro del presupuesto' if p<=cap else ' · Fuera del presupuesto'))
   if url.startswith('https://'):st.link_button('Ver publicación',url)
 st.caption('Resultados históricos observados: pueden haber vencido o cambiado. No equivalen a los cinco más baratos de todo el mercado.')
