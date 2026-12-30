"""Resolve natural language against the current CRM, not generated facts."""
import datetime as dt, re, difflib, calendar, unicodedata
from collections import Counter
from language import predict
from sales import history_answer
from app_clock import local_now

def clean(s):
 return ' '.join(re.findall(r'[^\W_]+',unicodedata.normalize('NFKC',str(s)).casefold().replace('’',"'").replace("'s"," ")))
def resolve(q,people):
 # Match the longest exact phrase first. Approximate matches must be distinctive.
 tokens=q.split(); scores={}
 for c in people:
  name=clean(c['name'])
  if not name:continue
  parts=name.split()
  if ' '+name+' ' in ' '+q+' ':scores[c['id']]=1.2+len(parts)*.05;continue
  best=max([difflib.SequenceMatcher(None,name,' '.join(tokens[i:i+len(parts)])).ratio() for i in range(len(tokens)-len(parts)+1)]+[0])
  if best>=.84:scores[c['id']]=best;continue
  for word in parts:
   if len(word)<3:continue
   if word in tokens:scores[c['id']]=.78
   elif len(word)>=5 and max([difflib.SequenceMatcher(None,word,x).ratio() for x in tokens if len(x)>3]+[0])>=.9:scores.setdefault(c['id'],.7)
 if not scores:return []
 if max(scores.values())>1:
  return [c for c in people if scores.get(c['id'])==max(scores.values())]
 # Reject surname-only fallbacks when an explicit full name was supplied.
 m=re.search(r'(?:^|\b(?:of|with|for|about|show|is|does|did|has|to)) ([a-z]+) ([a-z]+)(?= s |$| tomorrow| today| last| next| plot| on | at )',' '+q)
 if m and not set(m.groups()).intersection(set('my any all the client clients plots a this next photo site meeting me him her him tomorrow today last week appointment visits sold status contact that time calendar phone property free upcoming number in and on with notes current at to email for about available confirmed reserved schedule time'.split())):
  pair=m[1]+' '+m[2]
  if any(w in pair.split() for c in people for w in clean(c['name']).split()):
   scores={k:v for k,v in scores.items() if v>=.84 or pair in clean(next(c['name'] for c in people if c['id']==k))}
   if not scores:return []
 best=max(scores.values())
 return [c for c in people if scores.get(c['id'],0)>=best-.035]

def period(q,today):
 day=dt.timedelta(days=1)
 for tag,n in [('day after tomorrow',2),('tomorrow',1),('yesterday',-1),('today',0),('tonight',0),('this afternoon',0),('this morning',0)]:
  if tag in q:return today+n*day,today+(n+1)*day
 for i,name in enumerate(calendar.day_name):
  if re.search(r'\b'+name.lower()+r'\b',q):
   d=today+day*((i-today.weekday())%7)
   if re.search(r'\b(?:previous|last) '+name.lower()+r'\b',q):d-=day*7
   elif 'next ' in q and d==today:d+=day*7
   return d,d+day
 for m in range(1,13):
  name=calendar.month_name[m].lower()+'|'+calendar.month_abbr[m].lower()
  hit=re.search(r'\b(?:(\d{1,2})(?:st|nd|rd|th)? )?(?:'+name+r')(?: (\d{1,2})(?:st|nd|rd|th)?)?(?: (20\d\d))?\b',q)
  if hit:
   dom=hit[1] or hit[2];year=int(hit[3] or today.year+(m<today.month and 'last' not in q))
   d=dt.date(year,m,int(dom or 1))
   return d,d+(day if dom else day*calendar.monthrange(year,m)[1])
 iso=re.search(r'\b(20\d\d) (\d\d?) (\d\d?)\b',q)
 if iso:
  d=dt.date(*map(int,iso.groups()));return d,d+day
 if 'weekend' in q:
  d=today+day*(5-today.weekday()+(-7 if 'last' in q or 'previous' in q else 7 if 'next' in q else 0));return d,d+day*2
 if 'week' in q:
  d=today-day*today.weekday()+day*(7 if 'next' in q else -7 if 'last' in q or 'previous' in q else 0);return d,d+7*day
 if 'month' in q:
  d=today.replace(day=1)
  if 'next' in q:d=(d+32*day).replace(day=1)
  if 'last' in q or 'previous' in q:d=(d-day).replace(day=1)
  return d,(d+32*day).replace(day=1)
 return None
def fmt(e):
 d=dt.datetime.fromisoformat(e['time'])
 return d.strftime('%A, %d %B %Y')+(' • all day' if e.get('allDay') else ' at '+d.strftime('%I:%M %p').lstrip('0'))
def requested_client(q):
 # An explicit person lookup must not fall through to the directory or prior context.
 named=re.search(r'\b(?:clients?|buyers?|leads?) (?:named|called|by the name of|with the name|name is|name) (.+)$',q)
 status=re.search(r'\b(?:status (?:of|for)|details (?:of|for)) (?:(?:the|my|a) )?(?:client |buyer |lead )?(.+)$',q)
 direct=re.search(r'\b(?:client|buyer|lead) ([a-z]+(?: [a-z]+)?) (?:s )?status$',q)
 match=named or status or direct
 if not match:return ''
 name=re.split(r'\s+(?:s|today|tomorrow|yesterday|please|at|on|for|with|in|from|who|and|is|has|next|last|this|right now|currently|status|plot|site|meeting|appointment)\b',match[1],maxsplit=1)[0].strip()
 if not named and (not name or not all(t.isalpha() for t in name.split()) or set(name.split()).intersection(
  'a the my me this that his her their our client clients buyer buyers lead leads sites site plots plot parcel bda properties property meetings meeting appointments appointment all any every upcoming previous latest last next pending calendar today week month confirmed rejected reserved sold available enquiries closed ongoing active new'.split())):
  return ''
 return name

def spoken_ids(q):
 # Restrict spoken-number conversion to identifiers, leaving names and dates intact.
 digits={v:str(k) for k,v in enumerate('zero one two three four five six seven eight nine'.split())}
 digits['oh']='0'
 token='(?:'+'|'.join(digits)+r'|\d+)'
 pattern=r'\b(b ?d ?a|site|plot|parcel|photo|picture|image|photograph) (?:no |number )?('+token+'(?: '+token+r'){0,5})\b'
 return re.sub(pattern,lambda m:m[1]+' '+''.join(digits.get(t,t) for t in m[2].split()),q)

def answer(raw,s,rank,ctx):
 q=spoken_ids(clean(raw))
 from query_plan import constrained
 scoped=constrained(q,s,answer,rank,ctx)
 if scoped is not None:return scoped
 people=s['clients'];who={c['id']:c for c in people}
 sites=s['sites'];photos=s['photos']; now=local_now();today=now.date()
 def has(pattern):return bool(re.search(r'\b(?:'+pattern+r')\b',q))
 def reply(text,kind='records',**extra):
  return dict(text=text,kind=kind,**extra)
 label,score=predict(q)
 # Time phrases constrain a metric. They don't identify the metric.
 if (has('projects?') or (label=='projects' and score>.35 and has('developments?|construction|deliveries'))) and not has('meetings?|appointments?|calls?|visits?|events?|photos?|images?'):
  from assistant_engine import project_answer
  return project_answer(q,s)
 requested=requested_client(q)
 if requested:
  # Only match complete name tokens. A shared surname alone cannot identify a full name.
  ids=[c for c in people if ' '+requested+' ' in ' '+clean(c['name'])+' ']
  if not ids and ' ' in requested and not has('named|called|by the name of|with the name'):
   ids=[c for c in resolve(requested,people) if difflib.SequenceMatcher(None,requested,clean(c['name'])).ratio()>=.84]
  if not ids:return reply('No clients found for '+requested.title()+'.',clients=[],missingClient=True)
 else:
  ids=resolve(q,people)
 if not ids and ctx.get('id') in who and has('his|her|their|him|them|this client|that client|he|she'):ids=[who[ctx['id']]]
 if not requested and len(ids)==1:
  full=clean(ids[0]['name']).split()
  if len(full)>=2 and ' '+full[-1]+' ' in ' '+q+' ' and full[0] not in q.split():
   j=q.split().index(full[-1])
   if j and q.split()[j-1] not in ('for','of','with','is','from','to','about','contact','show','client','mr','ms','mrs','by','did','has','call') and difflib.SequenceMatcher(None,q.split()[j-1],full[0]).ratio()<.78:ids=[]
 if len(ids)>1:
  return reply("Which client do you mean? Choose a full name to continue.",'clarify',clients=[c['id'] for c in ids])
 person=ids[0] if ids else None
 cid=person['id'] if person else ''
 cn=person['name'] if person else ''
 focus=[cid] if cid else []
 byid=re.search(r'\bb ?d ?a ?0*(\d+)\b',q)
 number=re.search(r'\b(?:plot|site|parcel) (?:number |no )?(\d+)\b',q)
 if number and has('photos?|photographs?|images?|pictures?|signboard|visible text'):number=None
 # A number must not steer the semantic fallback to unrelated records.
 # Explicit words such as "photo", "sale" and "meeting" still route below.
 if byid or number:label,score='details',1.
 ts=[t for t in sites if not person or cid in t['interests']]
 if byid:ts=[t for t in ts if re.fullmatch(r'bda-\d+',t['id'],re.I) and int(t['id'][4:])==int(byid[1])]
 elif number:ts=[t for t in ts if t['number']==number[1]]
 if (byid or number) and not ts:return reply("I couldn't find that site"+(' for '+cn if cn else '')+'.',clients=focus)
 if number and len(ts)>1:return reply('That number appears in multiple layouts. Select a parcel to check.',sites=[t['id'] for t in ts])
 photo=re.search(r'\b(?:photo|picture|image|photograph) (?:number )?0*(\d+)\b',q)
 from visual_search import describes_scene,client_scene,scene_clients
 scene=describes_scene(q)
 client_query=client_scene(q) if scene else None
 visual=photo or scene or has('signboards?|opposite|scooters?|motorcycles?|construction materials|balloons?|plots? with|sites? with|properties with|(?:plot|site|land|lot|one|property) (?:with|beside|behind|next to|facing|has (?:a|an|the)|showing|containing|where|featuring|that had|that showed|near|which had)|painted numbers|flags?|photos?|photographs?|images?|pictures?|tree[s]?|palm[s]?|lamp ?post|balloons?|playgrounds?|billboards?|windmills?|rickshaws?|bicycles?|temples?|fountains?|electric pole|pole[s]?|compound wall|fence|gate|paved road|red soil|building[s]?|excavators?|jcb|digger|bulldozer|rickshaw|scooter|staircase|stairs|towers?|high rise|water tanks?|curb|kerb|balconies|rooftop|power lines|marker stone|landmarks?|mud|vehicles?|sky|grass|greenery|blue|red|white|colour|color')
 action=has('schedule a|book|create|arrange|add|reschedule|postpone|move|shift|cancel|delete|remove|set up|push back|organize|organise')
 calendar_query=has('catch up|lined up|speak with|see next|seeing|sit down|viewing|meet|meetings?|met|visits?|appointments?|walkthrough|calendar|schedule|events?|agenda|diary|available slots|busy|free|today|tomorrow|yesterday|upcoming|next call|follow up|calls?|what s next|plans|this week|next week|next month|dates?')
 notes=has('talk about|looking for|priorities|instructions|notes?|discussed|discussion|preferences?|requirements?|feedback|comments?|requested|want|wants|said|say')
 status=has('status|interested|interest|rejected|confirmed|reserved|sold|unsold|available|rejection|decision|agreed|bought|declined|dropped|converted|closed|grey|yellow|green')
 if not visual and not action:
  record=history_answer(q,label,score,ts,who,s['meetings'],cid,period,today)
  if record is not None:return record
  if has('revenue|commission|brokerage|stamp duty|payments?|paid|profit|turnover|invoices?|tax rate|market price|price|deposit|weather') or (label=='unsupported' and score>.42 and not (person or status or notes or calendar_query)):
   return reply("I don't have records to answer that question.",kind='unavailable')
 if has('calendar updates?|recent changes|rescheduled|cancellations?|cancelled|deleted|what changed|changed meetings|updates to my calendar'):
  changes=[x for x in s['calendarChanges'] if not cid or x['client']==cid]
  try:window=period(q,today)
  except ValueError:return reply('Please check that date.','clarify')
  if has('rescheduled'):changes=[x for x in changes if x['action']=='Rescheduled']
  if has('deleted|cancelled|cancellations?'):changes=[x for x in changes if x['action']=='Deleted']
  if s.get('googleLive') and not has('deleted|cancelled|rescheduled|cancellations?'):
   for e in s['meetings']:
    if e.get('updated') and (not cid or e.get('client')==cid):
     changes.append(dict(action='Google update',at=dt.datetime.fromisoformat(e['updated'].replace('Z','+00:00')).astimezone().replace(tzinfo=None).isoformat(),title=e['title'],client=e.get('client',''),site=e.get('site',''),time=e['time'],id=e['id']))
   changes.sort(key=lambda e:e['at'],reverse=True)
  if window:changes=[x for x in changes if str(window[0])<=x['at'][:10]<str(window[1])]
  text='No matching changes recorded in FlowFiles.'
  if changes:
   x=changes[0];text=f"{len(changes)} recorded changes. Most recent was {x['title']} with {who.get(x['client'],{'name':'Google Calendar'})['name']}, {x['action'].lower()}. Event date is {fmt(x)}."
  return reply(text,'changes',changes=changes[:20],clients=focus)
 if not person and not visual and (re.search(r'\b(?:with|for) [a-z]+ [a-z]+$',q) or re.search(r'\bstatus of [a-z]+ [a-z]+ s\b',q)) and not has('today|tomorrow|week|month|clients|all|my|upcoming|plots|sites|pending|yesterday|next year'):
  return reply('I could not identify that client. Try their full registered name.')
 if not person and not visual and re.search(r'\bwith [a-z]+(?: [a-z]+)?$',q) and not has('today|tomorrow|week|month|clients|all|pending|yesterday|me'):
  return reply('No clear client match. Please give the registered name.')
 if not person and not visual and re.search(r'\bstatus of [a-z]+ [a-z]+(?: s|$)',q) and not has('plots|all|my|the|sites|meetings|clients|this|properties|bda'):
  return reply('I could not match that client name. Please check the full name.')
 if not person and not visual and not byid and not number and re.search(r'(?:status of|appointment with|meeting with) (?:client )?[a-z]+(?: [a-z]+)?(?: s plot)?$',q) and not has('my|any|all|calendar|latest|upcoming|today|tomorrow|plots|meetings|properties|sites|clients|rejected|confirmed|reserved|sold|the'):
  return reply('Please check the client name. There is no clear match.')
 if notes and not visual and person and not calendar_query:
  return reply(cn+' — '+(person['notes'] or 'No client notes recorded.'),clients=focus)
 if person and status and calendar_query and has('and|also|plus') and not visual:
  first=answer(cn+' plot status',s,rank,{})
  second=answer('next meeting with '+cn,s,rank,{})
  second['text']=first['text']+' '+second['text']
  second['sites']=first.get('sites',[])
  return second
 if has('how many|count|number of') and has('photos|images|pictures') and not has('with|showing|have|featuring|contains?|trees?|gate|pole|wall|blue|red|green'):
  scope=[m for m in photos if m.get('client')==cid or cid in m.get('referenceClients',[]) or m['site'] in [t['id'] for t in ts]] if person or byid or number else photos
  return reply(str(len(scope))+' indexed photos'+(' linked to '+cn if person else '')+'.',clients=focus)
 if visual or (label=='visual' and not calendar_query and not status and not notes and not (person and len(q.split())<=2)):
  pool=photos
  if cid or byid or number:
   pool=[m for m in photos if (cid and (m.get('client')==cid or cid in m.get('referenceClients',[]))) or m['site'] in [t['id'] for t in ts]]
  if photo:
   pool=[m for m in pool if m['site']=='PHOTO-'+photo[1].zfill(2) or m.get('file','').startswith('Plot-'+photo[1].zfill(2)+'-')]
  if not pool:return reply('There are no matching photographs'+(' for '+cn if cn else '')+'.',clients=focus)
  if photo:
   m=pool[0];objects=', '.join(m.get('objects',[])) or 'no confidently labelled objects'
   cs=list(dict.fromkeys(([m['client']] if m.get('client') else [])+m.get('referenceClients',[])))
   text=f"Photo {photo[1]} · {m['address']}. Possible features include {objects}." if m.get('objects') else f"Photo {photo[1]} · {m['address']}. No confident object labels."
   if has('colour|color|blue|green|yellow|red|white|black|brown') and has('wall|house|building|gate|soil|car|fence'):
    from vision import embed
    from store import rows
    import numpy as np
    obj=next(k for k in ('wall','house','building','gate','soil','car','fence') if has(k))
    vec=next(v for x,v in rows() if x['id']==m['id'])
    candidates=sorted([(float(np.array(vec)@embed(k+' '+obj)),k) for k in ('red','blue','green','yellow','white','grey','brown','black')],reverse=True)
    text=f"Photo {photo[1]}. The closest colour match for the {obj} is {candidates[0][1]}, but I cannot verify it." if candidates[0][0]>.24 and candidates[0][0]-candidates[1][0]>.008 else f"I cannot reliably tell the colour of the {obj} in this photo."
   elif has('is there|does|contain|have|can you see'):
    desc=re.sub(r'\b(?:photo|picture|image|photograph) (?:number )?\d+','',q)
    desc=re.sub(r'\b(?:is|this|there|does|in|an|a|the|show|contain|have|can|you|see|of|any|it)\b',' ',desc).strip()
    if desc:
     r=rank(desc,{m['id']})
     text=('Possible match for '+desc+'. Please check the photo.' if r and r[0].get('category') in ('Strong evidence','Possible match requiring review') else 'I cannot reliably confirm '+desc+' in this photo.')
   if m.get('landmark'):text+=' Visible landmark — '+m['landmark']+'.'
   if has('client|whose|who'):text+=' Linked clients — '+(', '.join(who[i]['name'] for i in cs if i in who) or 'none')+'.'
   if has('where|location|coordinates') and m.get('lat') is not None:text+=f" {m['origin']} · {m['lat']:.5f}, {m['lon']:.5f}."
   return reply(text,'visual',photos=[dict(id=m['id'],score=None)],clients=cs)
  query=client_query or raw
  if person:
   for w in q.split():
    if any(difflib.SequenceMatcher(None,w,n).ratio()>=.82 for n in clean(cn).split()):query=re.sub(r'\b'+re.escape(w)+r"\b(?:['’]s)?",' ',query,flags=re.I)
  if byid:query=re.sub(r'\bBDA[- ]?\d+\b','',query,flags=re.I)
  ranked=rank(query,{m['id'] for m in pool},all_scores=True)
  if ranked and ranked[0].get('category'):
   from visual_search import response
   out=response(ranked,focus)
   if scene and out['photos'] and has('plots?|sites?|propert(?:y|ies)'):
    shown={r['id'] for r in out['photos']}
    linked={k for p in pool if p['id'] in shown for k in [p.get('site'),*(p.get('sites') or [])]}
    out['sites']=[t['id'] for t in ts if t['id'] in linked]
    out['text']+=(' Review the linked plots. Proximity is unverified.' if out['sites'] else
                  ' No matching photo is linked to a recorded plot. Proximity is unverified.')
   if client_query and out['photos']:
    scene_clients(out,pool,s)
   elif has('who|whose|which client') and out['photos']:
    best=next(m for m in pool if m['id']==out['photos'][0]['id'])
    ids=[k for k in [best.get('client'),*best.get('referenceClients',[])] if k in who] or list(next((t['interests'] for t in sites if t['id']==best['site']),{}))
    out.update(clients=ids,text=out['text']+' Linked clients on first result: '+(', '.join(who[i]['name'] for i in ids if i in who) or 'none')+'.')
   return out
  result=ranked
  if ranked and ranked[0]['score'] is not None:
   result=[r for r in ranked[:12] if r['score']>=ranked[0]['score']-.045]
  if not result:return reply("No photos match those filters. Unverified listing photos have no parcel sale status.",clients=focus)
  text=f"{len(result)} nearest images to inspect. No confident match has been established. Ranking uses image similarity and available landmark notes; relationships and absence of objects are unverified."
  if has('who|whose|which client'):
   m=next(m for m in photos if m['id']==result[0]['id'])
   focus=[k for k in [m.get('client'),*m.get('referenceClients',[])] if k in who] or list(next((t['interests'] for t in sites if t['id']==m['site']),{}))
   text='Closest photo — '+(', '.join(who[k]['name'] for k in focus) or 'no linked client')+'. Verify the visual match.'
  return reply(text,'visual',photos=result,morePhotos=ranked[len(result):],clients=focus)
 if person and has('phone|telephone|email|contact|mobile|call number|reach|dial') and not action:
  return reply(cn+' · '+(person.get('phone') or 'No phone')+' · '+(person.get('email') or 'No email'),clients=focus)
 if has('last|latest|recent') and has('meeting|visit|appointment') and has('photo|picture|image'):calendar_query=False
 if label=='directory' and score>.35 and not (person or status or action or calendar_query or notes or byid or number) and has('all|every|entire|directory|list|how many|headcount|count|roster'):
  return reply(str(len(people))+' clients.',clients=list(who))
 if calendar_query or action or (label in ('agenda','meetings','completed','action') and score>.31 and not status and not (person and clean(cn)==q)):
  try:span=period(q,today)
  except ValueError:return reply('Please check that date and try again.')
  events=[e for e in s['meetings'] if (not person or cid==e['client']) and (not (number or byid) or e['site'] in [t['id'] for t in ts])]
  finished=has('complete|completed|done|finished|finish|wrapped up|wrap up|concluded') or (label=='completed' and score>.35 and has('outcomes recorded|recorded outcomes|concluded|wrapped|closed out'))
  if finished and not action:events=[e for e in events if e.get('completed')]
  if span and not action:
   field='completed' if finished else 'time'
   events=[e for e in events if span[0]<=dt.date.fromisoformat(e[field][:10])<span[1]]
  if has('site visits?|walkthrough'):events=[e for e in events if re.search('visit|walkthrough',e['title'],re.I)]
  if has('calls?|follow up'):events=[e for e in events if re.search('call|follow',e['title'],re.I)]
  if has('morning|afternoon|evening') and not action:
   lo,hi=(0,12) if 'morning' in q else (12,17) if 'afternoon' in q else (17,24)
   events=[e for e in events if lo<=int(e['time'][11:13])<hi]
  def phase(e):
   if e.get('completed'):return 'Completed'
   if e.get('allDay') and e['time'][:10]==str(today):return 'Today'
   return 'Scheduled' if e['time']>=now.isoformat() else 'Awaiting outcome'
  past=has('last|previous|history|yesterday|most recent|was|did|met|past|completed|done|outcome|happened|over|pending|waiting') or notes
  if action:past=False
  if finished:events=[e for e in events if phase(e)=='Completed']
  elif has('pending|awaiting|waiting'):events=[e for e in events if phase(e)=='Awaiting outcome']
  elif past and not span:events=[e for e in events if phase(e) not in ['Scheduled','Today']]
  elif not span or has('upcoming|next meeting|next appointment|scheduled|remaining|next visit'):
   events=[e for e in events if phase(e) in ('Scheduled','Today')]
  events=sorted(events,key=lambda e:e['time'],reverse=past)
  if has('when did|last meet|last meeting|next meeting|next appointment|next visit|previous meeting|last visit|next event|what s next|next call|when is my next|when do i meet|when will|most recent|when am i meeting|when is the meeting|when is my meeting|when do i see') and not has('how many'):events=events[:1]
  scope=' with '+cn if person else ''
  if action:
   verb='cancel' if has('delete|remove|cancel') else 'move' if has('reschedule|postpone|move|shift|push back') else 'create'
   if not person:return reply('Which client should I use? Include their name and the date. No changes were made.')
   if verb!='create' and not events:return reply('No upcoming meeting found'+scope+'. Nothing changed.',clients=focus)
   time=re.search(r'\bat (\d{1,2})(?: (\d\d))? ?(am|pm)?\b',q)
   when=events[0]['time'] if verb!='create' else str(today)+'T10:00'
   if verb!='cancel' and span:when=str(span[0])+when[10:]
   if time and verb!='cancel':
    h=int(time[1]);minute=int(time[2] or 0)
    if h>23 or minute>59:return reply('Please specify a valid time.')
    if time[3]:h=h%12+(12 if time[3]=='pm' else 0)
    when=when[:11]+f'{h:02}:{minute:02}'
   draft=dict(client=cid,site=ts[0]['id'] if ts else '',title='Follow-up call' if has('call') else 'Site visit',time=when,notes='') if verb=='create' else {**events[0],'time':when}
   if draft.get('external'):return reply('This event belongs to Google Calendar. Open it there to change it.','calendar',events=[draft],clients=focus)
   return reply('Review the '+('cancellation' if verb=='cancel' else 'suggested time')+scope+' for '+fmt(draft)+'. Nothing has changed yet.','calendar',draft=draft,verb=verb,clients=focus)
  if finished and has('how many|count|number of|total'):
   window=''
   if span:
    end=span[1]-dt.timedelta(days=1)
    window=' on '+span[0].strftime('%d %B %Y') if span[0]==end else ' from '+span[0].strftime('%d %b %Y')+' to '+end.strftime('%d %b %Y')
   return reply(str(len(events))+' completed '+('meeting' if len(events)==1 else 'meetings')+scope+window+'.','calendar',clients=focus,events=[{**e,'phase':'Completed'} for e in events[:50]])
  if has('pending|awaiting|waiting') and has('how many|count|total'):
   return reply(str(len(events))+' meetings awaiting an outcome'+scope+'.','calendar',clients=focus,events=[{**e,'phase':phase(e)} for e in events[:50]])
  if not events:
   window=(' on '+span[0].strftime('%d %B %Y') if span and (span[1]-span[0]).days==1 else ' in that period' if span else '')
   return reply('No matching '+('past' if past else 'upcoming' if not span else '')+' appointments'+scope+window+'.','calendar',clients=focus)
  first=events[0]
  title=first['title']+(' with '+who[first['client']]['name'] if first['client'] in who else '')
  text=title+' — '+fmt(first)+'. '+phase(first)+'.'
  if first.get('outcome'):text+=' '+first['outcome']+'.'
  if notes:text+=' '+(first.get('notes') or 'No meeting notes recorded.')
  if len(events)>1 or has('how many|count'):text=f'{len(events)} appointments. '+text
  return reply(text,'calendar',clients=focus,events=[{**e,'phase':phase(e)} for e in events[:50]])
 if person:
  if has('phone|mobile|contact|email|reach|call number'):return reply(cn+' · '+(person.get('phone') or 'No phone')+' · '+(person.get('email') or 'No email'),clients=focus)
  text=cn+' — '+person['stage']+'.'
  if has('how many|number of|count') and has('plots|properties|sites'):
   return reply(cn+' has '+str(len(ts))+' linked plots.',clients=focus,sites=[t['id'] for t in ts])
  ts.sort(key=lambda t:t['interests'].get(cid)!=person['stage'])
  if ts:
   t=ts[0];text+=f" {t['id']}, site {t['number']} is {t['status'].lower()}."
   if has('where|location|address|locality|size|area|big|dimension'):text+=f" {t['name']}, {t['record']} square metres."
   if len(ts)>1:text+=f' {len(ts)} linked plots in total.'
  else:text+=' No linked plots.'
  return reply(text,clients=focus,sites=[t['id'] for t in ts])
 if byid or number:
  t=ts[0];cs=list(t['interests'])
  return reply(f"{t['id']}, site {t['number']} is {t['status'].lower()}. {t['name']}, {t['record']} square metres. "+', '.join(who[k]['name']+' — '+t['interests'][k] for k in cs if k in who),clients=cs,sites=[t['id']])
 if has('clients?|buyers?|leads?') and has('named|called|by the name of|with the name') and not person:
  return reply('No clients found. Please check the name.',clients=[],missingClient=True)
 if has('clients?|buyers?|leads?|who') and not has('plots?|sites?|properties') and (has('clients|buyers|leads|customers|directory|everyone|confirmed|rejected|continue|interested|enquiry|deciding|closed|pending|follow ups|how many|all') or label=='directory' or q in ('client','buyer','lead')) and not re.search(r'\b(?:client|buyer) [a-z]+ [a-z]+ s\b',q):
  wanted=next((k for k in ['Confirmed','Rejected','Enquiry','Continue meeting','New','Closed'] if k.lower() in q),None)
  if has('interested|follow ups|deciding|continue|continuing'):wanted='Continue meeting'
  cs=[c for c in people if not wanted or c['stage']==wanted]
  return reply(str(len(cs))+' clients'+(' at stage '+wanted if wanted else '')+'.',clients=[c['id'] for c in cs])
 if (has('plots?|sites?|properties|inventory|sold|available|unsold|reserved|parcels?|lots?') or (label=='inventory' and score>.34)) and not has('status of|whose|belongs to'):
  if has('unsold|not sold|not yet sold|yet to sell'):ts=[t for t in ts if t['status']!='Sold']
  elif has('available|grey|gray|open|remaining stock'):ts=[t for t in ts if t['status']=='Available']
  elif has('sold|green'):ts=[t for t in ts if t['status']=='Sold']
  elif has('yellow|reserved'):ts=[t for t in ts if t['status']=='Reserved']
  for loc in ['kengeri','anjanapura','banashankari','smv','visvesvaraya','arkavathy']:
   if loc in q:ts=[t for t in ts if ('visvesvaraya' if loc=='smv' else loc) in t['name'].lower()]
  stats=Counter(t['status'] for t in ts)
  if not ts:return reply('No matching plots.',sites=[])
  return reply(f"{len(ts)} plots. "+', '.join(str(n)+' '+v.lower() for v,n in stats.items())+'.',sites=[t['id'] for t in ts])
 return reply('I couldn’t match that question. Please include a registered client name, BDA number, photo number or calendar date.')
