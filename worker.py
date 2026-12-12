"""Independent demo worker. No Mercado Libre access yet."""
import os, time, random, uuid, datetime, requests
import storage

def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def tick(url, token, chat, send=None):
    if not url: raise ValueError('DATABASE_URL required')
    with storage.connect(url) as db:
        q=lambda sql,args=(): storage.run(db,sql,args,True)
        if not q('SELECT pg_try_advisory_xact_lock(14001)')[0][0]: return 60
        settings=dict(q('SELECT key,value FROM settings'))
        def put(k,v): q('INSERT OR REPLACE INTO settings VALUES(?,?)',(k,str(v)))
        try: interval=max(60,min(3600,int(settings.get('interval','60'))))
        except ValueError: interval=60
        put('worker_heartbeat',now())
        if settings.get('worker_demo')!='1':
            put('worker_status','Pausado'); return interval
        for name,limit in q('SELECT name,price FROM models WHERE active=1'):
            if 'mini' in name.lower(): continue
            price=max(1000,round(limit*random.uniform(.55,1.15)/1000)*1000)
            q('INSERT INTO offers(id,model,price,date) VALUES(?,?,?,?)',('auto-demo-'+uuid.uuid4().hex,name,price,now()))
        put('worker_status','Simulación ejecutada')
    # Separate transactions: reserve alert before network call to avoid repeated sends.
    if not token or not chat: return interval
    with storage.connect(url) as db:
        q=lambda sql,args=(): storage.run(db,sql,args,True)
        if not q('SELECT pg_try_advisory_xact_lock(14002)')[0][0]: return interval
        if not q("SELECT 1 FROM settings WHERE key='worker_demo' AND value='1'"): return interval
        rows=q("SELECT o.id,o.model,o.price,m.price FROM offers o JOIN models m ON m.name=o.model WHERE substr(o.id,1,10)='auto-demo-' AND m.active=1 AND o.price<=m.price AND NOT EXISTS (SELECT 1 FROM alerts a WHERE a.id=o.id) ORDER BY o.date DESC LIMIT 1")
        if not rows: return interval
        oid,name,price,limit=rows[0]
        prev=q("SELECT MIN(price) FROM alerts WHERE model=? AND substr(kind,1,17)='AUTO DEMO enviado'",(name,))[0][0]
        kind='Nuevo mínimo' if prev is None or price<prev else 'Oportunidad'
        q('INSERT INTO alerts VALUES(?,?,?,?,?)',(oid,name,price,now(),'AUTO DEMO reservado'))
    msg=f'TIAGOLIBRE · SIMULACIÓN AUTOMÁTICA\n{kind}\n{name}: ${price:,} COP\nNo es una publicación real.'
    try:
        if send: ok=send(msg)
        else:
            r=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':msg},timeout=15)
            ok=r.ok and r.json().get('ok') is True
    except (requests.RequestException,ValueError): ok=False
    storage.query('UPDATE alerts SET kind=? WHERE id=?',('AUTO DEMO enviado: '+kind if ok else 'AUTO DEMO fallo o incierto (sin reintento)',oid),url)
    return interval

def main():
    url=os.environ.get('DATABASE_URL',''); token=os.environ.get('TELEGRAM_TOKEN',''); chat=os.environ.get('TELEGRAM_CHAT_ID','')
    if not all((url,token,chat)): raise SystemExit('Faltan variables de entorno privadas.')
    while True:
        start=time.monotonic()
        try: interval=tick(url,token,chat); print('Ciclo completado',flush=True)
        except Exception as exc: interval=60; print('Error de ciclo: '+type(exc).__name__,flush=True)
        time.sleep(max(1,interval-(time.monotonic()-start)))
if __name__=='__main__': main()
