"""Prove that a record edit changes the text, client-side narration and synthesized WAV."""
import datetime as dt
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.update(FLOW_DATA=tempfile.mkdtemp(dir=ROOT/'tmp'),FLOW_TEST_MEMORY='1',FLOW_MODE='demo',
                  PYTHON_DOTENV_DISABLED='1',OPENAI_API_KEY='',FLOW_CLOUD_DAILY_CALLS='0')
import server
import speech
import app_clock

assert server.database==':memory:'
rng=random.Random(21904)
app_clock.override.set(dt.datetime(2032,1,1,8,tzinfo=app_clock.IST))
words=lambda:''.join(rng.choices('abcdeghijklmnopqrstuv',k=8)).title()
answers=[]
for i in range(50):
    person=words()+' '+words()
    client=uuid.uuid4().hex
    site='AB-'+str(rng.randrange(2000,9900))
    when=dt.datetime(2032,rng.randint(2,10),rng.randint(1,26),rng.randint(10,15),rng.randrange(0,60,5))
    event=dict(id=uuid.uuid4().hex,client=client,site=site,title='Visit',time=when.isoformat(timespec='minutes'))
    rows=dict(crmVersion=1,calendarChanges=[],clients=[dict(name=person,id=client,email='',phone='',notes='')],
              sites=[dict(id=site,number=site[3:],name=words(),client=client,status='Reserved',record=132,
                          interests={client:'Continue meeting'})],meetings=[event])
    thread=uuid.uuid4().hex
    def ask(text):
        return server.ask(dict(q=text,context=dict(voice=True,thread=thread)))
    q=rng.choice(['When is my next meeting with ','Umm next visit with ','Next appointment with '])+person
    for value in [when,when+dt.timedelta(days=2,hours=2)]:
        event['time']=value.isoformat(timespec='minutes')
        server.save(rows)
        before=server.db.total_changes
        a=ask(q)
        display=f"{value.day} {value:%B %Y} at {value.hour%12 or 12}:{value:%M %p}"
        assert person in a['text'] and (event['time'] in a['text'] or display in a['text']), (i,a['kind'])
        assert server.db.total_changes==before
        answers.append(a)
    assert ask('Client named '+words()+' '+words()).get('missingClient')
js="""import {narration} from './voiceText.ts';
import fs from 'node:fs';
console.log(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(a=>narration(a,true).text)))"""
scripts=json.loads(subprocess.run(['node','--input-type=module','-e',js],cwd=ROOT,
                   input=json.dumps(answers),stdout=subprocess.PIPE,text=True,check=True).stdout)
assert len(scripts)==100
def digest(text):
    wav=speech.speak(dict(text=text)).body
    assert wav.startswith(b'RIFF') and len(wav)>10000
    return hashlib.sha256(wav).digest()


for i in range(0,len(scripts),2):
    assert scripts[i]!=scripts[i+1]
    assert answers[i]['text']!=answers[i+1]['text']
    if i<6:
        assert digest(scripts[i])!=digest(scripts[i+1])
print('PASS 50 randomized record pairs, 50 unknowns, 100 formatted narrations, 3 WAV pairs')
