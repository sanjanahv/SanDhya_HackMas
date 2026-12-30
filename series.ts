// Series metadata is edited on the parent. Do not rewrite individual exceptions.
export async function seriesRequest(calendar:string,id:string,token:string,change?:{etag:string,summary:string,location:string},transport:typeof fetch=fetch){
 if(!calendar||!id||!token)throw Error('Reconnect Google Calendar.');
 const url='https://www.googleapis.com/calendar/v3/calendars/'+encodeURIComponent(calendar)+'/events/'+encodeURIComponent(id);
 const headers:Record<string,string>={Authorization:'Bearer '+token};
 if(change){
  if(!change.etag||!change.summary.trim())throw Error('Refresh the series and provide a title.');
  headers['If-Match']=change.etag;
  headers['Content-Type']='application/json';
 }
 const response=await transport(url,{method:change?'PATCH':'GET',headers,signal:AbortSignal.timeout(15000),
  body:change?JSON.stringify({summary:change.summary.trim(),location:change.location}):undefined});
 if(!response.ok)throw Error(response.status===412?'Series changed. Reload before editing.':'Series unavailable. Check permissions and refresh.');
 const result=await response.json();
 if(result.id!==id||!result.recurrence?.length||!result.etag)throw Error('Could not verify recurring series. Refresh Calendar.');
 return {summary:result.summary||'',location:result.location||'',etag:result.etag,rule:result.recurrence.join(' · '),organizer:!!result.organizer?.self};
}
