import sqlite3, os
from contextlib import contextmanager
DEFAULTS=[('iPhone 11',600000),('iPhone 12',700000),('iPhone 13',1000000),('iPhone 14',1200000),('iPhone 15',1700000),('iPhone 15 Pro',2000000),('iPhone 16',2000000)]
@contextmanager
def connect(url=''):
    if url:
        import psycopg
        with psycopg.connect(url,connect_timeout=10) as db: yield db
    else:
        db=sqlite3.connect(os.getenv('TIAGO_DB','tiagolibre.db'),timeout=15)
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
def init(url=''):
    with connect(url) as db:
        for sql in ['CREATE TABLE IF NOT EXISTS models(name TEXT PRIMARY KEY, price INTEGER, active INTEGER)','CREATE TABLE IF NOT EXISTS offers(id TEXT PRIMARY KEY, model TEXT, price INTEGER, date TEXT)','CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT)','CREATE TABLE IF NOT EXISTS alerts(id TEXT PRIMARY KEY, model TEXT, price INTEGER, date TEXT, kind TEXT)']:
            run(db,sql,cloud=bool(url))
        if not url and 'date' not in {r[1] for r in db.execute('PRAGMA table_info(offers)')}:
            db.execute('ALTER TABLE offers ADD COLUMN date TEXT')
        if not run(db,"SELECT 1 FROM settings WHERE key='initialized'",cloud=bool(url)):
            for n,p in DEFAULTS: run(db,'INSERT OR IGNORE INTO models VALUES(?,?,1)',(n,p),bool(url))
            run(db,"INSERT OR IGNORE INTO settings VALUES('initialized','1')",cloud=bool(url))
def query(sql,args=(),url=''):
    with connect(url) as db: return run(db,sql,args,bool(url))
TABLES={'models':('name','price','active'),'offers':('id','model','price','date'),'settings':('key','value'),'alerts':('id','model','price','date','kind')}
def snapshot(url=''):
    with connect(url) as db:
        return {t:run(db,'SELECT '+','.join(cols)+' FROM '+t,cloud=bool(url)) for t,cols in TABLES.items()}
def restore(data,url=''):
    if set(data)!=set(TABLES): raise ValueError('Copia incompatible')
    for t,cols in TABLES.items():
        if not isinstance(data[t],list) or any(not isinstance(r,(list,tuple)) or len(r)!=len(cols) for r in data[t]): raise ValueError('Copia incompatible')
    with connect(url) as db:
        for t,cols in TABLES.items():
            run(db,'DELETE FROM '+t,cloud=bool(url))
            for row in data[t]: run(db,'INSERT INTO '+t+'('+','.join(cols)+') VALUES('+','.join('?' for _ in cols)+')',tuple(row),bool(url))
