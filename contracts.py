"""Mutation validation shared by HTTP and direct callers."""
import datetime as dt
from typing import Literal
from pydantic import BaseModel, ValidationError,Field
from fastapi import HTTPException

class ChangeRequest(BaseModel):
    kind: Literal['clients','sites','meetings']
    row: dict
    delete: bool = False
    complete: Literal['','Continue meeting','Confirmed','Rejected'] = ''
    reassign: bool = False
    sync: bool = False
    conflictReviewed: bool = False
    syncCalendar:str=Field(default='primary',min_length=1,max_length=500)
    class Config:
        extra='forbid'

FIELDS={
 'clients':set('id name phone email notes site stage demo revision'.split()),
 'sites':set('id name number area record polygon lat lon status client interests soldAt revision'.split()),
 'meetings':set('id title time end timezone allDay client site notes location nextSteps followUp providerMinutes completed outcome googleId calendarId recurringEventId external origin link updated demo choosing revision syncStatus remoteStatus'.split()),
}

def validate_change(body,s):
    try:
        ChangeRequest(**body)
    except (ValidationError,TypeError):
        raise HTTPException(422,'Invalid change request')
    kind=body['kind'];row=body['row']
    if not isinstance(row,dict):raise HTTPException(422,'Record must be an object')
    for flag in ('delete','reassign','sync','conflictReviewed'):
        if flag in body and type(body[flag]) is not bool:raise HTTPException(422,'Invalid change flag')
    if set(row)-FIELDS[kind]:raise HTTPException(422,'Unknown record fields')
    if not isinstance(row.get('id'),str) or not 1<=len(row['id'])<=128:raise HTTPException(422,'Invalid record ID')
    for key,val in row.items():
        if isinstance(val,str) and len(val)>(4000 if key=='notes' else 500):raise HTTPException(422,'Record field too long')
        if key in ('id','name','phone','email','notes','site','title','time','end','timezone','client','googleId') and val is not None and not isinstance(val,str):raise HTTPException(422,'Invalid record field type')
    if 'revision' in row and (type(row['revision']) is not int or row['revision']<0):raise HTTPException(422,'Invalid revision')
    old=next((x for x in s[kind] if x['id']==row['id']),None)
    if old:
        if row.get('revision')!=old.get('revision',0):raise HTTPException(409,'This record changed. Refresh and review your edits before saving.')
    elif kind=='sites' or body.get('delete'):raise HTTPException(404,'Record not found')
    merged={**(old or {}),**row}
    if old:
        protected={'clients':{'demo'},'sites':{'name','number','area','record','polygon','lat','lon','soldAt'},'meetings':{'completed','outcome','googleId','calendarId','recurringEventId','external','origin','link','updated','demo','syncStatus','remoteStatus'}}[kind]
        if any(k in row and row[k]!=old.get(k) for k in protected):raise HTTPException(422,'Read-only record field')
    elif kind=='meetings' and any(row.get(k) for k in ('completed','outcome','googleId','calendarId','recurringEventId','external','syncStatus','remoteStatus','updated')):raise HTTPException(422,'Meeting outcomes and remote IDs are assigned by the server')
    clients={c['id'] for c in s['clients']};sites={t['id'] for t in s['sites']}
    if kind=='clients':
        if not isinstance(merged.get('name'),str) or not merged['name'].strip():raise HTTPException(422,'Enter a client name')
        if merged.get('site') and merged['site'] not in sites:raise HTTPException(422,'Unknown site')
        if any(merged.get(k) is not None and not isinstance(merged.get(k),str) for k in ('phone','email','notes')):raise HTTPException(422,'Invalid contact field')
    if kind=='sites':
        if merged.get('status') not in ('Available','Reserved','Sold'):raise HTTPException(422,'Invalid status')
        if merged.get('client') and merged['client'] not in clients:raise HTTPException(422,'Unknown client')
        links=merged.get('interests',{})
        if not isinstance(links,dict) or any(k not in clients or v not in ('Confirmed','Continue meeting','Rejected','Enquiry','Closed') for k,v in links.items()):raise HTTPException(422,'Invalid client interest')
    if kind=='meetings':
        try:
            if merged.get('followUp'):dt.date.fromisoformat(merged['followUp'])
            if merged.get('providerMinutes') not in (None,'') and not 0<=int(merged['providerMinutes'])<=40320:raise ValueError()
            if any(k in merged and not isinstance(merged[k],str) for k in ('nextSteps','location')):raise ValueError()
        except (TypeError,ValueError):raise HTTPException(422,'Invalid meeting details')
        if merged.get('client') not in clients or merged.get('site') not in sites:raise HTTPException(422,'Choose an existing client and site')
        if not isinstance(merged.get('title'),str) or not merged['title'].strip():raise HTTPException(422,'Enter a meeting title')
        try:
            start=dt.datetime.fromisoformat(merged['time'])
            if 'T' not in merged['time']:raise ValueError()
            if merged.get('end') and dt.datetime.fromisoformat(merged['end'])<=start:raise ValueError()
        except (TypeError,ValueError,KeyError):raise HTTPException(422,'Invalid meeting date or duration')
    return old,merged
