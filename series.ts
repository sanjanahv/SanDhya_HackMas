// Only change the parent and preserve explicit exceptions and additional dates.
export function recurrencePatch(original:string[],rule:string){
 const lines=original.filter(x=>x.startsWith('RRULE:'));
 if(lines.length!==1)throw Error('Use Google Calendar for series with multiple rules.');
 if(rule===lines[0])return {};
 if(!/^RRULE:FREQ=(DAILY|WEEKLY|MONTHLY|YEARLY)(;INTERVAL=[1-9]\d{0,2})?(;BYDAY=(MO|TU|WE|TH|FR|SA|SU)(,(MO|TU|WE|TH|FR|SA|SU))*)?(;COUNT=[1-9]\d{0,3}|;UNTIL=\d{8}(T\d{6}Z)?)?$/.test(rule))throw Error('Check the recurrence rule. Use Google Calendar for advanced options.');
 return {recurrence:original.map(x=>x===lines[0]?rule:x)};
}
export async function seriesRequest(calendar:string,id:string,token:string,change?:{etag:string,summary:string,location:string,original?:string[],rule?:string,start?:any,end?:any},transport:typeof fetch=fetch){
 if(!calendar||!id||!token)throw Error('Reconnect Google Calendar.');
 const url='https://www.googleapis.com/calendar/v3/calendars/'+encodeURIComponent(calendar)+'/events/'+encodeURIComponent(id);
 const headers:Record<string,string>={Authorization:'Bearer '+token};
 if(change){
  if(!change.etag||!change.summary.trim())throw Error('Refresh the series and provide a title.');
  headers['If-Match']=change.etag;
  headers['Content-Type']='application/json';
 }
 const changes:any=change?{summary:change.summary.trim(),location:change.location}:{};
 if(change?.original&&change.rule!==undefined)Object.assign(changes,recurrencePatch(change.original,change.rule));
 if(change?.start||change?.end){
  const {start,end}=change;
  const a=start?.dateTime||start?.date,b=end?.dateTime||end?.date;
  if(!a||!b||!!start.date!==!!end.date||!(Date.parse(a.slice(0,19)+'Z')<Date.parse(b.slice(0,19)+'Z'))||(!start.date&&(!start.timeZone||!end.timeZone)))throw Error('Choose a valid start and a later end in the series timezone.');
  Object.assign(changes,{start,end});
 }
 const response=await transport(url,{method:change?'PATCH':'GET',headers,signal:AbortSignal.timeout(15000),
  body:change?JSON.stringify(changes):undefined});
 if(!response.ok)throw Error(response.status===412?'Series changed. Reload before editing.':'Series unavailable. Check permissions and refresh.');
 const result=await response.json();
 if(result.id!==id||!result.recurrence?.length||!result.etag)throw Error('Could not verify recurring series. Refresh Calendar.');
 return {summary:result.summary||'',location:result.location||'',etag:result.etag,original:result.recurrence,rule:result.recurrence.find(x=>x.startsWith('RRULE:')),schedule:[result.start,result.end],organizer:!!result.organizer?.self};
}
