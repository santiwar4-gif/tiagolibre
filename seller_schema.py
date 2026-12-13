DDL={
'buyer_threads': 'id TEXT PRIMARY KEY, inventory_id TEXT NOT NULL REFERENCES inventory(id), buyer TEXT NOT NULL, channel TEXT NOT NULL, first_price INTEGER NOT NULL, floor INTEGER, state TEXT NOT NULL, created TEXT NOT NULL',
'buyer_events': 'id TEXT PRIMARY KEY, thread_id TEXT NOT NULL REFERENCES buyer_threads(id), message TEXT NOT NULL, reply TEXT NOT NULL, offer INTEGER, kind TEXT NOT NULL, created TEXT NOT NULL',
'buyer_meetings': 'id TEXT PRIMARY KEY, thread_id TEXT NOT NULL REFERENCES buyer_threads(id), place TEXT NOT NULL, scheduled TEXT NOT NULL, state TEXT NOT NULL, created TEXT NOT NULL',
'commercial_media': 'id TEXT PRIMARY KEY, inventory_id TEXT NOT NULL REFERENCES inventory(id), path TEXT NOT NULL UNIQUE, mime TEXT NOT NULL, bytes INTEGER NOT NULL, label TEXT NOT NULL, keep INTEGER NOT NULL, created TEXT NOT NULL',
'seller_alerts': 'id TEXT PRIMARY KEY, message TEXT NOT NULL, sent INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL'}
