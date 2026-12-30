"""UTC attempt reservations and provider-reported usage. No prompts or credentials retained."""
import datetime as dt
import os
import sqlite3
import threading
from contextlib import closing
from pathlib import Path

gate=threading.BoundedSemaphore(2)
failed=False

def limit(key,default=0):
    try:return max(0,int(os.getenv(key,str(default))))
    except ValueError:return 0

def configured():
    return bool(os.getenv('OPENAI_API_KEY','').strip()) and limit('FLOW_CLOUD_DAILY_CALLS')>0

def day():
    return dt.datetime.now(dt.timezone.utc).date().isoformat()

def path():
    return Path(os.getenv('FLOW_DATA','storage'))/'cloud-usage.db'

def initialise(db):
    db.execute('BEGIN IMMEDIATE')
    db.execute('CREATE TABLE IF NOT EXISTS usage(day TEXT PRIMARY KEY, attempts INTEGER NOT NULL)')
    if 'tokens' not in [c[1] for c in db.execute('PRAGMA table_info(usage)')]:
        db.execute('ALTER TABLE usage ADD COLUMN tokens INTEGER NOT NULL DEFAULT 0')

def exhausted(count,tokens):
    threshold=limit('FLOW_CLOUD_DAILY_TOKENS')
    return count>=limit('FLOW_CLOUD_DAILY_CALLS') or bool(threshold and tokens>=threshold)

def status():
    if not configured():return 'Cloud disabled'
    count=tokens=0
    try:
        if path().exists():
            with closing(sqlite3.connect(path().resolve().as_uri()+'?mode=ro',uri=True)) as db:
                row=db.execute('SELECT * FROM usage WHERE day=?',(day(),)).fetchone()
                if row:count,tokens=(row+(0,))[1:3]
    except sqlite3.Error:return 'Service unavailable'
    state='Budget exhausted' if exhausted(count,tokens) else 'Service unavailable' if failed else 'Configured'
    return f'{state} · {count} attempts · {tokens} reported tokens today (UTC)'

def reserve():
    if not configured():raise RuntimeError('Set an explicit cloud request budget first')
    path().parent.mkdir(parents=True,exist_ok=True)
    today=day()
    with closing(sqlite3.connect(path(),timeout=5)) as db,db:
        initialise(db)
        db.execute('INSERT OR IGNORE INTO usage(day,attempts) VALUES(?,0)',(today,))
        count,tokens=db.execute('SELECT attempts,tokens FROM usage WHERE day=?',(today,)).fetchone()
        if exhausted(count,tokens):raise RuntimeError('Daily cloud budget reached')
        db.execute('UPDATE usage SET attempts=attempts+1 WHERE day=?',(today,))
    return today

def record(today,tokens):
    if type(tokens) is int and tokens>0:
        with closing(sqlite3.connect(path(),timeout=5)) as db,db:
            db.execute('UPDATE usage SET tokens=tokens+? WHERE day=?',(tokens,today))
