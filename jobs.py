"""Bounded durable upload queue. Staged originals survive browser/server restarts."""
import concurrent.futures,json,uuid,time,threading,os
import store
from fastapi import HTTPException
pool=concurrent.futures.ThreadPoolExecutor(1)
tasks={}
steps={}
guard=threading.RLock()
staging=store.root/'staging'
staging.mkdir(exist_ok=True)
with store.lock,store.db:
    store.db.execute('CREATE TABLE IF NOT EXISTS upload_jobs(id TEXT PRIMARY KEY,photo TEXT,metadata TEXT,status TEXT,error TEXT,updated REAL)')

def run(key):
    with store.lock,store.db:
        row=store.db.execute('SELECT photo,metadata,status FROM upload_jobs WHERE id=?',(key,)).fetchone()
        if not row or row[2] not in ('pending','interrupted'):return False
        store.db.execute("UPDATE upload_jobs SET status='running',updated=? WHERE id=?",(time.time(),key))
    path=staging/(key+'.upload')
    token=store.report_step.set(lambda text:steps.update({key:text}))
    try:
        result=store.process(path.read_bytes(),json.loads(row[1]))
        status='indexed' if result else 'duplicate'
        error=''
    except Exception:
        result=False;status='failed';error='Indexing failed. Original retained; inspect model and image availability.'
    finally:
        store.report_step.reset(token)
        steps.pop(key,None)
    with store.lock,store.db:
        store.db.execute('UPDATE upload_jobs SET status=?,error=?,updated=? WHERE id=?',(status,error,time.time(),key))
    if status in ('indexed','duplicate'):path.unlink(missing_ok=True)
    return result

def submit(raw,metadata):
    with guard,store.lock,store.db:
        active=store.db.execute("SELECT count(*) FROM upload_jobs WHERE status in ('pending','running','interrupted')").fetchone()[0]
        if active>=32:raise HTTPException(429,'Upload queue is full. Wait for current images to finish.')
        existing=store.db.execute("SELECT id FROM upload_jobs WHERE photo=? AND status in ('pending','running','interrupted')",(metadata['id'],)).fetchone()
        if existing:return existing[0]
        key=uuid.uuid4().hex
        path=staging/(key+'.upload')
        path.write_bytes(raw)
        store.db.execute('INSERT INTO upload_jobs VALUES(?,?,?,?,?,?)',(key,metadata['id'],json.dumps(metadata),'pending','',time.time()))
    with guard:
        for old in list(tasks):
            if len(tasks)<128:break
            if tasks[old].done():tasks.pop(old)
        tasks[key]=pool.submit(run,key)
    return key

def status(key):
    with store.lock:
        row=store.db.execute('SELECT status,error FROM upload_jobs WHERE id=?',(key,)).fetchone()
    if not row:raise HTTPException(404,'Job not found')
    return 'pending' if row[0] in ('pending','running','interrupted') else row[0]

def retry(key):
    with guard,store.lock,store.db:
        row=store.db.execute('SELECT status FROM upload_jobs WHERE id=?',(key,)).fetchone()
        if not row:raise HTTPException(404,'Job not found')
        if row[0]!='failed':raise HTTPException(409,'Only failed jobs can be retried')
        if not (staging/(key+'.upload')).exists():raise HTTPException(409,'Original staging file is unavailable')
        active=store.db.execute("SELECT count(*) FROM upload_jobs WHERE status in ('pending','running','interrupted')").fetchone()[0]
        if active>=32:raise HTTPException(429,'Upload queue is full')
        store.db.execute("UPDATE upload_jobs SET status='pending',error='' WHERE id=?",(key,))
    tasks[key]=pool.submit(run,key)
    return key

def recover():
    # Run once per single-worker server startup. Multiple workers are not supported.
    with store.lock,store.db:
        store.db.execute("UPDATE upload_jobs SET status='interrupted' WHERE status='running'")
        keys=[r[0] for r in store.db.execute("SELECT id FROM upload_jobs WHERE status in ('pending','interrupted')")]
    for key in keys:tasks[key]=pool.submit(run,key)
