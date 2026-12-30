"""Durable request limits. Counts attempts conservatively, including failures."""
import os,sqlite3,datetime as dt,threading
from contextlib import closing
from pathlib import Path
gate=threading.BoundedSemaphore(2)

def configured():
    try:return bool(os.getenv('OPENAI_API_KEY','').strip()) and int(os.getenv('FLOW_CLOUD_DAILY_CALLS','0'))>0
    except ValueError:return False

def reserve():
    maximum=int(os.getenv('FLOW_CLOUD_DAILY_CALLS','0'))
    if maximum<=0:raise RuntimeError('Set an explicit cloud request budget first')
    path=Path(os.getenv('FLOW_DATA','storage'));path.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(path/'cloud-usage.db',timeout=5)) as db,db:
        db.execute('CREATE TABLE IF NOT EXISTS usage(day TEXT PRIMARY KEY, attempts INTEGER NOT NULL)')
        db.execute('BEGIN IMMEDIATE')
        today=dt.datetime.now(dt.timezone.utc).date().isoformat()
        row=db.execute('SELECT attempts FROM usage WHERE day=?',(today,)).fetchone()
        count=row[0] if row else 0
        if count>=maximum:raise RuntimeError('Daily cloud request budget reached')
        db.execute('INSERT OR REPLACE INTO usage VALUES(?,?)',(today,count+1))
