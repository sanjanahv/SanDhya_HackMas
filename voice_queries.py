"""Spoken forms enter the same dialogue engine as typed queries."""
from __future__ import annotations

import re
from nlp_entities import NUMBERS, phonetic
from nlp_reports import reply

DIGITS = {**NUMBERS, 'oh':0}
NUM = r'(?:' + '|'.join(DIGITS) + r'|\d+)'
SCALE = {'hundred':100, 'thousand':1000, 'lakh':100000, 'crore':10000000}


def number(text):
    words = text.split()
    if all(w.isdigit() or w in DIGITS and DIGITS[w] < 10 for w in words):
        return ''.join(w if w.isdigit() else str(DIGITS[w]) for w in words)
    total = group = 0
    for word in words:
        if word in SCALE:
            group = (group or 1) * SCALE[word]
            if word != 'hundred':
                total += group
                group = 0
        else:
            group += int(word) if word.isdigit() else DIGITS[word]
    return str(total + group)


def normalize_voice(raw, state):
    q = re.sub(r'\s+', ' ', raw.strip().casefold()).strip('.,?! ')
    q = re.sub(r'^(?:wait|actually|hang on|sorry)[, ]+', '', q)
    q = re.sub(r'\s+instead$', '', q)
    q = re.sub(r'\b(?:the )?day before yesterday\b','2 days ago',q)
    q = re.sub(r'\b(quarter|half)\s+(past|to)\s+(\d{1,2})(?=[ap]m\b)',r'\1 \2 \3 ',q)
    q = re.sub(r'\b('+NUM+r') point ((?:(?:'+NUM+r') )*(?:'+NUM+r'))(?= (?:lakh|crore|metres?|meters?))',
               lambda m:number(m[1])+'.'+number(m[2]),q)
    q = re.sub(r'\b(\d+)\s*[x×]\s*(\d+)\b',r'\1 by \2',q)
    q = re.sub(r'\b(?:b[. -]*d[. -]*a)\b[.]?', 'bda', q)
    q = re.sub(r'(?<=\w)-(?=[a-z]+\b)', lambda m:' ' if q[m.end():].split()[0] in DIGITS else '-', q)
    q = re.sub(r'\b([ap])\s*\.?\s*m\.?\b', r'\1m', q)
    vocabulary = {}
    for site in state['sites']:
        key = re.fullmatch(r'([A-Za-z]+)-(\d+)',site['id'])
        if key:
            vocabulary.setdefault((key[1].lower(),int(key[2])), []).append(site['id'])
    prefixes = set(p for p,n in vocabulary) | {'bda'}
    for prefix in prefixes:
        if len(prefix)>1:
            q=re.sub(r'\b'+r'[ .-]+'.join(prefix)+r'\b',prefix,q)
    q = re.sub(r'\b('+'|'.join(sorted(prefixes))+r')(?=\d)',r'\1 ',q)
    def identifier(m):
        label, digits = m[1], number(m[2])
        if label in ('site','plot','parcel'):
            matches=[s['id'] for s in state['sites'] if str(s.get('number',''))==digits]
            if len(matches)>1:raise ValueError('Ambiguous site number')
            if matches:return matches[0]
        if label not in prefixes:
            return label+' '+digits
        found = vocabulary.get((label,int(digits)),[])
        if len(found)>1:
            raise ValueError('Ambiguous property number')
        return found[0] if found else label.upper()+'-'+digits

    q = re.sub(r'\b('+'|'.join(sorted(prefixes))+r'|site|plot|parcel|photo|image) (?:number |no )?'
               r'('+NUM+r'(?: '+NUM+r'){0,6})\b(?! (?:by|square|hundred|thousand|lakh|crore|pm|am))',identifier,q)
    q = re.sub(r'\b(quarter|half) (past|to) ('+NUM+r')\b',
               lambda m: str((int(number(m[3]))-(m[2]=='to')-1)%12+1)+
               (':30' if m[1]=='half' else ':45' if m[2]=='to' else ':15'),q)
    q = re.sub(r'\b('+NUM+r') (fifteen|thirty|forty five|forty-five|[0-5]\d)(?= (?:am|pm|tomorrow|today|on)\b|$)',
               lambda m:number(m[1])+':'+number(m[2].replace('-',' ')),q)
    q = re.sub(r'\b('+NUM+r')(?=\s*(?:am|pm)\b)',lambda m:number(m[1]),q)
    q = re.sub(r'\b(\d{1,2})(?::(\d\d))?\s*(am|pm)\b',r'\g<1>:\g<2> \3',q)
    q = re.sub(r': (am|pm)\b',r':00 \1',q)
    q = re.sub(r'\b('+NUM+r') by ('+NUM+r')\b',lambda m:number(m[1])+' by '+number(m[2]),q)
    q = re.sub(r'\b('+NUM+r'(?: (?:hundred|thousand|'+NUM+r')){0,4})(?= (?:square|sq |lakh|crore))',
               lambda m:number(m[1]),q)
    return q


def constraints(q, state):
    """Specialized read-only constraints. Never imply valuations or dimensions from a photo."""
    if re.search(r'\b(?:lakh|crore|rupees?|inr)\b|₹',q):
        return reply('Recorded price data is unavailable. I cannot apply that budget.','unavailable')
    if re.search(r'\b\d+\s*(?:by|x|×)\s*\d+\b|\b(?:square|sq) (?:feet|ft|foot)\b',q):
        return reply('Exact dimensions and square-foot records are unavailable. Check the recorded area in square metres.','unavailable')
    if re.search(r'\b(?:at|to|from) (?:[1-9]|1[0-2]):\d\d\b(?!\s*(?:am|pm))',q) and not re.search(r'\b(?:change|edit) it to\b',q):
        return reply('Is that AM or PM? Please include it with the time.','clarify')
    loc = re.fullmatch(r'(?:show|find|list)(?: me)?(?: all)?(?: the)?(?: (available|reserved|sold))? (?:plots?|properties|sites?|property) (?:in|near|around) (.+)',q)
    if loc:
        key = loc[2].casefold()
        places = {part.strip().casefold() for t in state['sites'] for part in t['name'].split(',')}
        if not any(key in part for part in places):
            similar = [part for part in places if len(key)>4 and phonetic(key)==phonetic(part)]
            if similar:
                return reply('Please confirm the recorded location.','clarify',
                             choices=[q[:loc.start(2)]+p for p in sorted(similar)[:4]])
            if re.search(r'\b(?:trees?|gate|scooter|walls?|road|car|house|building|photos?|landmark|vegetation|fence)\b',key):
                return None
            return reply('No matching recorded layout. Check the spelling or location.','unavailable')
        hits = [t['id'] for t in state['sites'] if key in t['name'].casefold()
                and (not loc[1] or t['status'].lower()==loc[1])]
        return reply(f'{len(hits)} results by recorded layout. Distance is unverified.',sites=hits)
    return None
