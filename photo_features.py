"""Observable features only. OCR never receives the generated listing footer."""
from __future__ import annotations
import datetime as dt
import io
import json
import os
from pathlib import Path
import re
import subprocess
import numpy as np
from PIL import Image

VERSION = "flow-regions-3.1"
ROOT = Path(__file__).resolve().parent
COLOURS = ("black", "gray", "white", "red", "orange", "yellow", "green", "blue", "purple", "pink", "brown")
# Pixel palette, not an object classifier. Exclude ambiguous or mixed boxes.
PALETTE = np.array([(24,24,24),(138,138,138),(236,236,236),(195,36,39),(220,107,30),
                    (226,199,46),(57,131,61),(47,97,184),(117,65,146),(222,126,164),(123,76,43)], dtype=float)
SCENES = {
    "surface": ("paved road","unpaved road","rocky terrain","muddy ground","red soil","grass","water body"),
    "vegetation": ("dense vegetation","sparse vegetation","coconut trees","bushes","open field"),
    "surroundings": ("construction site","unfinished building","apartments","independent house","fenced plot","empty plot"),
    "landmark": ("compound wall","gate","water tank","electric pole","transformer","shop signboard","streetlight",
                 "bus stop","intersection","scaffolding","excavator","sand pile","bricks","steel rods","foundation"),
}

def languages():
    return [x for x in ('eng','hin','kan') if x in os.getenv('FLOW_OCR_LANGS','eng').split(',')]

def ocr(image: Image.Image) -> dict:
    langs = languages()
    result = dict(engine="Tesseract.js 7", languages=langs, lines=[], status="disabled")
    if not langs:
        return result
    thumb = image.copy()
    thumb.thumbnail((1400, 1400))
    buf = io.BytesIO()
    thumb.save(buf, "PNG")
    try:
        env = {k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','PATH','TEMP','TMP','WINDIR'}}
        raw = subprocess.run(["node", str(ROOT/"ocr/read.cjs"), *langs], input=buf.getvalue(),
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=25, check=True, env=env)
        for row in json.loads(raw.stdout):
            text = " ".join(row["text"].split())[:160]
            box = row["bbox"]
            # Reject likely date/GPS overlays and footer branding before persisting or matching.
            if (row["confidence"] < 55 or len(text)<2 or
                re.search(r"flowfiles|gps|latitude|longitude|\d{1,4}[:/-]\d\d[:/-]\d{1,4}|\d{1,3}\.\d{4,}|\d\d?:\d\d",text,re.I)):
                continue
            result['lines'].append(dict(text=text, quality=round(row['confidence']),
                rect=[round(box[k]/dim,4) for k,dim in zip(('x0','y0','x1','y1'),thumb.size*2)]))
        result['status'] = "read"
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        result['status'] = "unavailable"
    return result

def colour(image, rect):
    x,y,u,v = rect
    dx,dy = (u-x)*.2,(v-y)*.2
    crop = image.crop((int((x+dx)*image.width),int((y+dy)*image.height),
                       int((u-dx)*image.width),int((v-dy)*image.height)))
    if min(crop.size)<4:
        return None
    px = np.asarray(crop.resize((25,25)),dtype=float).reshape(-1,3)
    ids = ((px[:,None]-PALETTE)**2).sum(2).argmin(1)
    counts = np.bincount(ids)
    return COLOURS[counts.argmax()] if counts.max()>len(px)/2 else None

def scene_hints(vector):
    """Contrast descriptors against a generic view. Always tentative, never detections."""
    from vision import embed
    generic = max(float(vector @ embed(x)) for x in
                  ('an outdoor scene','an indoor scene','a portrait','an animal','a document','food and drinks'))
    hints = []
    for group, terms in SCENES.items():
        scores = [(float(vector @ embed(term)),term) for term in terms]
        best, name = max(scores)
        if best > generic and best > float(np.mean([s for s,_ in scores])+np.std([s for s,_ in scores])):
            hints.append(dict(group=group, label=name, source='CLIP hypothesis', score=round(best,4)))
    return hints

def describe(im, vector, detections, progress=lambda _:None):
    objects = []
    for d in detections[:40]:
        x,y,w,h = d['box']
        rect = [max(0,x-w/2),max(0,y-h/2),min(1,x+w/2),min(1,y+h/2)]
        if rect[2]<=rect[0] or rect[3]<=rect[1]:
            continue
        side = 'left' if x<1/3 else 'right' if x>2/3 else 'centre'
        objects.append(dict(label=d['label'], side=side, rect=rect, colour=colour(im,rect),
                            source='DETR', modelScore=d['confidence']))
    objects.sort(key=lambda d:-d['modelScore'])
    return summarize(objects,vector,im,progress)

def summarize(objects,vector,im=None,progress=lambda _:None,previous_ocr=None):
    hints = scene_hints(np.asarray(vector))
    names = list(dict.fromkeys(d['label'] for d in objects))
    summary = 'Detected: '+', '.join(names)+'.' if names else 'No clear object detections.'
    details = []
    for d in objects[:8]:
        x,y,r,b=d['rect']
        band='upper' if y+b<.67 else 'lower' if y+b>1.33 else 'middle'
        details.append(f"{d['label'].capitalize()} in the {band} {d['side']} of the image" +
                       (f" with {d['colour']} central pixels" if d['colour'] else ''))
    if len(objects)>1:
        a,b=objects[:2]
        if a['rect'][2]<b['rect'][0] or b['rect'][2]<a['rect'][0]:
            left,right=sorted([a,b],key=lambda x:x['rect'][0])
            details.append(f"The {left['label']} lies left of the {right['label']} in the image")
    if hints:
        details.append("Possible scene features: "+', '.join(h['label'] for h in hints))
    progress('Reading visible text')
    return dict(version=VERSION, extracted=dt.datetime.now(dt.timezone.utc).isoformat(),
                summary=summary, detail=('. '.join(details)+'.') if details else summary, objects=objects, hints=hints,
                uncertainty="Colour samples include background. Depth, actions and absence are unverified.",
                ocr=previous_ocr if previous_ocr is not None else ocr(im))

def extract(im, progress=lambda _:None):
    import vision
    progress('Detecting objects')
    vec,tags,detections = vision.index_details(im)
    progress('Encoding scene and regions')
    regions = vision.regions(im)
    features = describe(im,vec,detections,progress)
    return vec,dict(objects=tags,detections=detections,indexVersion=vision.INDEX_VERSION,
                    regions=regions,features=features)
