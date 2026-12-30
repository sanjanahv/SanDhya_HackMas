import { test } from 'node:test';
import assert from 'node:assert/strict';
import { calendarId, calendarPayload, synchronizeEvent } from '../calendarSync.ts';

const event = () => ({ id: 'test-visit', title: 'Review', site: 'BDA-084', client: 'fixture', time: '2027-01-03T12:00', end: '2027-01-03T13:30', notes: '' });
test('stable valid remote ID and explicit duration', () => {
  assert.match(calendarId(event()), /^[0-9a-v]{5,1024}$/);
  assert.equal(calendarId(event()), calendarId(event()));
  assert.equal(calendarPayload(event()).end.dateTime, '2027-01-03T13:30');
  assert.equal(calendarPayload(event()).start.timeZone,'Asia/Kolkata');
});
test('unknown create response can be retried without a second remote ID', async () => {
  const calls=[]; const statuses=[404,409,200]; const item=event();
  await synchronizeEvent(item,false,'test-token',async (url,options) => {
    calls.push([url,options]); const status=statuses.shift(); return {ok:status<300,status};
  });
  assert.deepEqual(calls.map(c=>c[1].method),['PATCH','POST','PATCH']);
  assert.equal(JSON.parse(calls[1][1].body).id,calendarId(event()));
  assert.equal(item.googleId,calendarId(event()));
});
test('remote failures stay failures and preserve original event', async () => {
  const item=event();
  await assert.rejects(synchronizeEvent(item,false,'test-token',async ()=>({ok:false,status:503})),/pending/);
  assert.equal(item.googleId,undefined);
});
test('retry does not recreate a deleted known remote event', async () => {
  let calls=0;
  await assert.rejects(synchronizeEvent({...event(),googleId:'knownremote'},false,'test-token',async ()=>{calls++;return {ok:false,status:404};}));
  assert.equal(calls,1);
});
test('all-day end is exclusive and deletion of absent event is idempotent', async () => {
  const payload=calendarPayload({...event(),allDay:true,end:null,time:'2027-01-03T00:00'});
  assert.deepEqual(payload.start,{date:'2027-01-03'});
  assert.deepEqual(payload.end,{date:'2027-01-04'});
  await synchronizeEvent(event(),true,'test-token',async ()=>({ok:false,status:410}));
});

import {normalizeEvents} from '../calendarRead.ts';
test('provider revision mismatch blocks writes',async()=>{
 const calls=[];
 await assert.rejects(synchronizeEvent({...event(),googleId:'abc',updated:'old'},false,'test',async(url,o)=>{calls.push(o.method);return {ok:true,json:async()=>({updated:'new'})}}),/changed/);
 assert.deepEqual(calls,[undefined]);
});
test('recurring occurrence crosses year in IST and respects calendar scope',()=>{
 const [row]=normalizeEvents([{id:'x',recurringEventId:'series',start:{dateTime:'2031-12-31T20:00:00Z'}}],[],[{googleId:'x',id:'other'}],'second');
 assert.equal(row.time,'2032-01-01T01:30');assert.equal(row.external,true);assert.equal(row.recurringEventId,'series');
});

import {seriesRequest} from '../series.ts';
test('whole-series edits are conditional and do not replace recurrence rules',async()=>{
 await assert.rejects(seriesRequest('team@example.com','parent','sample',{etag:'tag',summary:'Visit',location:'Office'},async(url,options)=>{
  assert.ok(url.endsWith('team%40example.com/events/parent'));
  assert.equal(options.headers['If-Match'],'tag');
  assert.deepEqual(JSON.parse(options.body),{summary:'Visit',location:'Office'});
  return {ok:false,status:412}
 }),/changed/);
});
test('Google popups require explicit configuration and allow zero minutes',()=>{
 assert.equal(calendarPayload(event()).reminders,undefined);
 assert.deepEqual(calendarPayload({...event(),providerMinutes:'0'}).reminders.overrides,[{method:'popup',minutes:0}]);
});

test('series edits preserve exceptions and require a valid interval',async()=>{
 const options={etag:'rev',summary:'Review',location:'Office',original:['RRULE:FREQ=WEEKLY','EXDATE;VALUE=DATE:20320103'],rule:'RRULE:FREQ=DAILY;COUNT=5',start:{date:'2032-01-01'},end:{date:'2032-01-02'}};
 await seriesRequest('primary','parent','sample',options,async(_,init)=>{
  const body=JSON.parse(init.body);
  assert.deepEqual(body.recurrence,[options.rule,options.original[1]]);
  assert.deepEqual(body.end,options.end);
  return {ok:true,json:async()=>({...body,id:'parent',etag:'rev2'})}
 });
 await assert.rejects(seriesRequest('primary','parent','sample',{...options,end:options.start},async()=>assert.fail()),/later end/);
});
