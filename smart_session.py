"""Single-account encrypted OAuth store; PostgreSQL transaction serializes rotation."""
import json,time,requests
from cryptography.fernet import Fernet

class SessionError(Exception): pass
class Session:
    def __init__(self,url,key,client_id,secret):
        if not url or not key: raise SessionError('Configura DATABASE_URL y ML_TOKEN_KEY.')
        self.url=url; self.cipher=Fernet(key.encode()); self.client_id=client_id; self.secret=secret
    def transaction(self,action,payload=None,force=False):
        import psycopg
        with psycopg.connect(self.url,connect_timeout=10) as db:
            db.execute('SET LOCAL lock_timeout = \'30s\'')
            db.execute('SELECT pg_advisory_xact_lock(4872001)')
            row=db.execute('SELECT encrypted FROM public.th_ml_session WHERE client_id=%s',(self.client_id,)).fetchone()
            if action=='delete':
                db.execute('DELETE FROM public.th_ml_session WHERE client_id=%s',(self.client_id,)); return None
            if action=='authorize':
                data=self.exchange(payload)
            elif row:
                data=json.loads(self.cipher.decrypt(row[0].encode()))
                if not force and data['expiry']>time.time()+300: return data
                data=self.exchange({'grant_type':'refresh_token','client_id':self.client_id,'client_secret':self.secret,'refresh_token':data['tokens']['refresh_token']})
            else: return None
            encrypted=self.cipher.encrypt(json.dumps(data).encode()).decode()
            db.execute('INSERT INTO public.th_ml_session(client_id,encrypted) VALUES(%s,%s) ON CONFLICT(client_id) DO UPDATE SET encrypted=excluded.encrypted',(self.client_id,encrypted))
            return data
    def exchange(self,payload):
        r=requests.post('https://api.mercadolibre.com/oauth/token',data=payload,timeout=(5,20),allow_redirects=False)
        if not r.ok: raise SessionError(f'Mercado Libre rechazó la solicitud (HTTP {r.status_code}). Si persiste, autoriza nuevamente.')
        d=r.json()
        if not isinstance(d,dict) or not d.get('access_token') or not d.get('refresh_token') or int(d.get('expires_in',0))<=0: raise SessionError('Respuesta de autorización incompleta.')
        return {'tokens':d,'expiry':time.time()+int(d['expires_in'])}
