"""Local, revision-specific derivatives. Never annotate source pixels in place."""
import hashlib
import io
import json
import os
import re
import tempfile
from PIL import Image, ImageOps, ImageDraw, ImageFont


def lines(m):
    g=m['geo']
    p=g.get('display')
    title=m.get('address') or m.get('area') or 'Location not supplied'
    if not p:label='Location unknown'
    elif p.get('verified'):label='Verified position'
    elif 'estimate' in p['source'].lower():label='Approximate listing location'
    else:label=p['source']+'  /  Unverified'
    info=[]
    for fix in (g.get('capture'),g.get('device'),g.get('manual') or p):
        if not fix or ('estimate' in fix['source'].lower() and not fix.get('verified')):continue
        row=f"{fix['source']}   {fix['lat']:.6f}, {fix['lon']:.6f}"
        if fix.get('accuracyM'):row+=f"   +/- {fix['accuracyM']:.1f} m"
        if row not in info:info.append(row)
    if not g.get('capture') and not (g.get('cameraAt') and g.get('device')):
        info.append('Original capture GPS unavailable')
    at=g.get('capturedAt')
    time=(at+' '+(g.get('offset') or '(zone unknown)')) if at else g.get('cameraAt') or 'Capture time unknown'
    return [label,str(title)[:115],*info,time.replace('T',' ')]


def render(im,m):
    im=ImageOps.exif_transpose(im).convert('RGB')
    im.thumbnail((2400,2400))
    w=max(760,im.width)
    step=int(w*.045)
    items=lines(m)
    out=Image.new('RGB',(w,im.height+step*(len(items)+1)), '#0b2233')
    out.paste(im,((w-im.width)//2,0))
    draw=ImageDraw.Draw(out)
    draw.rectangle((0,im.height,w,im.height+4),fill='#35d4b1')
    for i,row in enumerate(items):
        size=int(step*(.69 if i==0 else .53))
        while True:
            for f in ('C:/Windows/Fonts/segoeuib.ttf','DejaVuSans.ttf',None):
                try:
                    font=ImageFont.truetype(f,size) if f else ImageFont.load_default(size)
                    break
                except OSError:continue
            if draw.textlength(row,font=font)<w*.93 or size<=11:break
            size-=1
        draw.text((w*.032,im.height+step*(i+.65)),row,font=font,fill='#72f0cf' if i==0 else '#f0f6fb')
    return out


def export(root,m):
    key=m['id']
    if not re.fullmatch('[0-9a-f]{64}',key):raise ValueError('Invalid original identifier')
    folder=root/'geo-exports'
    folder.mkdir(exist_ok=True)
    token=hashlib.sha256(json.dumps(lines(m)).encode()).hexdigest()[:16]
    path=folder/f"{key}-v{m['geo']['revision']}-{token}.jpg"
    if not path.exists():
        raw=(root/key).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=key:raise ValueError('Original checksum mismatch')
        with Image.open(io.BytesIO(raw)) as im:
            out=render(im,m)
            with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:out.save(f,'JPEG',quality=93)
            os.replace(f.name,path)
    return path
