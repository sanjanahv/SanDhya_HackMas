"""Append-only change history. SQLite triggers also cover edits by an older app process."""
import datetime as dt
import json
IST=dt.timezone(dt.timedelta(hours=5,minutes=30))
NOW="strftime('%Y-%m-%dT%H:%M:%f','now','+330 minutes')"
def install(db):
    with db:
        db.execute('''CREATE TABLE IF NOT EXISTS activity(
          seq INTEGER PRIMARY KEY, at TEXT NOT NULL, kind TEXT NOT NULL,
          record_id TEXT NOT NULL, before_json TEXT, after_json TEXT)''')
        db.execute("CREATE INDEX IF NOT EXISTS events_by_record ON activity(record_id,seq)")
        db.execute("CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, name TEXT NOT NULL, completed TEXT, created TEXT NOT NULL)")
        # Keep contact details, notes, image data and vectors out of the history.
        for group, fields in [('sites','id status client interests soldAt'),('meetings','id site client time completed outcome googleId')]:
            pairs=','.join("'"+k+"',json_extract(value,'$."+k+"')" for k in fields.split())
            def items(row):
                return f"(SELECT json_extract(value,'$.id') id,json_object({pairs}) data FROM json_each({row}.content,'$.{group}'))"
            old,new=items('OLD'),items('NEW')
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS track_{group} AFTER UPDATE OF content ON state
                WHEN json_extract(NEW.content,'$.{group}') IS NOT json_extract(OLD.content,'$.{group}')
                BEGIN
                INSERT INTO activity(at,kind,record_id,before_json,after_json)
                SELECT {NOW},'{group}',n.id,o.data,n.data FROM {new} n LEFT JOIN {old} o ON n.id=o.id WHERE n.data IS NOT o.data
                UNION ALL SELECT {NOW},'{group}',o.id,o.data,NULL FROM {old} o LEFT JOIN {new} n ON n.id=o.id WHERE n.id IS NULL;
                END""")
        for table in ('photos','projects'):
            def snap(row):
                if table=='projects':
                    return f"json_object('name',{row}.name,'completed',{row}.completed)"
                return f"json_object('site',json_extract({row}.meta,'$.site'),'client',json_extract({row}.meta,'$.client'))"
            for action in ('INSERT','UPDATE','DELETE'):
                old=snap('OLD') if action!='INSERT' else 'NULL'
                new=snap('NEW') if action!='DELETE' else 'NULL'
                row='OLD' if action=='DELETE' else 'NEW'
                db.execute(f"""CREATE TRIGGER IF NOT EXISTS track_{table}_{action} AFTER {action} ON {table}
                   WHEN {old} IS NOT {new} BEGIN
                   INSERT INTO activity(at,kind,record_id,before_json,after_json)
                   VALUES({NOW},'{table}',{row}.id,{old},{new});
                   END""")

def records(db):
    return [dict(id=i,name=n,completed=d) for i,n,d in db.execute("SELECT id,name,completed FROM projects ORDER BY created DESC")]

def history(db,record=None):
    sql="SELECT seq,at,kind,record_id,before_json,after_json FROM activity"
    rows=db.execute(sql+(" WHERE record_id=?" if record else "")+" ORDER BY seq DESC LIMIT 200",(record,) if record else ())
    out=[]
    for seq,at,kind,key,a,b in rows:
        prev=json.loads(a) if a else {}
        curr=json.loads(b) if b else {}
        event='Created' if not prev else 'Deleted' if not curr else 'Updated'
        if kind=='sites':
            if prev.get('client')!=curr.get('client'):event='Reassigned'
            if curr.get('status')=='Sold' and (prev.get('status')!='Sold' or prev.get('client')!=curr.get('client')):event='Sale confirmed'
            elif curr.get('status')!=prev.get('status'):event='Status changed'
            elif curr.get('interests')!=prev.get('interests') and event=='Updated':event='Interest updated'
        elif kind=='photos' and curr:event='Uploaded' if not prev else 'Assignment changed'
        elif curr.get('completed') and (prev.get('completed')!=curr.get('completed') or prev.get('outcome')!=curr.get('outcome')):event=curr.get('outcome') or 'Completed'
        elif kind=='meetings' and prev and curr and prev['time']!=curr['time']:event='Rescheduled'
        out.append(dict(seq=seq,at=at,kind=kind,record=key,event=event,before=prev,after=curr))
    return out
