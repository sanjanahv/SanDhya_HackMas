"""Ground cloud tool choices and conversational references in the current local snapshot."""
import datetime as dt
import re
import openai_tools as cloud
from questions import answer,clean,period,requested_client,resolve
from ledger import IST

def reply(text,kind='records',**kw):
    return dict(kind=kind,text=text,**kw)

def project_answer(q,s):
    projects=s.get('projects',[])
    if not projects:
        return reply("FlowFiles doesn't have any project records yet. Add projects in Profile to track project completions.",'unavailable')
    try:span=period(q,dt.datetime.now(IST).date())
    except ValueError:return reply('Please check the project date.','clarify')
    if re.search(r'\b(quarter|year|between|since|before|after|past \d+|last \d+|previous \d+)\b',q) or (not span and re.search(r'\b20\d\d\b',q)):
        return reply('Specify a calendar day, week or month for project reporting.','clarify')
    if re.search(r'\b(active|pending|open|ongoing|unfinished|in progress)\b',q):
        if span:return reply('Only current open projects and dated completions are recorded.','unavailable')
        data=[p for p in projects if not p['completed']]
        mode='open'
    elif span or re.search(r'\b(complet\w*|done|deliver\w*|finish\w*|closed|wrap\w*)\b',q):
        data=[p for p in projects if p['completed'] and (not span or span[0]<=dt.date.fromisoformat(p['completed'])<span[1])]
        data.sort(key=lambda p:p['completed'],reverse=True)
        mode='completed'
    else:data=projects;mode='recorded'
    scope=(' from '+str(span[0])+' to '+str(span[1]-dt.timedelta(days=1))) if span else ''
    return reply(f"{len(data)} {mode} project"+('s' if len(data)!=1 else '')+scope+'.'+(' '+', '.join(p['name'] for p in data[:4])+'.' if data else ''),projects=data)

def contextual(q,s,ctx):
    people={c['id']:c for c in s['clients']}
    sites={t['id']:t for t in s['sites']}
    site=sites.get(ctx.get('site'))
    cid=ctx.get('id')
    if re.fullmatch(r'(?:what about |show |show me |who was )?(?:the )?(?:previous|next) (?:one|client|buyer|sale)',q):
        if not ctx.get('sale') or not site:return reply('Which sale should I start from? Ask for the latest sale first.','clarify')
        from sales import timestamp
        dated=[]
        for t in sites.values():
            if t['status']!='Sold':continue
            recorded=timestamp(t.get('soldAt')) or min((d for e in s['meetings'] if e.get('site')==t['id'] and e.get('outcome')=='Confirmed' and e.get('client')==t.get('client') and (d:=timestamp(e.get('completed')))),default=None)
            if recorded and recorded.date()<=dt.datetime.now(IST).date():dated.append((recorded,t))
        current=next((d for d,t in dated if t['id']==site['id']),None)
        if not current:return reply("The earlier selection has no current dated sale.",'clarify')
        back='previous' in q
        target=(max if back else min)((d for d,t in dated if (d<current if back else d>current)),default=None)
        matches=[t for d,t in dated if d==target]
        if not matches:return reply('There are no more dated sale confirmations in that direction.')
        return reply('Recorded '+target.strftime('%d %B %Y')+' — '+', '.join(people.get(t['client'],{}).get('name','Unknown')+' · '+t['id'] for t in matches)+'.','history',sites=[t['id'] for t in matches],clients=[t['client'] for t in matches])
    if re.search(r'\b(that|this|same|her|his|their) (plot|site|parcel|property)\b',q) and not re.search(r'\b(photos?|pictures?|meetings?|sell|sold|status)\b',q):
        if site and cid in people and cid not in site['interests']:site=None
        if not site and cid in people:
            found=[t for t in sites.values() if cid in t['interests']]
            if len(found)==1:site=found[0]
            elif found:return reply('Which linked site do you mean?','clarify',sites=[t['id'] for t in found])
        if not site:return reply('Which site do you mean? Give its BDA number.','clarify')
        return reply(f"{site['id']} · site {site['number']} in {site['name']}. {site['record']} square metres, {site['status'].lower()}.",sites=[site['id']])
    if re.fullmatch(r'(?:show |show me |open )?(?:that|this|the same) (?:photo|image|picture)',q):
        m=next((m for m in s['photos'] if m['id']==ctx.get('photo')),None)
        if not m:return reply('Which photograph do you mean?','clarify')
        return reply(m['address'],'visual',photos=[dict(id=m['id'],score=None)])
    if re.search(r'\b(his|her|their|him|them|this client|that client|he|she)\b',q) and cid not in people and not resolve(q,s['clients']):
        return reply('Which client do you mean? Please give a name.','clarify')

def translate(plan,q,s):
    """Model output is limited to read operations and literal user-provided filters."""
    tool,a=plan
    if tool=='local':return None
    if re.search(r'\b(his|her|their|them|him|he|she|this client|that client)\b',q):return None
    name=clean(a.get('name',''))
    when=clean(a.get('period',''))
    desc=clean(a.get('description',''))
    op=a.get('operation')
    if any(' '+v+' ' not in ' '+q+' ' for v in (name,when,desc) if v):return None
    if when and not period(when,dt.datetime.now(IST).date()):return None
    if period(q,dt.datetime.now(IST).date())!=period(when,dt.datetime.now(IST).date()):return None
    if re.search(r'\b(before|after|year|quarter|since|between|morning|evening|afternoon|not|except|without|only|unsold|never|price|money|revenue|amount|cost|worth|commission|how much|profit|kengeri|anjanapura|banashankari|smv|visvesvaraya|arkavathy)\b',q):return None
    if when and tool not in ('sales','calendar','projects'):return None
    if re.search(r'\b(bda|site \d+|plot \d+|photo \d+|book|cancel|add|create|move|delete|reschedule|update|and|or)\b',q):return None
    if name:
        hits=[c for c in s['clients'] if ' '+name+' ' in ' '+clean(c['name'])+' ']
        if len(hits)!=1:return None
        name=hits[0]['name']
    elif resolve(q,s['clients']) or requested_client(q):return None
    if tool=='clients':
        if op in ('status','notes','contact') and name:
            return {'status':'status of ','notes':'notes for ','contact':'contact details for '}[op]+name
        if not name and re.search(r'\b(all|clients|customers|buyers|directory|leads|everyone)\b',q):return 'list clients '+('' if op=='list' else op)
    if tool=='calendar':
        return dict(next='next meeting',last='last meeting',list='appointments',completed='count completed meetings',pending='count pending meetings',changes='calendar updates')[op]+(' with '+name if name else '')+' '+when
    if tool=='sales':
        return {'latest':'latest sale','earliest':'first sale','count sold':'how many sites sold','count buyers':'how many buyers purchased plots','available':'available plots','reserved':'reserved plots','sold':'sold plots','all':'all plots','latest confirmation':'last client who confirmed','latest rejection':'last client who rejected'}[op]+(' for '+name if name else '')+' '+when
    if tool=='projects' and re.search(r'\b(projects?|developments?)\b',q):return 'projects completed '+when
    if tool=='photos' and desc:return 'find photos '+('for '+name+' ' if name else '')+'with '+desc

def verify(result,s):
    if not isinstance(result,dict) or not result.get('text'):return reply('Please rephrase that question.','clarify')
    for k in ('clients','sites','photos','morePhotos','events','projects'):
        records=s.get({'morePhotos':'photos','events':'meetings'}.get(k,k),[])
        ids={x['id'] for x in records}
        if any((v.get('id') if isinstance(v,dict) else v) not in ids for v in result.get(k,[])):
            return reply("I couldn't verify the linked records. Please refresh and try again.",'unavailable')
    return result

def run(raw,s,rank,ctx,options,root):
    q=clean(raw)
    from visual_search import followup
    result=followup(q,ctx,s,rank) or contextual(q,s,ctx)
    method='Local'
    notice=''
    if result is None:
        local=answer(raw,s,rank,ctx)
        result=local
        if cloud.ready() and options.get('language') is True and not local.get('draft') and not local.get('missingClient') and local['kind'] not in ('clarify','unavailable'):
            try:
                plan=cloud.plan(raw)
                canonical=translate(plan,q,s)
                if canonical:
                    candidate=answer(canonical,s,rank,ctx)
                    # Do not replace scoped records, actions, explicit visual details or specific dates.
                    fallback=local['text'].startswith(('I couldn','Please check the client','No clear client','Which client should'))
                    tool,args=plan
                    # A narrowly scoped tool can refine generic inventory and directory replies.
                    broad=local['kind']=='records' and (len(local.get('sites',[]))>1 or len(local.get('clients',[]))>1)
                    refine=(broad and tool=='sales' and candidate['kind']=='history' and
                            args.get('operation') in ('latest','earliest','latest confirmation','latest rejection') and
                            re.search(r'\b(recently|recent|latest|last|newest|first|earliest|oldest|just)\b',q) and
                            not re.search(r'\b(count|all|how many|\d+|two|three|four|five)\b',q))
                    named=tool=='clients' and args.get('name') and local.get('clients')==candidate.get('clients') and len(candidate.get('clients',[]))==1 and args['operation'] in ('contact','notes') and not re.search(r'\b(status|stage|meet|meeting|calendar|where|when|size|area)\b',q)
                    if not candidate.get('draft') and (fallback or refine or named or (candidate['kind']==local['kind'] and candidate['text']==local['text'])):
                        result=candidate
                        method='OpenAI + local records'
            except Exception:notice='Cloud routing unavailable. Used local search.'
    result=verify(result,s)
    if result['kind']=='visual' and cloud.ready() and options.get('vision') is True and result.get('photos') and result['photos'][0].get('score') is not None:
        try:
            allrows=result['photos']+result.get('morePhotos',[])
            if result.get('calibrated') is False:
                allrows=[r for r in allrows if r.get('category')!='No reliable match']
            lookup={m['id']:m for m in s['photos']}
            pool=[lookup[r['id']] for r in allrows[:8]]
            ids=cloud.vision(raw,pool,root)
            rows={r['id']:r for r in allrows}
            result.update(photos=[rows[i] for i in ids],morePhotos=[r for r in allrows if r['id'] not in ids],text=f"{len(ids)} possible matches from {len(pool)} images reviewed. Verify the visual details." if ids else f"No confident visual match in the {len(pool)} images reviewed. You can still inspect the local results.")
            if re.search(r'\b(who|whose|which client)\b',q):
                m=lookup[ids[0]] if ids else {}
                linked=set(m.get('referenceClients',[]))|{m.get('client')}
                if not any(linked):linked=set(next((t['interests'] for t in s['sites'] if t['id']==m.get('site')),{}))
                cs=[c for c in s['clients'] if c['id'] in linked]
                result['clients']=[c['id'] for c in cs]
                if cs:result['text']+=' Closest image — '+', '.join(c['name'] for c in cs)+'.'
            method='OpenAI vision + local search'
        except Exception:notice='Vision review unavailable. Showing local estimates.'
    result['engine']=method
    if notice:result['warning']=notice
    return verify(result,s)
