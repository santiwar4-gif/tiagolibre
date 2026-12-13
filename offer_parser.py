import re

def parse_offer(text):
    t=text.lower().strip()
    if re.search(r'bater|gb|imei|hora|cuota|permuta|cambio|foto|video',t): return None
    if not re.search(r'\b(tengo|doy|ofrezco|dejas|dejar|aceptas|para ya|por|sirven|recibes)\b',t) and not re.fullmatch(r'\s*\d{3,7}\s*[kK]?\s*\??',t): return None
    matches=re.findall(r'(?<!\w)(\d{1,3}(?:[.,]\d{3}){1,2}|\d{3,7})\s*(k|mil)?\b',t)
    if len(matches)!=1:return None
    n=int(re.sub(r'[.,]','',matches[0][0])); suffix=matches[0][1]
    if suffix and n>=10000:return None
    if n<10000:n*=1000
    return n if 50000<=n<=20000000 else None
