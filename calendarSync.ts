// Pure calendar transport: injectable fetch keeps retry tests entirely offline.
export function calendarId(event: any): string {
  return event.googleId || 'ff' + Array.from(new TextEncoder().encode(event.id))
    .map(byte => byte.toString(16).padStart(2, '0')).join('');
}

function addMinutes(value: string, minutes: number): string {
  if (/[zZ]|[+-]\d\d:\d\d$/.test(value)) return new Date(Date.parse(value) + minutes * 60000).toISOString();
  const parts = value.match(/^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)/);
  if (!parts) throw Error('Invalid meeting time');
  return new Date(Date.UTC(+parts[1], +parts[2]-1, +parts[3], +parts[4], +parts[5]+minutes))
    .toISOString().slice(0,19);
}

export function calendarPayload(event: any): any {
  const zone = event.timezone || 'Asia/Kolkata';
  const dates = event.allDay ? {
    start: { date: event.time.slice(0,10) },
    end: { date: event.end?.slice(0,10) || new Date(Date.parse(event.time.slice(0,10)+'T00:00:00Z') + 86400000).toISOString().slice(0,10) },
  } : {
    start: { dateTime: event.time, timeZone: zone },
    end: { dateTime: event.end || addMinutes(event.time,60), timeZone: zone },
  };
  return { summary: event.title + ' · ' + event.site, description: event.notes,location:event.location||'',
    ...(event.providerMinutes!=null&&event.providerMinutes!==''?{reminders:{useDefault:false,overrides:[{method:'popup',minutes:Number(event.providerMinutes)}]}}:{}),
    extendedProperties: { private: { flowClient: event.client, flowSite: event.site } }, ...dates };
}

export async function synchronizeEvent(event: any, remove: boolean, token: string, transport: typeof fetch = fetch) {
  const id = calendarId(event);
  const base = 'https://www.googleapis.com/calendar/v3/calendars/'+encodeURIComponent(event.calendarId||'primary')+'/events';
  const headers = { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' };
  // Provider preconditions protect changes made after the last explicit refresh.
  if(event.googleId){
    const current=await transport(base+'/'+encodeURIComponent(id),{headers,signal:AbortSignal.timeout(15000)});
    if(remove&&[404,410].includes(current.status))return {};
    if(!current.ok)throw Error('Remote event unavailable. Refresh and review before retrying.');
    const remote=await current.json();
    if(!event.updated||remote.updated!==event.updated)throw Error('Remote event changed. Refresh and resolve the calendar conflict before retrying.');
    if(remote.etag)headers['If-Match']=remote.etag;
  }
  const payload = calendarPayload(event);
  const update = () => transport(base+'/'+encodeURIComponent(id), {
    method: 'PATCH', headers, signal: AbortSignal.timeout(15000), body: JSON.stringify(payload),
  });
  let response = remove ? await transport(base+'/'+encodeURIComponent(id), {
    method: 'DELETE', headers, signal: AbortSignal.timeout(15000),
  }) : await update();
  if (remove && (response.ok || [404,410].includes(response.status))) return;
  if (!remove && response.status===404 && !event.googleId) {
    const created = await transport(base, { method: 'POST', headers, signal: AbortSignal.timeout(15000),
      body: JSON.stringify({id,...payload}) });
    response=created.status===409?await update():created;
    if (!response.ok)throw Error('Calendar sync is pending. Reconnect and retry.');
  } else if (!response.ok) {
    throw Error('Calendar sync is pending. Local changes are saved.');
  }
  if (!remove) event.googleId=id;
  return response.ok&&!remove&&typeof response.json==='function'?await response.json().catch(()=>({})):{};
}
