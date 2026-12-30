"""Listing-only footer for FlowFiles exports. Never modify camera metadata."""
from functools import lru_cache
import json,datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def demo_time(ref):
    seed=int(ref)
    return datetime.datetime(2026,12,1+seed%31,9)+datetime.timedelta(minutes=(seed//31)%541)

def project(lon,lat):
    return (round(130+(lon-77.61)*426),round(120-(lat-13.01)*438))

@lru_cache(maxsize=1)
def city():
    result=Image.new('RGB',(260,232),'#142f42')
    pen=ImageDraw.Draw(result)
    for x in range(0,260,26):pen.line((x,0,x,232),'#1d3849')
    for y in range(0,232,26):pen.line((0,y,260,y),'#1d3849')
    for ring in json.loads(Path('locator.json').read_text())['rings']:
        pen.polygon([project(*xy) for xy in ring],fill='#326465',outline='#508184')
    return result

def compose(im,m):
    w,h=im.size
    width=max(1100,w)
    # Fit the whole photograph without clipping the site or landmark.
    k=min(width/w,1100/h)
    photo=im.resize((round(k*w),round(k*h)),Image.Resampling.LANCZOS)
    h=0
    page=Image.new('RGB',(width,232),'#0b1b28')
    page.paste(city(),(0,h))
    d=ImageDraw.Draw(page)
    def label(x,y,text,size,color='#ffffff',bold=False):
        font=ImageFont.truetype('C:/Windows/Fonts/'+('segoeuib' if bold else 'segoeui')+'.ttf',size)
        d.text((x,h+y),text,font=font,fill=color)
    x,y=project(m['lon'],m['lat'])
    y+=h
    d.polygon([(x-10,y-15),(x+10,y-15),(x,y)],fill='#ff584b')
    d.ellipse((x-12,y-32,x+12,y-8),fill='#ff584b')
    d.ellipse((x-5,y-25,x+5,y-15),fill='white')
    label(10,207,'BBMP · DataMeet · CC BY 4.0',15)
    locality='Bengaluru Rural' if m['ref']=='87383869' else 'Bengaluru'
    label(284,9,locality+', Karnataka, India',31,bold=True)
    label(284,54,m['area'],24,'#d0e2ee')
    label(284,94,f"Lat {m['lat']:.6f}° N     Long {m['lon']:.6f}° E",24,bold=True)
    label(284,135,demo_time(m['ref']).strftime('%d/%m/%Y   %I:%M %p')+'  GMT +05:30   ·   Demo time',23)
    label(284,184,'Approximate listing location   ·   Magicbricks '+m['ref'],20,'#87e8d7',True)
    width=max(700,photo.width)
    footer=page.resize((width,round(width*232/page.width)),Image.Resampling.LANCZOS)
    card=Image.new('RGB',(width,photo.height+footer.height),'#0b1b28')
    card.paste(photo,((width-photo.width)//2,0))
    card.paste(footer,(0,photo.height))
    return card
