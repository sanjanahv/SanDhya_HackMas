"""Read-only composition of parcel filters and client relationships on the current snapshot."""
import math
import re
from collections import Counter, defaultdict
from functools import lru_cache

from nlp_entities import fold, in_text, resolve, NUMBERS
from nlp_reports import active, reply

PROPERTY = r'sites?|plots?|propert(?:y|ies)|parcels?|lots?|land|listings?'
PEOPLE = r'clients?|customers?|buyers?|leads?|prospects?'
PLACES = r'layouts?|localit(?:y|ies)|neighbou?rhoods?|areas?|locations?|districts?|blocks?'
SQ = r'(?:sq(?:uare)?\s*(?:m(?:et(?:re|er)s?)?|feet|foot|ft|yards?|yds?)|m2|ft2|acres?|hectares?)'
VALUE = r'\d+(?:\.\d+)?'
RANGE = re.compile(rf'\b(?:between\s+|from\s+)?({VALUE})\s*({SQ})?\s*(?:and|to|[-–])\s*({VALUE})\s*({SQ})\b')
BOUND = re.compile(rf'\b(at least|no less than|minimum(?: of)?|at most|no more than|maximum(?: of)?|'
                   rf'larger than|bigger than|greater than|more than|above|over|exceeding|'
                   rf'less than|smaller than|under|below|up to|exactly|equal to)?\s*({VALUE})\s*({SQ})\b')
INTEREST = r'interest(?:ed|s)?|lik(?:e|ed|es)|keen|shortlisted|enquir(?:ed|y|ies)|inquir(?:ed|y|ies)'
PREFERENCE = r'preferences?|requirements?|looking for|wants?|prefers?|budget|suggest|recommend|suitable|matching|match|fit|shortlist'
VISIT = r'visited|viewed|shown|showed|saw|toured|(?:did|have) (?:we|i|you) show'
STATUS = {'available':'Available','reserved':'Reserved','sold':'Sold'}
LINKS = {'reject':'Rejected','declin':'Rejected','confirm':'Confirmed','enquir':'Enquiry','inquir':'Enquiry'}


def has(q, pattern):
    return bool(re.search(r'\b(?:'+pattern+r')\b',q))


def unit(name):
    value = re.sub(r'^sq(?:uare)?\s*','',name or '')
    if value.startswith('f'):return .09290304, 'ft²'
    if value.startswith('y'):return .83612736, 'yd²'
    if value.startswith('acre'):return 4046.8564224, 'acres'
    if value.startswith('hectare'):return 10000., 'ha'
    return 1., 'm²'


def recorded(site):
    try:
        a=float(site.get('record'))
        return a if math.isfinite(a) and a>0 else None
    except (TypeError,ValueError):
        return None


def size_filters(q):
    """Keep exact decimals through unit conversion. Report invalid ranges explicitly."""
    bounds=[]
    def interval(match):
        lo,u,hi,v=match.groups()
        lower=float(lo)*unit(u or v)[0]
        upper=float(hi)*unit(v)[0]
        if lower>upper:raise ValueError('The minimum area exceeds the maximum. Check both numbers and units.')
        bounds.append(lambda n: lower<=n<=upper)
        return ' '
    def bound(match):
        op,value,u=match.groups()
        x=float(value)*unit(u)[0]
        if op in ('at least','no less than','minimum','minimum of'):test=lambda n:n>=x
        elif op in ('at most','no more than','maximum','maximum of','up to'):test=lambda n:n<=x
        elif op in ('less than','smaller than','under','below'):test=lambda n:n<x
        elif op in (None,'exactly','equal to'):test=lambda n:math.isclose(n,x,abs_tol=.005)
        else:test=lambda n:n>x
        bounds.append(test)
        return ' '
    q=BOUND.sub(bound,RANGE.sub(interval,q))
    return q,bounds


@lru_cache(4)
def place_index(labels):
    # The comma-separated locality and the layout preceding the block are both searchable.
    lookup=defaultdict(set)
    for k,name,locality in labels:
        chunks=name.split(',')
        candidates=[name,*chunks,locality]
        prefix=re.split(r'\b\d+(?:st|nd|rd|th)?\s+(?:block|stage|phase)\b',chunks[0],flags=re.I)[0]
        candidates.extend([prefix,re.split(r'\b(?:layout|township)\b',prefix,flags=re.I)[0]])
        for item in candidates:
            label=fold(item)
            if len(label)>=3 and not re.fullmatch(PLACES+'|'+PROPERTY,label):
                lookup[label].add(k)
    return sorted(lookup.items(),key=lambda pair:-len(pair[0]))


def localities(text, sites):
    labels=tuple((t['id'],t.get('name') or '',t.get('locality') or '') for t in sites)
    text=' '+fold(text)+' '
    matches=[]
    for name,ids in place_index(labels):
        if ' '+name+' ' in text:
            matches.append((name,ids))
            text=text.replace(' '+name+' ',' ')
    return matches,text.strip()


def response(text, rows, clients=(), **extra):
    return reply(text,sites=[t['id'] for t in rows],clients=list(clients),inventory=True,**extra)


def clarify(text):
    return reply(text,'clarify')


def unresolved_conditions(rest):
    """Treat unknown modifiers as constraints, never as permission to widen a search."""
    for match in re.finditer(r'\b(?:with|having|have|has|featuring|including|containing)\s+(?:(?:a|an|the|any|no|at least)\s+)?(.+)',rest):
        clause=match[1]
        if not re.match(r'(?:'+PEOPLE+'|'+PROPERTY+'|'+INTEREST+
                        r'|available|reserved|sold|unsold|active|linked|confirmed|rejected|area|size|recorded|most|largest|smallest|in|only)\b',clause):
            return True
    return has(rest,r'road access|amenities|swimming pools?|parking|gym|gardens?|sea view|bedrooms?|bhk')


def preferences(q,customer,s):
    pref=s.get('preferences',{}).get(customer['id'],{})
    parts=[]
    for field,key in [('locations','Preferred locations'),('features','Features')]:
        if pref.get(field):parts.append(key+' — '+', '.join(pref[field]))
    for field,key in [('minArea','Minimum area'),('maxArea','Maximum area'),('budget','Budget')]:
        if pref.get(field) is not None:
            parts.append(key+' '+str(pref[field])+(' m²' if field!='budget' else ''))
    text=customer['name']+' · '+(' · '.join(parts) if parts else 'No structured preferences recorded.')
    if customer.get('notes'):text+=' Notes — '+customer['notes']
    if has(q,r'suggest|recommend|suitable|matching|match|fit|shortlist'):
        from client_management import suggestions
        matches=suggestions(s['sites'],pref,s.get('reviews',{})) if parts else []
        if not parts:return clarify('Save location, area or feature preferences in the client profile before asking for suggestions.')
        # Candidates with unverified requirements must not be called confirmed matches.
        gaps=sorted({gap for item in matches for gap in item['unknown']})
        text+=f' {len(matches)} available candidates for review.'
        if gaps:text+=' '+'. '.join(gaps)+'.'
        return reply(text,clients=[customer['id']],sites=[r['id'] for r in matches],inventory=True)
    return reply(text,clients=[customer['id']],inventory=True)


def route(raw, normalized, s, memory, ctx):
    """Claim supported read queries only. Leave actions, media and calendar to their handlers."""
    if memory.slots or memory.suggestion or memory.awaiting:return
    if re.search(r'\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b',raw):return
    if has(normalized,r'calendar|meetings?|appointments?|calls?|schedule|tomorrow|yesterday|today|week|month|year|'
           r'photos?|photographs?|images?|pictures?|visual|landmarks?|tree|tank|gate|wall|scooter|fence|building|'
           r'legal(?:ly)?|owners?|owns?|owned|ownership|price|cost|title|projects?|sale history|recent|latest|last|'
           r'reschedule|confirm|cancel|mark|edit|delete|update|send|book|create|assign|change|ignore|password|key|'
           r'compare|versus|vs|coordinates?|verified|gps|directions?|route|viewport|map|nearby|nearest|closest|distance|'
           r'multiple|(?:first|second|third|fourth|fifth|previous|other) (?:one|client|result|site|plot|property)'):
        return
    # Restore numeric punctuation lost by the general spelling normalizer.
    q=normalized
    if re.search(r'\d[.,]\d|[²–]|sq\.',raw,re.I):
        q=re.sub(r'(?<=\d),(?=\d{3}\b)','',raw.casefold()).replace('²','2')
        q=re.sub(r'\b(sq|ft|yd)\.',r'\1',q).strip(' ?!.')
    q=re.sub(r"\b(?:vacant|unreserved|for sale|still open|on the market)\b",'available',q)
    q=re.sub(r'\b(?:not sold|excluding sold|except sold|unsold)\b','unsold',q)
    q=re.sub(r'\bwithout (?=(?:any )?(?:active |interested |linked )?(?:clients?|buyers?|interest|enquiries)\b)(?:any )?','no ',q)
    q=re.sub(r'\b(?:land parcels?|real estate listings?)\b','plots',q)
    q=re.sub(r'\b(top|first|largest|biggest|smallest) ([a-z]+)\b',
             lambda m:m[1]+' '+str(NUMBERS.get(m[2],m[2])),q)
    q=re.sub(rf'\b({VALUE}\s*{SQ})\s*(?:or more|and above|and up|\+)',r'at least \1',q)
    q=re.sub(rf'\b({VALUE}\s*{SQ})\s*(?:or less|and below)',r'at most \1',q)
    if has(q,r'near|close to|next to|around|within|beside|along|opposite|facing|behind|outside|without|except|excluding|never|not|or|lakh|crore|rupees?|inr') or re.search(r'\d+\s*(?:by|x|×)\s*\d+|₹',q):return
    previous=memory.previous.get('sites',[])
    follow=has(q,r'these|those|them|ones|it|that site|this site|that plot|this plot|of the above|of the results|among them')
    if memory.filter_text=='inventory' and has(q,r'only|what about|which of|how about|how many|which one'):
        follow=follow or not has(q,PROPERTY)
    property_query=has(q,PROPERTY)
    place_query=has(q,PLACES)
    people_query=has(q,PEOPLE+'|who|whom')
    sizes=has(q,SQ)
    preference=has(q,PREFERENCE)
    contact=has(q,r'phone|contact|mobile|email|e mail|telephone')
    explicit_id=has(q,r'[a-z]{2,12}-\d+[a-z0-9]*')
    if not (property_query or place_query or sizes or follow or explicit_id or preference or contact or
            people_query and has(q,INTEREST+'|in|from|at')):return
    if memory.filter_text in ('visual','compare') and follow:return

    sites=s['sites']
    people=s['clients']
    by_id={c['id']:c for c in people}
    named=in_text(q,people)
    if not named and has(q,r'did|does|for|liked|reject(?:ed)?|interested|want|prefer|need'):
        # Resolve whole name slots only. A first-name match cannot erase an unknown surname.
        partial=re.search(r'\b(?:did|does|for|has|is)\s+([\w -]+?)\s+(?:like|want|prefer|reject|interested|looking for|shortlist)\b',q)
        if partial and not has(partial[1],PROPERTY+'|'+PEOPLE+'|the|this|my|she|he|they|who|most|available'):
            candidate=resolve(partial[1],people)
            if candidate.state=='exact':named=candidate.matches
            elif candidate.state in ('suggest','variation','ambiguous'):
                return reply('Which client do you mean? Choose the full name.','clarify',choices=[c['name'] for c in candidate.matches])
            else:return reply('That client is not in the current records.','unavailable',missingClient=True,clients=[])
    if len(named)>1:
        if len({fold(c['name']) for c in named})==1:
            return reply('Several clients share that name. Choose a profile.','clarify',duplicates=True,clients=[c['id'] for c in named])
        return
    customer=named[0] if named else None
    if has(q,'his|her|their|he|she|this client|that client') and not customer and not (follow and previous):
        ids=memory.previous.get('clients',[])
        if len(ids)!=1 or memory.prior_client or ids[0] not in by_id:return
        customer=by_id[ids[0]]
        if customer.get('revision',0)!=memory.revisions.get(('clients',ids[0]),0):
            return clarify('This client changed. Please identify them again.')
    if contact and customer and not property_query and not preference:
        residual=' '+fold(q)+' '
        residual=residual.replace(' '+fold(customer['name'])+' ',' ')
        if not re.sub(r'\b(?:can|could|would|will|you|please|me|tell|give|show|find|get|i|need|may|see|want|my|the|what|is|are|how|do|to|'
                      r'of|for|and|client|s|phone|contact|mobile|email|address|telephone|number|details|information|info|his|her|their)\b','',residual).strip():
            return reply(' · '.join([customer['name'],customer.get('phone') or 'No phone',customer.get('email') or 'No email']),clients=[customer['id']])
    if preference and customer and not sizes and not has(q,r'available|reserved|sold|reject(?:ed)?|interested|confirmed'):
        return preferences(q,customer,s)
    mentioned=re.findall(r'(?<!\w)[a-z]{2,12}-\d+[a-z0-9]*(?!\w)',q)
    specific=[t for t in sites if str(t['id']).casefold() in mentioned]
    if mentioned and (len(mentioned)!=1 or not specific):return
    try:body,bounds=size_filters(q)
    except ValueError as error:return clarify(str(error))
    number=re.search(r'\b(?:site|plot|parcel|lot|property|(?:area|size) of)\s+(?:(?:number|no\.?)\s+)?#?([a-z]*\d+[\w/]*)\b',body)
    if number and not specific:
        specific=[t for t in sites if str(t.get('number','')).casefold()==number[1]]
        if not specific:return reply('No property has that site number.','unavailable')
    if customer:
        body=' '+fold(body)+' '
        body=body.replace(' '+fold(customer['name'])+' ',' ')
    places,rest=localities(body,sites) if place_query or property_query or has(body,'in|at|from|of') else ([],fold(body))
    if len(places)>1:return clarify('Which single layout or locality should I use?')
    if places and specific:
        specific=[t for t in specific if t['id'] in places[0][1]]
        if not specific:return reply('That site is not in the requested location.','unavailable')
    if len(specific)>1:
        return reply('That number occurs in several layouts. Select a site.','clarify',sites=[t['id'] for t in specific])

    status=[k for k in [*STATUS,'unsold'] if has(rest,k)]
    if len(status)>1:return
    link=next((value for prefix,value in LINKS.items() if has(rest,prefix+r'\w*')),None)
    wants_active=has(rest,INTEREST+'|wants to buy|want to buy') and not link
    no_links=has(rest,r'no (?:active |interested |linked )?(?:'+PEOPLE+r'|interest|enquiries)')
    visits=has(rest,VISIT)
    ranking=has(rest,'largest|biggest|smallest|highest area|lowest area|sort by area')
    aggregate=has(rest,'average|mean|total area|combined area|sum of')
    group=not specific and not ranking and has(rest,r'layouts|localities|neighbou?rhoods|areas|locations|districts|blocks|by layout|by locality|by area|which layout|which locality|which area')
    interest_rank=has(rest,r'most (?:interested clients|interest|enquiries|inquiries)|highest (?:interest|demand)')
    scoped=bool(places or specific or bounds or follow or customer)
    location_text=re.sub(r'\b(?:interested|interest) in (?=(?:the |an? |these |those )?(?:'+PROPERTY+r'|available|sold|reserved|largest|biggest|smallest|it|them|this|that)\b)','',rest)
    location_text=re.sub(r'\bin (?:the |a |an )?(?:(?:area|layout|locality) of )?', 'in ',location_text)
    if not places and not specific and (property_query or people_query) and re.search(
            r'\b(?:in|located at)\s+(?!(?:my|this|that|square|sq|metres?|feet|acres?|m2|ft2|available|reserved|sold|these|those|it|order|total|size|area|terms)\b)[\w-]+',location_text):
        return reply('No matching recorded layout or locality. Check the name or give a site number.','unavailable')
    if not (bounds or places or group or sizes or aggregate or visits or no_links or
            (specific and (number or people_query or has(q,r'where|location|layout|area|size|how big'))) or
            (customer and (property_query or place_query) and (link or wants_active or status)) or
            (people_query and property_query and (ranking or status or link)) or
            (follow and (wants_active or people_query or ranking or status or has(q,'size|area|how big'))) or
            ('unsold' in status and property_query)):return
    if not (scoped or property_query or group):return
    if (places or bounds or number) and unresolved_conditions(rest):
        return clarify('I cannot verify every requested feature in the site records. Try a photo search for visible features or specify a recorded filter.')
    if not customer and not specific and has(rest,r'(?:did|does|has) \w+ \w+ (?:like|want|reject|prefer|shortlist)|(?:sites?|plots?|properties) (?:for|of) \w+ \w+'):
        return clarify('Please specify a full recorded client name or a layout.')
    if has(rest,'cheap|expensive|value|budget|worth|sales|paid|previously|history|contact|phone|email|notes|requirements|preferences|stage|income|tax|loan|dimensions|width|length|today|dates?|times?|days?|pending|complaints|road|reviews?|recently|purchased|bought|sold to|buyer of|who sold|who bought'):return
    if visits and has(q,'when|before|after|since|during|between|on|at|ago'):return
    if follow and not (specific or customer):
        if not previous and memory.filter_text!='inventory':return
        lookup={t['id']:t for t in sites}
        if any(k not in lookup or lookup[k].get('revision',0)!=memory.revisions.get(('sites',k)) for k in previous):
            return clarify('The previous sites changed. Run the search again to refresh the list.')
        rows=[lookup[k] for k in previous]
    else:rows=list(specific or sites)
    if places:rows=[t for t in rows if t['id'] in places[0][1]]
    if status:
        rows=[t for t in rows if (t.get('status')!='Sold' if status[0]=='unsold' else t.get('status')==STATUS[status[0]])]
    if bounds or ranking or aggregate:
        rows=[t for t in rows if (n:=recorded(t)) is not None and all(test(n) for test in bounds)]
    completed=defaultdict(set)
    if visits:
        for event in s.get('meetings',[]):
            if event.get('completed') and has(event.get('title','').casefold(),'visit|showing|viewing|walkthrough|tour'):
                completed[event.get('site')].add(event.get('client'))
    def associations(t):
        if visits:return completed[t['id']] & by_id.keys()
        if link:return {i for i,v in t.get('interests',{}).items() if v==link and i in by_id}
        if wants_active:return active(t) & by_id.keys()
        return set(t.get('interests',{})) & by_id.keys()
    if customer:rows=[t for t in rows if customer['id'] in associations(t)]
    if no_links:
        rows=[t for t in rows if not associations(t)]
    show_people=not no_links and not customer and (people_query or (wants_active and follow))
    if not no_links and not customer and not show_people and (visits or link or wants_active) and not interest_rank:
        rows=[t for t in rows if associations(t)]
    limit=re.search(r'\b(?:top|first|largest|biggest|smallest|show|list|find)\s+(\d+)\b|\b(\d+) (?:largest|biggest|smallest)\b',rest)
    top=int(limit[1] or limit[2]) if limit else None
    if top is not None and not 1<=top<=100:return clarify('Choose a result limit between 1 and 100.')
    if ranking or interest_rank:
        measure=(lambda t:len(active(t))) if interest_rank else recorded
        rows.sort(key=measure,reverse=not has(rest,'smallest|lowest|ascending'))
        rows=rows[:top or (len(rows) if has(rest,'sort') else 1)]
    elif top and not group:rows=rows[:top]
    if show_people and not interest_rank:
        keys=set().union(*(associations(t) for t in rows))
        clients=[k for k in by_id if k in keys]
        label='with completed site visits' if visits else 'with '+link+' links' if link else 'with active interest' if wants_active else 'linked to these sites'
        text=f'{len(clients)} client'+('' if len(clients)==1 else 's')+f' {label} across {len(rows)} site'+('.' if len(rows)==1 else 's.')
        if clients:text+=' '+', '.join(by_id[k]['name'] for k in clients[:8])+(' and more.' if len(clients)>8 else '.')
        return response(text,rows,clients)
    focus=[customer['id']] if customer else []
    if group:
        counts=Counter(t.get('name') or 'Unspecified' for t in rows)
        groups=counts.most_common(top or (1 if has(rest,'most|highest') else 8))
        if top or has(rest,'most|highest'):
            rows=[t for t in rows if t.get('name') in dict(groups)]
        text=f'{len(counts)} recorded locations. '+' · '.join(f'{name} ({n})' for name,n in groups)
        return response(text.strip(),rows,focus)
    if not rows:return response('0 recorded sites match those filters.',[],focus)
    factor,symbol=unit(next(iter(re.findall(r'\b('+SQ+r')\b',q)),None))
    def fmt(value):return f'{value/factor:,.2f} {symbol}'
    if aggregate:
        value=sum(recorded(t) for t in rows)
        mean=has(rest,'average|mean')
        return response(('Average' if mean else 'Total')+f' recorded area for {len(rows)} sites is '+fmt(value/len(rows) if mean else value)+'.',rows,focus)
    def item(t):
        area=recorded(t)
        details=[t['id'],t.get('status',''),fmt(area) if area else 'area unavailable']
        if len(rows)==1:details.extend([t.get('name',''),'Site '+str(t.get('number',''))])
        if customer:details.append(t.get('interests',{}).get(customer['id'],''))
        if interest_rank:details.append(f'{len(active(t))} interested clients')
        return ' · '.join(v for v in details if v)
    text=(customer['name']+' · ' if customer else '')+str(len(rows))+(' site. ' if len(rows)==1 else ' sites. ')
    return response(text+' / '.join(item(t) for t in rows[:4]),rows,focus)
