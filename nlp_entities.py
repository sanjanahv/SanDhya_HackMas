"""Local lexicon and database-bound identity resolution. No client alias table."""
from __future__ import annotations
from dataclasses import dataclass
from difflib import SequenceMatcher,get_close_matches
import re
import unicodedata

LEX={
'kn':{'ಸಭೆಗಳು':'meetings','ಇವೆ':'','ಗ್ರಾಹಕರು':'clients','ನಿವೇಶನಗಳು':'sites','ನಾಳೆ':'tomorrow','ನಿನ್ನೆ':'yesterday','ಇಂದು':'today','ನನ್ನ':'my','ಮುಂದಿನ':'next','ಮೀಟಿಂಗ್':'meeting',
      'ಸಭೆ':'meeting','ಜೊತೆ':'with','ಅವರ':'','ಪ್ರಾಪರ್ಟಿ':'property','ಸ್ಥಿತಿ':'status','ಯಾವಾಗ':'when',
      'ಏನು':'what','ಯಾರ':'who','ಇದೆ':'','ಎಷ್ಟು':'how many','ಲಭ್ಯ':'available','ಮಾರಾಟ':'sold',
      'jothe':'with','jote':'with','yavaga':'when','yaavaga':'when','nale':'tomorrow','naale':'tomorrow',
      'avara':'','eshtu':'how many','yeshtu':'how many','yavudu':'which','ide':'','enu':'what','aaytu':'','ninne':'yesterday'},
'hi':{'बैठकें':'meetings','बैठक':'meeting','बैठकों':'meetings','कौन':'which','सी':'','पूरी':'completed','पूर्ण':'completed','हुई':'','हुए':'','ग्राहक':'client','संपत्तियाँ':'properties','के':'','साथ':'with','मेरी':'my','मेरा':'my','अगली':'next','अगला':'next','मीटिंग':'meeting',
      'है':'','हैं':'','कब':'when','कितनी':'how many','कितने':'how many','प्रॉपर्टी':'properties','प्लॉट':'plots',
      'बिक':'sold','चुकी':'','स्थिति':'status','क्या':'what','आज':'today','कल':'kal','था':'past','थी':'past',
      'ke':'','ka':'','ki':'','saath':'with','sath':'with','meri':'my','mera':'my','agli':'next',
      'agla':'next','kab':'when','hai':'','hain':'','kitne':'how many','kitni':'how many','kya':'what','tha':'past','thi':'past','aaj':'today'}}
UNITS='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
NUMBERS={w:i for i,w in enumerate(UNITS)}
NUMBERS.update({w:i*10 for i,w in enumerate('zero ten twenty thirty forty fifty sixty seventy eighty ninety'.split())})
WORDS='property properties client clients confirmed meetings meeting sold plots plot available reserved rejected appointment schedule appointments'.split()

def fold(s):
    return ' '.join(re.sub(r"""[^\w\u0900-\u097f\u0c80-\u0cff]+"""," ",unicodedata.normalize('NFKC',s).casefold()).split())

def indic(s):
    # The two Indic blocks share consonant offsets. Convert to a loose phonetic key only.
    table=dict(zip(range(21,58),'k kh g gh ng ch ch j j ny t th d dh n t th d dh n n p ph b bh m y r r l l l v sh sh s h'.split()))
    vowels={5:'a',6:'a',7:'i',8:'i',9:'u',10:'u',14:'e',15:'e',16:'ai',18:'o',19:'o',20:'au',
            62:'a',63:'i',64:'i',65:'u',66:'u',70:'e',71:'e',72:'ai',74:'o',75:'o',76:'au'}
    return ''.join(table.get(ord(c)%128,vowels.get(ord(c)%128,'')) if '\u0900'<=c<='\u097f' or '\u0c80'<=c<='\u0cff' else c for c in s)

def phonetic(w):
    x=indic(w).replace('ph','f').replace('sh','s').replace('v','w').replace('ck','k')
    x=re.sub(r'([ktdgcb])h',r'\1',x)
    return re.sub(r'(.)\1+',r'\1',re.sub('[aeiou]','',x))

def normalize(raw, people, preferred='en'):
    q=unicodedata.normalize('NFKC',raw).casefold().replace('’',"'")
    q=re.sub(r"'s\b",'',q).replace("haven't","have not").replace("hasn't","has not").replace("don't","do not")
    q=re.sub(r"[,?!.;]+"," ",q)
    q=re.sub(r'^(?:(?:please|kindly) )?(?:(?:could|would|can) you (?:please )?)?(?:pull up|bring up|look up|fetch|retrieve|open|display) (?=.+ (?:status|profile|details|properties|plots|sites)$)','',q)
    words=q.split()
    protected={t for c in people for t in c['name'].lower().split()}
    lang='kn' if re.search('[\u0c80-\u0cff]',q) else 'hi' if re.search('[\u0900-\u097f]',q) else preferred
    out=[]
    for word in words:
        if word in protected:
            out.append(word)
            continue
        if word in {'um','umm','uh','erm'}:continue
        if word=='kal':lang='hi'
        for code,vocab in LEX.items():
            if word in vocab:
                lang=code
                word=vocab[word]
                break
        if len(word)>=5 and word.isascii() and word.isalpha() and word not in WORDS:
            guess=get_close_matches(word,WORDS,n=1,cutoff=.89)
            if guess and word not in {'scheduled','proper','meeting','clients','properties','confirmed','meetings','reservations','unconfirmed','unavailable','unreserved'}:
                # Only correct a single insertion, deletion or substitution.
                if len(guess[0])!=len(word) and (word in guess[0] or sum(m.size for m in SequenceMatcher(None,word,guess[0]).get_matching_blocks())==min(len(word),len(guess[0]))):
                    word=guess[0]
        word={'yday':'yesterday','tmrw':'tomorrow','clint':'client','meting':'meeting','propery':'property',
              'soled':'sold','plott':'plot','da':'the','confirmd':'confirmed','im':"i am"}.get(word,word)
        out.append(word)
    q=' '.join(' '.join(out).split())
    # Map plural domain nouns while preserving names and exact property identifiers.
    aliases={'leads':'clients','prospects':'clients','customers':'clients','listings':'properties','parcels':'properties','parcel':'property'}
    q=' '.join(aliases.get(w,w) if w not in protected else w for w in q.split())
    q=re.sub(r'\bon (?:the )?market\b','available',q)
    q=re.sub(r'\b(?:zero|0) (?:appointments|meetings)\b','no meetings',q)
    if lang!='en' and not any(t in LEX['kn'] or t in LEX['hi'] for t in words) and re.search(r'\b(show|what|when|which|how|who|list|find|give|compare|schedule|where)\b',q):
        lang='en'
    if re.search(r'\bkal\b',q):
        past=re.search(r'\b(past|completed|did|had|was|were)\b',q)
        future=re.search(r'\b(will|upcoming|next|schedule|tomorrow)\b',q) or any(t in words for t in ('hain','hai','हैं','है'))
        if past or future:q=re.sub(r'\bkal\b','yesterday' if past else 'tomorrow',q)
    def number(m):
        n=sum(NUMBERS[x] for x in m[1].split())
        return str(n)
    pattern='|'.join(NUMBERS)
    q=re.sub(r'\b('+'(?:'+'|'.join(k for k,v in NUMBERS.items() if v>=20)+r')(?: (?:'+'|'.join(UNITS[1:10])+r'))?)\b',number,q)
    q=re.sub(r'\b('+pattern+r')(?= (?:days?|hours?|weeks?|months?|meetings?|visits?|appointments?|clients?|properties|plots?|sites?|most|largest|smallest|am|pm)\b)',number,q)
    q=re.sub(r'\b(b ?d ?a) ((?:\d ){1,4}\d)\b',lambda m:'bda '+m[2].replace(' ',''),q)
    q=re.sub(r'\b(b ?d ?a) (\d{1,5})\b',lambda m:'bda-'+m[2].zfill(3),q)
    return q,lang

@dataclass
class Resolution:
    state:str
    matches:list
    value:str

def resolve(value,people):
    key=fold(value)
    if not key:return Resolution('missing',[],'')
    exact=[c for c in people if fold(c['name'])==key]
    partial=[c for c in people if ' '+key+' ' in ' '+fold(c['name'])+' ']
    hits=exact or partial
    if hits:return Resolution('ambiguous' if len(hits)>1 else 'exact',hits[:5],value)
    possible=[]
    for c in people:
        full=fold(c['name']).split()
        words=key.split()
        if len(words)>len(full):continue
        for i in range(len(full)-len(words)+1):
            parts=full[i:i+len(words)]
            same=[w==x for w,x in zip(words,parts)]
            ratios=[SequenceMatcher(None,w,x).ratio() for w,x in zip(words,parts)]
            sound=[len(phonetic(w))>=2 and phonetic(w)==phonetic(x) for w,x in zip(words,parts)]
            if all(s or r>=.83 or (p and r>=.58) or (p and not w.isascii())
                   for w,s,r,p in zip(words,same,ratios,sound)):
                literal=all(not w.isascii() and len(phonetic(w))>=3 and
                            re.sub('([ktdgcb])h',r'\1',indic(w))==re.sub('([ktdgcb])h',r'\1',x)
                            for w,x in zip(words,parts))
                supported=literal or (len(words)>1 and any(same) and min(ratios)>=.85 and all(sound))
                possible.append((supported,c))
                break
    if not possible:return Resolution('unknown',[],value)
    return Resolution('ambiguous' if len(possible)>1 else 'variation' if possible[0][0] else 'suggest',
                      [c for _,c in possible[:5]],value)

def name_slot(q):
    """Capture a complete name, never just a familiar fragment of an unknown person."""
    for pattern in (
        r'\b(?:named|called|by the name of|with the name) (.+)',
        r'\b(?:status|details|notes|phone|email|contact|stage|profile|information|info) (?:of|for) (?:(?:the|my) )?(?:(?:client|buyer|lead) )?(.+)',
        r'^(?:is|has|did|does) (.+?) (?:confirmed|rejected|interested|bought|buy|purchase|confirm|have a meeting)\b',
        r'\b(?:meetings?|appointments?|calls?|meet|visits?|met|events?)(?: \w+){0,2}? (?:with|for) (.+)',
        r'^(?:who is|who exactly is|check (?:client|buyer)|find (?:client|buyer)) (.+)$',
        r'^(?:(?:can|could|may) i (?:see|view|review)|show|give|list|find|open)(?: me)? (.+?) (?:properties|plots|sites|appointments|meetings|profile|status|details)$',
        r'\b(?:client|buyer) (.+?) (?:status|notes|details)$',
        r'\bwhat about (.+)$',
        r'\b(?:tell me about|look up|check on) (?:the )?(?:client )?(.+)$',
        r"^([\w\u0900-\u097f\u0c80-\u0cff' -]+?) (?:status|next meeting|details)$",
        r'^([\w\u0900-\u097f\u0c80-\u0cff\' -]+?) (?:property|plot|site) status\b',
        r'\b(?:find|show|open|lookup) (?:me )?(?:the )?(?:client|buyer) (.+)$'):
        match=re.search(pattern,q)
        if not match:continue
        candidate=re.split(r'\s+(?:today|tomorrow|yesterday|please|at|on|for|with|in|from|who|and|is|has|next|last|this|right now|currently|status|plot|site|meeting|appointment|to|after|before|property|scheduled)\b',match[1])[0].strip()
        explicit=bool(re.search(r'\b(named|called|by the name of|with the name)\b',q))
        if explicit:return candidate
        if candidate in ('associated','linked','interested','assigned'):return ''
        if re.search(r'\b(?:interested|allotted|responsible|assigned|associated|linked|scheduled|free|waiting|attending|matching|largest|smallest|more|largest|another|some|anyone|missing|unassigned|over|under|empty|near|with|without|only|reserved|not|rejected|each|pending|completed|cancelled|future|which|top|latest|recently|recorded|meetings|appointments|photos|pictures)\b',match[1]):return ''
        if re.search(r'\b(?:name|called|show|what|is|when|who|can|does|do|have|how|for|was|are|of|in|on|list|schedule|the|my|our|these|those|their|your|that|this|his|her|him|them|all|any|every|available|sold|confirmed|clients?|sites?|plots?|properties|property|meetings?|buyers?|leads?|upcoming|today|tomorrow|yesterday|next|last|previous|recent|first|second|third|most|bda|people|me|we)\b',candidate):return ''
        if not re.search(r'\d',candidate):return candidate
    return ''

def in_text(q,people):
    text=' '+fold(q)+' '
    hits=[c for c in people if ' '+fold(c['name'])+' ' in text]
    return sorted(hits,key=lambda c:text.index(' '+fold(c['name'])+' '))
