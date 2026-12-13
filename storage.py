import sqlite3, os
from functools import lru_cache

@lru_cache(maxsize=4)
def _pool(url):
    from psycopg_pool import ConnectionPool
    return ConnectionPool(conninfo=url, min_size=0, max_size=4, timeout=10, max_idle=120, kwargs={"connect_timeout":10,"prepare_threshold":None}, open=True)
CONVERSATION_DDL="CREATE TABLE IF NOT EXISTS conversation_events(id TEXT PRIMARY KEY, negotiation_id TEXT NOT NULL REFERENCES negotiations(id) ON DELETE CASCADE, stage TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL DEFAULT '', outcome TEXT NOT NULL DEFAULT '', created TEXT NOT NULL)"
from contextlib import contextmanager
COMMERCIAL=[('iPhone XR', 500000, 200000, 330000, 450000, 450000), ('iPhone 11', 600000, 250000, 380000, 450000, 450000), ('iPhone 12', 700000, 400000, 500000, 650000, 650000), ('iPhone 13', 1000000, 600000, 700000, 800000, 900000), ('iPhone 14', 1200000, 650000, 780000, 840000, 840000), ('iPhone 15', 1700000, 1000000, 1200000, 1400000, 1400000), ('iPhone 15 Pro', 2000000, 1450000, 1600000, 1800000, 1800000), ('iPhone 16', 2000000, 1450000, 1600000, 1800000, 1800000)]
DEFAULTS=[(r[0],r[1]) for r in COMMERCIAL]
@contextmanager
def connect(url=''):
    if url:
        with _pool(url).connection() as db: yield db
    else:
        db=sqlite3.connect(os.getenv('TIAGO_DB','tiagolibre.db'),timeout=15)
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db: yield db
        finally: db.close()
def run(db,sql,args=(),cloud=False):
    if cloud:
        sql=sql.replace('?', '%s')
        if sql.startswith('INSERT OR IGNORE INTO '): sql=sql.replace('INSERT OR IGNORE','INSERT',1)+' ON CONFLICT DO NOTHING'
        if sql.startswith('INSERT OR REPLACE INTO settings'):
            sql=sql.replace('INSERT OR REPLACE','INSERT',1)+' ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value'
    cur=db.execute(sql,args)
    return cur.fetchall() if cur.description else []
NEG_DDL=['CREATE TABLE IF NOT EXISTS negotiations(id TEXT PRIMARY KEY,model TEXT NOT NULL,link TEXT NOT NULL,seller TEXT NOT NULL,capacity TEXT NOT NULL,battery TEXT NOT NULL,notes TEXT NOT NULL,published INTEGER NOT NULL,resale INTEGER NOT NULL,costs INTEGER NOT NULL,agreed INTEGER,status TEXT NOT NULL,created TEXT NOT NULL,updated TEXT NOT NULL)', 'CREATE TABLE IF NOT EXISTS negotiation_events(id TEXT PRIMARY KEY,negotiation_id TEXT NOT NULL,kind TEXT NOT NULL,amount INTEGER,notes TEXT NOT NULL,created TEXT NOT NULL)']
INV_DDL="CREATE TABLE IF NOT EXISTS inventory(id TEXT PRIMARY KEY, negotiation_id TEXT UNIQUE REFERENCES negotiations(id) ON DELETE SET NULL, model TEXT NOT NULL, capacity TEXT NOT NULL DEFAULT '', color TEXT NOT NULL DEFAULT '', battery TEXT NOT NULL DEFAULT '', seller TEXT NOT NULL DEFAULT '', link TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT 'Mercado Libre Colombia', purchase_date DATE NOT NULL DEFAULT CURRENT_DATE, purchase_price INTEGER NOT NULL CHECK(purchase_price>0), shipping_cost INTEGER NOT NULL DEFAULT 0 CHECK(shipping_cost>=0), repair_cost INTEGER NOT NULL DEFAULT 0 CHECK(repair_cost>=0), other_cost INTEGER NOT NULL DEFAULT 0 CHECK(other_cost>=0), resale_price INTEGER NOT NULL DEFAULT 0 CHECK(resale_price>=0), status TEXT NOT NULL DEFAULT 'Comprado', notes TEXT NOT NULL DEFAULT '', created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP)"
def init(url=''):
    with connect(url) as db:
        for sql in ['CREATE TABLE IF NOT EXISTS models(name TEXT PRIMARY KEY, price INTEGER, active INTEGER)','CREATE TABLE IF NOT EXISTS offers(id TEXT PRIMARY KEY, model TEXT, price INTEGER, date TEXT)','CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT)','CREATE TABLE IF NOT EXISTS alerts(id TEXT PRIMARY KEY, model TEXT, price INTEGER, date TEXT, kind TEXT)']:
            run(db,sql,cloud=bool(url))
        if not url and 'date' not in {r[1] for r in db.execute('PRAGMA table_info(offers)')}:
            db.execute('ALTER TABLE offers ADD COLUMN date TEXT')
        if not url:
            for sql in NEG_DDL: run(db,sql)
            run(db,CONVERSATION_DDL)
            run(db,INV_DDL)
            run(db,"CREATE TABLE IF NOT EXISTS inspections (\n id TEXT PRIMARY KEY, inventory_id TEXT NOT NULL REFERENCES inventory(id),\n created TEXT NOT NULL, payload TEXT NOT NULL, evidence_name TEXT NOT NULL DEFAULT '', evidence_data TEXT NOT NULL DEFAULT ''\n)")
            run(db,'CREATE TABLE IF NOT EXISTS sales (\n id TEXT PRIMARY KEY, inventory_id TEXT NOT NULL UNIQUE REFERENCES inventory(id),\n sold_date DATE NOT NULL, channel TEXT NOT NULL, payment TEXT NOT NULL,\n price INTEGER NOT NULL CHECK(price>0), fees INTEGER NOT NULL CHECK(fees>=0),\n cost INTEGER NOT NULL CHECK(cost>0), notes TEXT NOT NULL\n)')
            run(db,"CREATE TABLE IF NOT EXISTS finance_movements (\n id TEXT PRIMARY KEY, day DATE NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('Aporte','Retiro','Gasto general','Reembolso compra')),\n amount INTEGER NOT NULL CHECK(amount>0), notes TEXT NOT NULL\n)")

        if not url:
            run(db,'CREATE TABLE IF NOT EXISTS protection (inventory_id TEXT PRIMARY KEY REFERENCES inventory(id), received DATE NOT NULL, deadline DATE NOT NULL, state TEXT NOT NULL, requested DATE, claim TEXT NOT NULL, tracking TEXT NOT NULL, notes TEXT NOT NULL, alert_day DATE NOT NULL)')
            run(db,'CREATE TABLE IF NOT EXISTS protection_refunds (id TEXT PRIMARY KEY REFERENCES finance_movements(id), inventory_id TEXT NOT NULL REFERENCES protection(inventory_id), day DATE NOT NULL, amount INTEGER NOT NULL CHECK(amount>0))')
            run(db,'CREATE TABLE IF NOT EXISTS protection_alerts (id TEXT PRIMARY KEY, created TEXT NOT NULL)')
        if not url: run(db,'CREATE TABLE IF NOT EXISTS publications (\n inventory_id TEXT NOT NULL REFERENCES inventory(id), channel TEXT NOT NULL,\n asking INTEGER NOT NULL, target INTEGER NOT NULL, minimum INTEGER NOT NULL,\n fees INTEGER NOT NULL, state TEXT NOT NULL, link TEXT NOT NULL,\n details TEXT NOT NULL, updated TEXT NOT NULL, PRIMARY KEY(inventory_id,channel))')
        if not url: run(db,'CREATE TABLE IF NOT EXISTS imei_checks(id TEXT PRIMARY KEY, inventory_id TEXT NOT NULL REFERENCES inventory(id), imei TEXT NOT NULL, source TEXT NOT NULL, result TEXT NOT NULL, checked TEXT NOT NULL, notes TEXT NOT NULL, evidence_name TEXT NOT NULL, evidence_data TEXT NOT NULL)')
        if not url:
            for sql in ['CREATE TABLE IF NOT EXISTS shipments (id TEXT PRIMARY KEY, inventory_id TEXT NOT NULL REFERENCES inventory(id), carrier TEXT NOT NULL, guide TEXT NOT NULL, state TEXT NOT NULL, location TEXT NOT NULL, updated TEXT NOT NULL, received DATE, UNIQUE(carrier,guide))', 'CREATE TABLE IF NOT EXISTS shipment_events (id TEXT PRIMARY KEY, shipment_id TEXT NOT NULL REFERENCES shipments(id), state TEXT NOT NULL, location TEXT NOT NULL, event_time TEXT NOT NULL, recorded TEXT NOT NULL, notes TEXT NOT NULL)']: run(db,sql)
        if not url:
            from seller_schema import DDL
            for table, definition in DDL.items(): run(db,"CREATE TABLE IF NOT EXISTS "+table+" ("+definition+")")
        columns=('buy_ideal','buy_max','resale_min','resale_max')
        existing={r[1] for r in db.execute('PRAGMA table_info(models)')} if not url else set()
        for col in columns:
            if url or col not in existing: run(db,'ALTER TABLE models ADD COLUMN '+('IF NOT EXISTS ' if url else '')+col+' INTEGER',cloud=bool(url))
        if not run(db,"SELECT 1 FROM settings WHERE key='initialized'",cloud=bool(url)):
            for n,p in DEFAULTS: run(db,'INSERT OR IGNORE INTO models(name,price,active) VALUES(?,?,1)',(n,p),bool(url))
            run(db,"INSERT OR IGNORE INTO settings VALUES('initialized','1')",cloud=bool(url))
        if not run(db,"SELECT 1 FROM settings WHERE key='commercial_v17'",cloud=bool(url)):
            for n,limit,lo,hi,sl,sh in COMMERCIAL:
                run(db,'UPDATE models SET buy_ideal=?,buy_max=?,resale_min=?,resale_max=? WHERE LOWER(name)=LOWER(?) AND buy_ideal IS NULL AND buy_max IS NULL AND resale_min IS NULL AND resale_max IS NULL',(lo,hi,sl,sh,n),bool(url))
            run(db,"INSERT OR IGNORE INTO settings VALUES('commercial_v17','1')",cloud=bool(url))
def query(sql,args=(),url=''):
    with connect(url) as db: return run(db,sql,args,bool(url))
TABLES={'models':('name','price','active','buy_ideal','buy_max','resale_min','resale_max'),'offers':('id','model','price','date'),'settings':('key','value'),'alerts':('id','model','price','date','kind')}
TABLES.update({'negotiations':('id','model','link','seller','capacity','battery','notes','published','resale','costs','agreed','status','created','updated'),'negotiation_events':('id','negotiation_id','kind','amount','notes','created')})
TABLES['inventory']=tuple('id,negotiation_id,model,capacity,color,battery,seller,link,source,purchase_date,purchase_price,shipping_cost,repair_cost,other_cost,resale_price,status,notes,created_at,updated_at'.split(','))
TABLES['sales']=tuple('id,inventory_id,sold_date,channel,payment,price,fees,cost,notes'.split(','))
TABLES['finance_movements']=tuple('id,day,kind,amount,notes'.split(','))
TABLES['conversation_events']=tuple('id,negotiation_id,stage,question,answer,outcome,created'.split(','))
TABLES['inspections']=tuple('id,inventory_id,created,payload,evidence_name,evidence_data'.split(','))
TABLES['protection']=tuple('inventory_id,received,deadline,state,requested,claim,tracking,notes,alert_day'.split(','))
TABLES['protection_refunds']=tuple('id,inventory_id,day,amount'.split(','))
TABLES['protection_alerts']=('id','created')
TABLES['imei_checks']=tuple('id,inventory_id,imei,source,result,checked,notes,evidence_name,evidence_data'.split(','))
TABLES['publications']=tuple('inventory_id,channel,asking,target,minimum,fees,state,link,details,updated'.split(','))
TABLES['shipments']=tuple('id,inventory_id,carrier,guide,state,location,updated,received'.split(','))
TABLES['shipment_events']=tuple('id,shipment_id,state,location,event_time,recorded,notes'.split(','))
TABLES.update({'buyer_threads':tuple('id,inventory_id,buyer,channel,first_price,floor,state,created'.split(',')), 'buyer_events':tuple('id,thread_id,message,reply,offer,kind,created'.split(',')), 'buyer_meetings':tuple('id,thread_id,place,scheduled,state,created'.split(',')), 'commercial_media':tuple('id,inventory_id,path,mime,bytes,label,keep,created'.split(',')), 'seller_alerts':tuple('id,message,sent,created'.split(','))})
def snapshot(url=''):
    with connect(url) as db:
        return {t:run(db,'SELECT '+','.join(cols)+' FROM '+t,cloud=bool(url)) for t,cols in TABLES.items()}
def restore(data,url=''):
    v43=set(TABLES)-{'buyer_threads','buyer_events','buyer_meetings','commercial_media','seller_alerts'}
    v36=v43-{'shipments','shipment_events'}
    v33=v36-{'publications'}
    v32=v33-{'imei_checks'}
    base=v32-{'protection','protection_refunds','protection_alerts'}
    current_previous=base-{'conversation_events','inspections'}
    previous=current_previous-{'sales','finance_movements'}
    legacy=previous-{'negotiations','negotiation_events','inventory'}
    if set(data) not in (set(TABLES),v43,v36,v33,v32,base,base-{'inspections'},current_previous,previous,previous-{'inventory'},legacy): raise ValueError('Copia incompatible')
    data=dict(data)
    tables={t:c for t,c in TABLES.items() if t in data}
    if isinstance(data.get('models'),list):
        defaults={r[0].lower():r[2:] for r in COMMERCIAL}
        data['models']=[list(r)+list(defaults.get(str(r[0]).lower(),(None,)*4)) if isinstance(r,(list,tuple)) and len(r)==3 else r for r in data['models']]
    for t,cols in tables.items():
        if not isinstance(data[t],list) or any(not isinstance(r,(list,tuple)) or len(r)!=len(cols) for r in data[t]): raise ValueError('Copia incompatible')
    with connect(url) as db:
        for t in ('buyer_events','buyer_meetings','buyer_threads','commercial_media','seller_alerts','shipment_events','shipments','publications','imei_checks','protection_alerts','protection_refunds','protection','inspections','conversation_events','sales','finance_movements'):
            if t not in tables and run(db,'SELECT 1 FROM '+t+' LIMIT 1',cloud=bool(url)):
                raise ValueError('Copia antigua con datos financieros existentes')
        if 'inventory' not in tables and run(db,'SELECT 1 FROM inventory LIMIT 1',cloud=bool(url)):
            raise ValueError('No se puede restaurar una copia antigua con inventario existente')
        for t in reversed(tables):
            run(db,'DELETE FROM '+t,cloud=bool(url))
        for t,cols in tables.items():
            for row in data[t]: run(db,'INSERT INTO '+t+'('+','.join(cols)+') VALUES('+','.join('?' for _ in cols)+')',tuple(row),bool(url))
