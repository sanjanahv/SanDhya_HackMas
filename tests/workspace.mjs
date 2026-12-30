import {chromium} from 'playwright-core';
import assert from 'node:assert/strict';
import {mkdirSync} from 'node:fs';
mkdirSync('tmp/acceptance',{recursive:true});
const port=Number(process.env.FLOW_TEST_PORT);
assert.ok(port>0,'Run through tests/run_workspace.py against a disposable server.');
const origin='http://127.0.0.1:'+port;
const browser=await chromium.launch({channel:process.env.FLOW_TEST_BROWSER||'chrome',headless:true});
try{
const page=await browser.newPage({reducedMotion:'reduce',hasTouch:true});
page.setDefaultTimeout(4000);
const errors=[];
page.on('pageerror',e=>{errors.push(e.message);console.log(e.message)});
await page.route('**/*',r=>r.request().url().startsWith(origin+'/')?r.continue():r.abort());
await page.route('**/api/state',async route=>{
 const response=await route.fetch();const state=await response.json();
 state.google='browser-fixture';
 state.photos=state.sites.slice(0,2).map((t,i)=>({id:String(i).repeat(64),site:t.id,client:t.client,origin:'Test',landmark:'Fixture',notes:'',address:'Sample'}));
 await route.fulfill({response,json:state})
});
await page.route('**/api/media/*',r=>r.fulfill({contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="450"><rect width="800" height="450" fill="teal"/></svg>'}));
await page.addInitScript(()=>{
 window.google={accounts:{oauth2:{
  initTokenClient:({callback})=>({requestAccessToken:()=>callback({access_token:'disposable',expires_in:3600})}),
  revoke:(_,callback)=>callback({success:true})
 }}};
});
const fixtureDay=await page.evaluate(()=>new Date().toLocaleDateString('sv-SE'));
const parent={id:'series',etag:'one',summary:'Fixture series',recurrence:['RRULE:FREQ=WEEKLY'],organizer:{self:true},start:{dateTime:fixtureDay+'T11:00:00+05:30',timeZone:'Asia/Kolkata'},end:{dateTime:fixtureDay+'T12:00:00+05:30',timeZone:'Asia/Kolkata'}};
let updated=false;
await page.route('https://www.googleapis.com/calendar/v3/**',async route=>{
 const request=route.request(),url=new URL(request.url());
 if(url.pathname.endsWith('/calendarList'))return route.fulfill({json:{items:[{id:'primary',primary:true,accessRole:'owner'}]}});
 if(url.pathname.endsWith('/events'))return route.fulfill({json:{items:[{...parent,id:'instance',recurringEventId:'series'}]}});
 if(url.pathname.endsWith('/events/series')){
  if(request.method()==='PATCH'){
   assert.equal(request.headers()['if-match'],'one');
   Object.assign(parent,request.postDataJSON(),{etag:'two'});updated=true;
  }
  return route.fulfill({json:parent});
 }
 return route.abort()
});
await page.goto(origin);
await page.getByText('Explore demo account').click();
const audit=[];
const shot=async n=>{
 await page.screenshot({path:'tmp/acceptance/'+n+'.png'});
 if(![1440,320,'dark','assistant','week','client','compare','zoom','analytics','trends'].includes(n))return;
 if(!await page.evaluate(()=>!!window.axe))await page.addScriptTag({path:'node_modules/axe-core/axe.min.js'});
 const findings=await page.evaluate(async()=>{const r=await window.axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}});return r.violations.map(v=>[v.id,v.nodes.map(node=>[node.target.join(' '),node.failureSummary])])});
 audit.push([n,findings]);
 (await import('node:fs')).writeFileSync('tmp/acceptance/audit.json',JSON.stringify(audit));
};
for(const [width,height] of [[1920,1080],[1440,900],[1366,768],[1280,720],[1024,768],[768,1024],[430,932],[390,844],[360,800],[320,568],[844,390]]){
 await page.setViewportSize({width,height});await page.locator('.workTools').waitFor();await shot(width);
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width)
}
await page.setViewportSize({width:1440,height:900});
const menu=page.locator('.workTools summary');
await menu.click();await page.getByLabel('Theme',{exact:true}).selectOption('dark');
await page.reload();await menu.waitFor();await page.locator('html[data-theme=dark]').waitFor();await shot('dark');
await page.locator('.workTools button').first().click();await page.locator('.assistantPanel').waitFor();await shot('assistant');
await page.getByText('Return to calendar').click();
await page.getByText('Expand schedule',{exact:true}).click();
await page.locator('.expandedSchedule[open]').waitFor();await shot('week');await page.keyboard.press('Escape');
await page.getByText('Working hours and reminders').click();
await page.getByLabel('In-app reminders while open').check();
await page.locator('.workTools button').first().click();
assert.equal(await page.locator('.calendarTools').count(),1);
await page.getByText('Return to calendar').click();
await page.locator('.client').first().click();
await page.getByText('Edit recorded preferences',{exact:true}).click();
await page.getByLabel('Budget (INR)',{exact:true}).fill('500000');
await page.getByRole('button',{name:'Save preferences',exact:true}).click();
await page.getByText('Budget cannot be checked without verified price',{exact:false}).first().waitFor();
await shot('client');await page.keyboard.press('Escape');
await page.locator('.workTools button').nth(1).click();
const pick=page.getByLabel('Add property',{exact:true});
await pick.selectOption({index:1});await pick.selectOption({index:1});await shot('compare');
{
 assert.ok(await page.locator('.compare img').count());
 await page.locator('.compare img').first().click();await page.keyboard.press('+');await shot('zoom');await page.keyboard.press('Escape');await pick.waitFor()
}
await page.keyboard.press('Escape');await menu.click();await page.getByText('Analytics',{exact:true}).click();
await page.locator('.metrics').waitFor();await shot('analytics');
await page.getByLabel('Date range',{exact:true}).selectOption('Today');
await page.getByText(/Compared with/).waitFor();
await page.getByText('Recorded requests and inventory changes').click();
await page.getByLabel('Requested location').selectOption({index:1});
await page.getByLabel('Corner site').check();
await page.getByText('Add anonymous count').click();
await page.getByText(/1 logged requests/).waitFor();
await page.getByText('Demand forecast and inventory gaps').click();
await page.getByText(/Next month: Insufficient data/).waitFor();
await page.getByText('Verify property features and listing date').click();
await page.getByLabel('Property to verify').selectOption({index:1});
await shot('trends');
await page.keyboard.press('Escape');
await page.locator('.cloud').click();
await page.getByRole('button',{name:'Connect Google',exact:true}).click();
await page.getByRole('button',{name:'Refresh & retry'}).click();
await page.getByText(/Last successful sync/).waitFor();
await page.keyboard.press('Escape');
await page.getByText('Seven-day agenda',{exact:true}).click();
await page.getByText('Review series · Fixture series').click();
await page.getByRole('combobox',{name:'Repeat'}).selectOption('DAILY').catch(async err=>{console.log((await page.locator('.calendarTools').innerText()).slice(-1100));throw err});
page.once('dialog',d=>d.accept());
await page.getByText('Update all occurrences').click();
await page.getByText('Google confirmed the series update.').waitFor();
assert.ok(updated);assert.deepEqual(parent.recurrence,['RRULE:FREQ=DAILY']);
await page.locator('.cloud').click();await page.getByRole('button',{name:'Disconnect',exact:true}).click();
await page.getByText('Disconnected',{exact:true}).waitFor();
assert.deepEqual(errors,[]);assert.deepEqual(audit.filter(([,rows])=>rows.length),[]);console.log('Passed browser checks');
}finally{await browser.close()}
