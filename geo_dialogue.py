"""Read-only spatial turns within the shared typed and voice session."""
import re
from collections import Counter
from difflib import SequenceMatcher
from geo_core import distance, valid
from geo_search import catalog, position, query, default_radius
from geo_routes import plan
from geo_roads import roads, key as road_key
from geo_areas import areas, destination
from nlp_reports import active, reply
from voice_queries import number, NUM

WORDS={
    'metro':['ಮೆಟ್ರೋ','मेट्रो'], 'near':['ಹತ್ತಿರ','पास','ಹತ್ರ','hatra','hatthira','paas','nazdeek'],
    'school':['ಶಾಲೆ','स्कूल'], 'hospital':['ಆಸ್ಪತ್ರೆ','अस्पताल'], 'available':['ಲಭ್ಯ','उपलब्ध','khali'],
    'plots':['ಸೈಟ್','ನಿವೇಶನ','प्लॉट','जमीन','zameen'], 'km':['ಕಿಲೋಮೀಟರ್','किलोमीटर','किमी','ಕಿ.ಮೀ'],
    'metres':['ಮೀಟರ್','मीटर'], 'one':['ಒಂದು','एक','ondhu','ondu','ek'], 'two':['ಎರಡು','दो','eradu','do'],
    'three':['ಮೂರು','तीन','mooru','teen'], 'within':['ಒಳಗೆ','अंदर','olage','andar'],
    'in':['alli','mein'], 'station':['ನಿಲ್ದಾಣ','स्टेशन']
}
CATEGORIES={
    'metro':'metro(?: station)?|subway','railway':'railway station|train station','bus_stop':'bus stop',
    'school':'school','hospital':'hospital','college':'college|university','clinic':'clinic',
    'supermarket':'supermarket','mall':'shopping (?:centre|center)|mall','fuel':'petrol (?:pump|station)|gas station',
    'park':'park','lake':'lake','road':'major road','highway':'highway','bank':'bank','restaurant':'restaurant',
    'public':'public facilit(?:y|ie)'
}
DIST=re.compile(r'\b(\d+(?:\.\d+)?|(?:'+NUM+r'|hundred|thousand)(?: (?:'+NUM+r'|hundred|thousand|point)){0,6})\s*(kilomet(?:er|re)s?|km[s]?|miles?|met(?:er|re)s?|m)\b')
PROPERTY=r'plots?|sites?|propert(?:y|ies)|lands?|parcels?|layout'
INTEREST=r'interested|linked clients?|associated|clients? for (?:this|that|it|the selected)'


def normalize(text):
    q=text.casefold().strip(' .?!।')
    q=re.sub(r'["“”‘’]|(?<!\w)\'|\'(?!\w)', '', q)
    q=re.sub(r'\bout (?=(?:available |reserved |sold )?(?:plots?|sites?|properties)\b)', 'our ', q)
    q=re.sub(r'\b(?:in and around|in the vicinity of|in proximity to|near to)\b','near',q)
    q=re.sub(r'\bvacant\b','available',q)
    for english,words in WORDS.items():
        for w in words:
            if w.isascii():q=re.sub(r'\b'+w+r'\b',english,q)
            else:q=q.replace(w,' '+english+' ')
    return ' '.join(q.split())


def metres(match):
    n,_,frac=match[1].partition(' point ')
    val=float(number(n)+('.'+number(frac) if frac else '') if n[0].isalpha() else n)
    unit=match[2]
    return val*(1000 if unit.startswith('k') else 1609.344 if unit.startswith('mi') else 1)


def label(d,miles=False):
    if miles:return f'{d/1609.344:.2f} mi'
    return f'{d/1000:.2f} km' if d>=1000 else f'{d:.1f} m'


def unavailable(text):
    return reply(text,'clarify',spatial=True)


def road_reference(q):
    """Resolve a named destination, keeping generic surface descriptions visual."""
    q=re.sub(r'(?:,\s*|\s+)(?:please|only|on (?:the )?map)$','',q)
    matches=list(re.finditer(r'\b(?:near(?:by)?|next to|close to|along|around|beside|on|from|of|to|by|at)\s+',q))
    if not matches:return ''
    tail=q[matches[-1].end():].strip()
    tail=re.sub(r'^(?:the|a|an)\s+','',tail)
    tail=re.split(r'\s+within\s+\d',tail)[0]
    if len(tail.split())<2:return ''
    if re.fullmatch(r'(?:(?:major|main|wide|narrow|paved|unpaved|mud|dirt|gravel|tar|busy|empty|concrete|asphalt|two lane|four lane) )+roads?',tail):
        return ''
    network=roads()
    road=network.resolve(tail) if network else None
    if road:return road
    if re.search(r'\s(?:road|street|avenue|highway|boulevard|flyover|expressway|lane)$',road_key(tail)):
        # A configured point landmark may still be available for this name.
        if tail not in catalog().names:
            raise ValueError('I can’t locate “'+tail+'” in the offline road map. Try another road name or select a point in Map tools.')
    return ''


def locality(q,sites):
    vocab={}
    for s in sites:
        name=s.get('name','').casefold()
        for v in [name,*name.split(','),name.split(' layout')[0],name.split(' township')[0],s.get('locality','')]:
            if v and len(v.strip())>2:vocab.setdefault(v.strip().casefold(),set()).add(s['id'])
    exact=[v for v in vocab if re.search(r'(?<!\w)'+re.escape(v)+r'(?!\w)',q)]
    if exact:
        options=[v for v in exact if not any(v!=o and v in o for o in exact)]
        if len(options)>1:raise ValueError('Choose one locality: '+', '.join(options[:4]))
        return options[0],vocab[options[0]]
    terms=set(re.findall(r'[a-z]{5,}',q))-{'properties','available','within','plots','sites','property','layout'}
    choices=[v for v in vocab if ' ' not in v and any(SequenceMatcher(None,v,t).ratio()>=.86 for t in terms)]
    if len(choices)>1:raise ValueError('Which spelling? '+', '.join(choices[:4]))
    return (choices[0],vocab[choices[0]]) if choices else ('',set())


def route(raw,s,m,ctx):
    try:return answer(normalize(raw),s,m,ctx)
    except ValueError as e:return unavailable(str(e))
    except (KeyError,TypeError,AttributeError,OverflowError,IndexError):return unavailable('Check the map selection and distance.')


def answer(q,s,m,ctx):
    def has(expr):return re.search(r'\b(?:'+expr+r')\b',q)
    if has('schedule|reschedule|book|delete|cancel|create|confirm|update|change|meetings?|appointments?|calendar|revenue|report'):return
    prior=m.geo
    mapctx=ctx.get('geo') or {}
    sites=s['sites']
    index={r['id']:r for r in sites}
    has_points=any(position(r) for r in sites)
    bounds=[]
    if has(PROPERTY) and has('near|nearby|within|around|next to|close to|nearest|closest|along'):
        from inventory_queries import size_filters, recorded
        q,bounds=size_filters(re.sub(r'(?<=\d),(?=\d{3}\b)','',q.replace('²','2').replace('sq.','sq')))
        q=' '.join(q.split())
    if has('lakh|crore|rupees?|inr|price|budget|sq ft|dimensions?|feet|facing'):return
    mentioned=re.findall(r'(?<!\w)[a-z]{2,12}-\d+[a-z0-9]*(?!\w)',q)
    if any(k not in {i.casefold() for i in index} for k in mentioned):return

    scope=has(PROPERTY)
    units=list(DIST.finditer(q))
    nearest=has('closest|nearest|nearer')
    nearby=has('near|nearby|around|within|away from|next to|close to')
    current=has('my (?:current )?(?:location|position)|from here|where i am')
    region=has('visible (?:map|area)|selected map area|drawn (?:area|region)|this area|viewport')
    compare=has('how far|distance|apart|compare (?:the )?locations?|how close')
    visit=has('plan (?:a )?(?:site )?visit|visit order|directions|route')
    interest=has(INTEREST)
    photos=has('photos?|photographs?|images?|pictures?')
    verified=has('verified (?:geographical |geographic )?(?:locations?|data|coordinates?|gps|pins?)')
    target=destination(q,DIST) if (scope or compare) and not (visit or current or region) else ''
    directory=areas() if target else None
    area=directory.find(target) if directory else None
    if not area and target and has('area|locality|neighbou?rhood') and has('and|with'):
        parts=re.split(r'\s+(?:and|with)\s+',target,maxsplit=1)
        if len(parts)>1 and directory and directory.find(re.sub(r'\s+(?:area|locality|neighbou?rhood)$','',parts[0])):
            return unavailable('Search around one area first, then narrow those plots by another condition.')
    road=road_reference('near '+target if target else q) if not area and (scope or compare) and not visit else ''
    if road:nearby=True
    client_list=scope and (nearby or nearest) and has('who|clients|customers|people') and not photos and not has('visited|shown|bought|sold to|own|owners?|legal|legally')
    if client_list:interest=False
    if nearby and not (road or area or units or nearest or current or region or compare or visit or verified or interest
                       or mentioned or has(r'on (?:the )?map|available|reserved|sold')
                       or any(has('(?:'+pattern+')s?') for pattern in CATEGORIES.values())):
        from visual_search import describes_scene
        if describes_scene(q):
            return
    follow=(prior or isinstance(mapctx.get('results'),list)) and has('another|only|them|ones|it|its|this|these|previous|those|why|exclude|available|which')
    if photos and verified and has('without|missing|unverified'):
        results=[dict(id=p['id'],score=None) for p in s['photos'] if not (p.get('geo',{}).get('display') or {}).get('verified')]
        return reply(f'{len(results)} photos without independently verified positions.','visual',photos=results,spatial=True)
    if not has_points:return
    if photos and not follow and not interest and not verified:return
    selected=mapctx.get('selected') or ctx.get('site')
    visual=ctx.get('photo') or (m.previous['photos'][0] if len(m.previous.get('photos',[]))==1 else None)
    if visual and interest and not follow and has('it|this|that|photo|plot|property'):
        pic=next((p for p in s['photos'] if p['id']==visual),{})
        choices=pic.get('sites',[])
        if len(choices)!=1:return unavailable('Choose one confirmed parcel link. A photograph alone cannot establish client interest.')
        selected=choices[0]
    if has('administrative boundary|ward boundaries|municipal boundary|district boundary'):return unavailable('No verified administrative boundaries loaded.')
    if not (units or nearest or current or region or compare or visit or verified or follow or
            scope and (nearby or has('in|layout|location|on map|on the map')) or (interest and selected)):return
    if not scope and not follow and not (nearest or current or compare or region or visit or verified or interest or units or has('only|these|ones')):return
    loc,local_ids=locality(q,sites) if scope and not road and not area else ('',set())
    if scope and target and not area and not road and not current and not has('away from'):
        from inventory_queries import place_index
        from nlp_entities import fold
        labels=tuple((t['id'],t.get('name') or '',t.get('locality') or '') for t in sites)
        exact=dict(place_index(labels)).get(fold(target))
        if exact:loc,local_ids=target,exact
        elif loc and has(r'area|locality|neighbou?rhood') and not has(r'in '+re.escape(loc)):
            return unavailable('I can’t verify that full area name. Please check the spelling or select a map point.')
    if loc and not any(position(index[k]) for k in local_ids) and not units:
        if nearby or nearest:return unavailable('The recorded locality has no usable property pins for a distance search.')
        return
    if len(re.findall(r'\b(?:available|reserved|sold)\b',q))>1 and has('or|and'):
        return unavailable('Choose a single availability filter for this spatial search.')
    if not (nearest or current or compare or visit or verified or region or units or nearby or follow or interest or has('on (?:the )?map')):
        if not loc:
            if has('which layout') and has('most'):
                counts=Counter(t['name'] for t in sites if not has('available') or t['status']=='Available')
                if not counts:return unavailable('No matching layouts.')
                return reply('Leading layouts · '+', '.join(f'{k} ({n})' for k,n in counts.most_common() if n==max(counts.values())),spatial=True)
            return
        if has('clients?|confirmed|rejected|and|or|larger|smaller|more|less|above|below|between|sq|feet|facing'):return
    known=[k for k in sorted(index,key=lambda k:q.find(k.casefold())) if re.search(r'(?<!\w)'+re.escape(k.casefold())+r'(?!\w)',q)]
    if ' or ' in q and (nearby or nearest):return unavailable('Please choose one geographic constraint or combine them with and.')
    mapped=mapctx.get('results')
    existing=[k for k in (mapped if isinstance(mapped,list) else prior.get('ids',m.previous.get('sites',[]))) if k in index]
    if any(k not in index for k in mapctx.get('selection',[])):return unavailable('Selection changed. Refresh the map.')
    focus=known[0] if known else selected if selected in index else prior.get('focus') or (existing[0] if len(existing)==1 else None)
    if has('previous') and prior.get('previous') and not compare:focus=prior['previous']
    anchor=position(index[focus]) if focus in index else None
    gps=valid(mapctx.get('current'))
    if current and not gps:return unavailable('Use My location in Map tools to grant a one-time fix, then ask again.')
    miles=bool(has('miles?') or (prior.get('miles') and not units))
    sequence=known or mapctx.get('selection') or prior.get('order') or existing
    if any(k not in index for k in sequence):return unavailable('Selection changed. Refresh the map.')
    if interest and not (follow or selected or known or nearby or units):return
    if (interest or photos) and not (scope and (nearby or units) and not photos):
        if not focus or focus not in index:return unavailable('Select a single property first.')
        if interest:
            people=[c for c in s['clients'] if c['id'] in active(index[focus])]
            return reply(f'{focus} · Active CRM interest · '+(', '.join(c['name'] for c in people) or 'None recorded'),
                         sites=[focus],clients=[c['id'] for c in people],spatial=True)
        results=[dict(id=p['id'],score=None) for p in s['photos'] if focus in p.get('sites',[])]
        verified_links=sum(1 for p in s['photos'] if focus in p.get('sites',[]) and p.get('geo',{}).get('links',{}).get(focus,{}).get('verified'))
        return reply(f'{focus} · {len(results)} confirmed photo links, {verified_links} independently verified.',
                     'visual',sites=[focus],photos=results,spatial=True)
    if has('why') and prior:
        return reply(prior.get('why','Select a spatial result first.'),sites=[focus] if focus else [],spatial=True)
    if visit:
        count=re.search(r'\b(?:first|these|those) ('+NUM+r')\b',q)
        if count:
            n=int(number(count[1]))
            if n>len(sequence):return unavailable('Select enough stops for this visit.')
            sequence=sequence[:n]
        if has('available'):sequence=[k for k in sequence if index[k]['status']=='Available']
        stops=[dict(**position(index[k]),id=k) for k in sequence if position(index[k])]
        if len(stops)!=len(sequence):return unavailable('A stop has no coordinates.')
        if current:stops.insert(0,gps)
        if not 2<=len(stops)<=25:return unavailable('Choose two to 25 stops in Map tools. No event was created.')
        trip=plan(stops,True)
        ids=[p['id'] for p in trip['stops'] if 'id' in p]
        return reply('Suggested geographic order · '+' → '.join(ids)+' · '+label(trip['metres'],miles)+
                     ' straight-line. Heuristic only, no calendar change.',sites=ids,geographic=dict(route=trip,ids=ids),spatial=True)
    cats=sorted((hit.start(),key) for key,pattern in CATEGORIES.items() if (hit:=has('(?:'+pattern+')s?')))
    places=catalog()
    named=area
    if area:
        if has('away from'):return unavailable('Specify a radius around the area to search nearby plots.')
        cats=[]
    elif road:
        cats=[]
        if compare:
            if not anchor:return unavailable('Select a property as a reference first.')
            network=roads()
            d,pt=network.nearest(anchor,road,network.segments(road))
            return reply(f'{focus} is about {label(d,miles)} straight-line from the nearest mapped segment of {road}. '
                         'Recorded pin and road positions are approximate. © OpenStreetMap contributors.',
                         sites=[focus],spatial=True,geographic=dict(ids=[focus],places=[pt]))
    elif not loc and (nearby or nearest or compare or units):
        tail=target or re.split(r'\b(?:near|to|from|of|around)\s+',q)[-1].strip()
        tail=re.sub(r'^(?:the|an?|both) ','',tail)
        matches=places.names.get(tail,[])
        if len(matches)>1:return unavailable('Multiple landmarks share that name. Select a specific point using local search.')
        if not matches and not units and not cats and has('trees?|gates?|scooters?|walls?|cars?|houses?|buildings?|vegetation|fences?|(?:paved|unpaved|mud|wide|narrow|dirt|gravel|concrete|tar) roads?'):return
        if matches:named=matches[0];cats=[]
        elif target and not cats and not current and not known and not has('this|previous|another|it|selected|that|nearby|them|ones|here'):
            suggestions=directory.suggest(target) if directory else []
            if suggestions:return unavailable('Please confirm the area name. Possible matches include '+', '.join(suggestions)+'.')
            return unavailable('I couldn’t locate “'+target+'” in the offline map. Try a nearby locality or select a point in Map tools.')
        elif cats and re.match(r'^[a-z]+ ',tail) and not has('both|and|but') and tail.endswith(cats[-1][1]) and not re.match('(?:metro|railway|bus|train|gas|petrol|major|shopping|public) ',tail):
            return unavailable('Named landmark unresolved. Choose a point in Map tools.')
    if (compare or (cats and not scope and not has('ones|only|which|these|properties'))) and not visit:
        if len(sequence)==2 and (not anchor or compare and not current and not cats and not named and focus not in sequence):
            focus=sequence[0];anchor=position(index[focus])
        if not anchor:return unavailable('Select a property as a reference first.')
        if cats:
            rows=[p for p in places.nearby(anchor) if p['category'] in {c for _,c in cats}]
            if units:rows=[r for r in rows if r['metres']<=metres(units[0])]
            if not rows:return unavailable('No matching amenities in local coverage. Others may exist.')
            return reply('Nearest mapped · '+', '.join(p['name']+' '+label(p['metres'],miles) for p in rows)+
                         ' straight-line · © OpenStreetMap contributors. Coverage incomplete.',sites=[focus],spatial=True,
                         geographic=dict(ids=[focus],places=rows))
        other=prior.get('previous') if has('previous') else next((k for k in sequence if k!=focus),None)
        dest=gps if current else named or (position(index[other]) if other in index else None)
        if not dest or (not current and not named and other==focus):return unavailable('Choose two different properties or a destination.')
        return reply(f'{focus} to '+('your device' if current else named['name'] if named else other)+' · '+
                     label(distance(anchor,dest),miles)+' straight-line between recorded points. Road distance unavailable.',
                     sites=[focus] if current or named else [focus,other],spatial=True,
                     geographic=dict(ids=[focus] if current or named else [focus,other],route=plan([anchor,dest])))
    filters={}
    restrict=has('only|ones|which is|which of|them|exclude|those|these') and not loc
    if restrict and (existing or 'ids' in prior or isinstance(mapped,list)):filters['ids']=existing
    if restrict:
        for field in ('status','interest','excludeSold','client','verified','minArea'):
            if prior.get('filters',{}).get(field):filters[field]=prior['filters'][field]
    if loc:
        if not cats and (nearest or units or nearby) and not current and not has('in '+re.escape(loc)):
            local=[position(index[k]) for k in local_ids if position(index[k])]
            if not local:return unavailable('The locality has no usable pins.')
            named=dict(lat=sum(p['lat'] for p in local)/len(local),lon=sum(p['lon'] for p in local)/len(local))
        else:filters['ids']=list(local_ids)
    if has('available'):filters['status']='Available'
    elif has('reserved'):filters['status']='Reserved'
    elif has('sold'):filters.update(dict(excludeSold=True) if has('exclude|without|except|not') else dict(status='Sold'))
    if has('confirmed'):filters['interest']='Confirmed'
    if has('continue meeting|active interest'):filters['interest']='Continue meeting'
    if has('rejected'):filters['interest']='Rejected'
    if interest and (nearby or units):
        names=[c for c in s['clients'] if c.get('name') and re.search(r'(?<!\w)'+re.escape(c['name'].casefold())+r'(?!\w)',q)]
        if len(names)!=1:return unavailable('Give one full CRM client name to filter by interest.')
        filters['client']=names[0]['id']
    if verified:filters['verified']=True
    if region:
        if has('visible|viewport') and mapctx.get('viewport'):filters['region']=mapctx['viewport']
        elif mapctx.get('region'):filters['region']=mapctx['region']
        elif mapctx.get('circle'):filters['conditions']=[mapctx['circle']]
        elif mapctx.get('viewport') and not has('selected|drawn'):filters['region']=mapctx['viewport']
        else:return unavailable('Use Search this area or draw a region first.')
        for field in ('status','interest','verified','minArea','ids'):
            if field in (mapctx.get('filters') or {}) and field not in filters:filters[field]=mapctx['filters'][field]
        if not cats and mapctx.get('filters',{}).get('conditions'):
            filters.setdefault('conditions',[]).extend(mapctx['filters']['conditions'])
    conditions=filters.setdefault('conditions',[])
    if bounds:
        scope_ids=set(filters.get('ids',index))
        filters['ids']=[k for k in index if k in scope_ids and (n:=recorded(index[k])) is not None
                        and all(test(n) for test in bounds)]
    near=None if nearest and not units else metres(units[0]) if units else default_radius()
    if road:
        if current or has('away from'):
            return unavailable('Choose a road search or a device location search and specify the radius.')
        conditions.append(dict(road=road,**({'radius':near} if near is not None else {})))
    elif cats:
        if current:
            conditions.append(dict(point=gps,origin='device',radius=near or default_radius()))
        for start,category in cats:
            before=[u for u in units if u.start()<start]
            r=metres(before[-1]) if before else near
            conditions.append(dict(category=category,away=bool(re.search(r'away from [^,]*$',q[:start])),
                                   **({'radius':r} if r is not None else {})))
    elif (units or nearest or nearby or current) and not region:
        origin={}
        if current or named:
            pt=gps if current else named
            if current:origin['origin']='device'
        elif has('this|previous|another|it|selected|that|nearby') or known:
            pt=anchor
            filters['exclude']=focus
            origin['site']=focus
        elif units and prior.get('conditions') and has('only|exclude|ones|them'):
            for old in prior['conditions']:
                c=dict(old,radius=near)
                if c.get('site'):
                    ref=index.get(c['site'])
                    if not ref or not position(ref):return unavailable('The reference property has no current position.')
                    c['point']=position(ref)
                    filters['exclude']=c['site']
                if c.get('origin')=='device':
                    if not gps:return unavailable('Use My location for a fresh one-time fix.')
                    c['point']=gps
                conditions.append(c)
            pt=None
        else:pt=None
        if pt:conditions.append(dict(point=pt,**origin,**({'radius':near} if near is not None else {})))
        if not conditions:return unavailable('Unknown landmark or missing reference. Choose a named place or a map point.')
    if not (loc or conditions or filters.get('region') or verified or restrict or has('on (?:the )?map')):return
    rows=query(sites,filters,places)
    fallback=False
    if (road or area) and not rows and not units and not nearest and not region and not client_list and not has('only|count|how many'):
        # Only offer an alternative when the radius was implicit. Never drop a user filter.
        conditions[-1].pop('radius',None)
        rows=query(sites,filters,places)[:1]
        fallback=bool(rows)
        if not fallback:conditions[-1]['radius']=near
    count=re.search(r'\b(?:which|top|closest|nearest|first) ('+NUM+r')\b',q)
    if area and not count:
        count=re.search(r'\b('+NUM+r') (?:nearest |closest )?(?:available |reserved |sold )?(?:plots|sites|properties|parcels)\b',q)
    if nearest or has('another'):rows=rows[:int(number(count[1])) if count else 1]
    elif area and count:rows=rows[:int(number(count[1]))]
    elif (road or area) and has('(?:an?|one) (?:available |reserved |sold )?(?:plot|site|property|parcel)'):rows=rows[:1]
    ids=[r['id'] for r in rows]
    detail=', '.join(d['place'].get('name','reference')+' '+label(d['metres'],miles) for d in rows[0]['distances']) if rows else ''
    info=' · '.join(filter(None,[loc,filters.get('status'),*(str(c.get('category','point'))+
             (' beyond ' if c.get('away') else ' within ')+label(c['radius'],miles) if 'radius' in c else c.get('category','nearest') for c in conditions)]))
    why=f'{len(ids)} matching properties · '+info
    if ids:why+=' · '+ids[0]+(' · '+detail if detail else '')
    if conditions:why+=' · Straight-line from recorded pins.'+(' Locality uses mean CRM position.' if loc else '')
    if cats or named and not loc:why+=' © OpenStreetMap contributors. Partial coverage.'
    if road or area:
        reference=road or area['name']
        limit=' within '+label(near,miles) if near is not None else ''
        if rows:
            d=label(rows[0]['distances'][-1]['metres'],miles)
            why=(f'No matching plot{limit} of {reference}. The closest alternative is ' if fallback else
                 f'Found {len(rows)} plots{limit} of {reference}. The closest is ' if len(rows)>1 else
                 f'The closest matching plot to {reference} is ')
            why+=f'{ids[0]} ({index[ids[0]]["status"]}), about {d} away in a straight line.'
        else:why=f'No matching recorded plots{limit} of {reference}.' if limit else f'No matching plots near {reference}.'
        why+=(' Estimated from the mapped '+area['category']+' point.' if area else ' Estimated from mapped road segments.')
        why+=' © OpenStreetMap contributors.'
    if verified:why+=' Independently verified pins only.'
    elif any(not (index[k].get('geo',{}).get('pin') or {}).get('verified') for k in ids):why+=' Includes unverified pins.'
    extra={}
    if client_list:
        stage=filters.get('interest')
        linked={cid for k in ids for cid,value in index[k].get('interests',{}).items()
                if (value==stage if stage else cid in active(index[k]))}
        people=[c for c in s['clients'] if c['id'] in linked]
        extra['clients']=[c['id'] for c in people]
        why+=f' {len(people)} clients with '+(stage+' links.' if stage else 'active interest.')
        if people:why+=' '+', '.join(c['name'] for c in people[:6])+(' and more.' if len(people)>6 else '.')
    new=ids[0] if ids else None
    order=(prior.get('order') or existing) if (nearest or has('another')) and existing else ids
    keep={k:v for k,v in filters.items() if k in ('status','verified','client','interest','minArea','excludeSold')}
    prior_conditions=[{k:v for k,v in c.items() if k!='point' or not (c.get('site') or c.get('origin')=='device')} for c in conditions]
    m.geo=dict(ids=ids,focus=new,order=order,miles=miles,why=why,conditions=prior_conditions,filters=keep,
               previous=focus if focus and focus!=new else next((k for k in order if k!=new),None))
    return reply(why,sites=ids,spatial=True,geographic=dict(ids=ids,results=rows[:100],conditions=conditions,filters=filters),**extra)
