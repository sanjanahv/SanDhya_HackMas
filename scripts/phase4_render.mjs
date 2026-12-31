// Local evidence only. Use a fresh disposable copy, including for confirmed edits.
import { chromium } from "playwright-core";
import { spawn } from "node:child_process";
import fs from "node:fs";
import assert from "node:assert/strict";

const origin = "http://127.0.0.1:8810";
const dir = fs.mkdtempSync(process.cwd()+"/tmp/geo-ui-");
assert(fs.existsSync("tmp/v3gallery/flow.db"));
fs.cpSync("tmp/v3gallery",dir,{recursive:true});
assert(!(await fetch(origin).catch(()=>false)), "Test port in use");
const server = spawn(".venv/Scripts/python.exe", ["-m","uvicorn","server:app","--port","8810","--log-level","warning"],{
  stdio:"inherit",env:{...process.env,FLOW_DATA:dir,FLOW_TEST_MEMORY:"0",FLOW_MODE:"demo",PYTHON_DOTENV_DISABLED:"1",
    OPENAI_API_KEY:"",FLOW_CLOUD_DAILY_CALLS:"0",GOOGLE_CLIENT_ID:"",GOOGLE_MAPS_BROWSER_KEY:"",GEOCODING_KEY:""}
});
let browser;
try {
  for (let i=0;i<90;i++) {
    if (await fetch(origin).catch(()=>false)) break;
    await new Promise(resolve=>setTimeout(resolve,500));
  }
  const state=async()=>await (await fetch(origin+"/api/state")).json();
  const d=await state();
  assert(!d.cloudReady && d.photos.every(p=>p.features?.version));
  browser=await chromium.launchPersistentContext(dir+"/profile",{
    headless:true,channel:"chrome",args:["--disable-gpu","--disable-crash-reporter","--use-fake-device-for-media-stream"],permissions:["microphone"],
    viewport:{width:1440,height:950},reducedMotion:"no-preference"
  });
  let tiles=process.env.FLOW_LIVE_TILES==='1', count=0
  browser.on('response',r=>{if(r.ok()&&r.url().includes('World_Imagery'))count++})
  await browser.route("**/*",r=>(r.request().url().startsWith(origin+"/") || tiles && ['https://server.arcgisonline.com','https://services.arcgisonline.com'].includes(new URL(r.request().url()).origin)) ? r.continue() : r.abort());
  const page=browser.pages()[0];
  page.setDefaultTimeout(18000);
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  await page.addInitScript(()=>{
    sessionStorage.setItem("flow.allow.browser","yes")
    localStorage.setItem("flow.voice.v3",JSON.stringify({provider:"browser",auto:false,output:"local"}))
  })
  await page.goto(origin);
  await page.getByText("Explore demo account",{exact:true}).click();

  const wait=n=>page.waitForTimeout(n)
  const panel=page.locator('.geoPanel')
  const button=name=>panel.getByRole("button",{name,exact:true})
  const click=async name=>button(name).click()
  const title=t=>page.getByTitle(t,{exact:true}).first().click()
  const tool=name=>panel.getByLabel(name,{exact:true})
  const frame=async id=>{
    await wait(800)
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    await page.screenshot({path:"renders/Phase4-"+id+".png"})
    console.log('Captured',id)
  }
  fs.mkdirSync("renders",{recursive:true})
  await wait(3000)
  if(tiles)await frame("01")
  console.log("Imagery responses",count)
  tiles=false
  await title('Boundary plan')
  await page.locator('.map.plan').waitFor()
  const recorder=await browser.newCDPSession(page)
  recorder.on("Page.screencastFrame",({data,sessionId})=>{
    fs.writeFileSync(dir+"/"+Date.now()+".jpg",Buffer.from(data,"base64"))
    recorder.send("Page.screencastFrameAck",{sessionId}).catch(()=>{})
  })
  await recorder.send("Page.startScreencast",{format:"jpeg",quality:78,maxWidth:1152,maxHeight:760,everyNthFrame:2})
  const now=Date.now()
  await page.locator('.geoLaunch').click()
  await panel.locator('.geoItem').first().waitFor()
  console.log("Open panel ms",Date.now()-now)
  await click("Parcel")
  const s=d.sites.find(t=>t.geo?.boundary&&t.geo.m2>100)
  await tool("Inspect parcel").selectOption(s.id)
  await frame("02")
  await click("Focus")
  await frame("04")
  await click("Correct location")
  await tool("lat").fill(String(s.geo.pin.lat+.00003))
  await click("Review move")
  await panel.getByText(/moved/).waitFor()
  await frame("06")
  await click("Cancel")
  await click("Edit vertices")
  await panel.getByText(/Perimeter/).waitFor()
  await frame("07")
  await click("Cancel")
  await panel.getByText("Nearby · straight-line").scrollIntoViewIfNeeded()
  await panel.locator('.geoItem').first().click()
  await frame("08")
  await click("Photos")
  await tool("Inspect photograph").selectOption(d.photos[0].id)
  await frame("05")
  await click("Preview footer")
  await page.waitForFunction(()=>document.querySelector('.geoPhoto')?.naturalWidth>0)
  await frame("12")
  await tool("Link parcel").selectOption(s.id)
  await click("Confirm link")
  await panel.getByText("Review link").scrollIntoViewIfNeeded()
  await frame("17")
  await click("Cancel")
  await click("Explore")
  await panel.getByText("Point search & more filters").click()
  await panel.getByText("Independently verified only").scrollIntoViewIfNeeded()
  await frame("03")
  await panel.getByText("Point search & more filters").click()
  await tool("Amenity").selectOption("school")
  await click("Apply filters")
  await panel.getByText(/straight-line/).first().waitFor()
  await frame("09")
  await click("Visit")
  for(const site of d.sites.slice(0,3))await tool("Add a stop").selectOption(site.id)
  await frame("18")
  await click("Calculate")
  await panel.getByText(/Road routing unavailable/).waitFor()
  await frame("10")
  await click("Suggest order")
  await panel.getByText(/Nearest-neighbour/).waitFor()
  await frame("11")
  await recorder.send("Page.stopScreencast")
  fs.writeFileSync("tmp/p4-session.txt",dir)
  await title("Close tools")
  const q="Which three available sites are nearest to a metro station?"
  await page.fill("#query",q)
  await page.press("#query","Enter")
  await page.locator(".answerBox h3").waitFor()
  await frame("13")
  await page.keyboard.press('Escape')
  await page.getByRole('dialog').waitFor({state:'hidden'})
  await page.evaluate(()=>{
    window.SpeechRecognition=class {
      start(){
        const r=[{transcript:"Show available plots within two kilometres of a school"}]
        r.isFinal=true
        this.onresult({results:[r]});this.onend()
      }
      abort(){}
      stop(){}
    }
  })
  const response=page.waitForResponse(r=>r.url().endsWith("/api/ask"))
  await title("Voice search")
  await page.getByRole('button',{name:'Send question',exact:true}).click()
  const a=await (await response).json()
  assert(a.geographic?.ids?.length)
  await page.locator(".answerBox h3").waitFor()
  await frame("14")
  await page.keyboard.press("Escape")
  await page.getByRole("dialog").waitFor({state:"hidden"})
  await page.keyboard.press("Escape")
  await title("My location")
  await panel.getByText(/Location unavailable/).waitFor()
  await frame("16")
  await page.setViewportSize({width:390,height:844})
  await click("Parcel")
  await click("Focus")
  await frame("15")
  assert.equal((await state()).sites.find(t=>t.id===s.id).geo.revision,s.geo.revision)
  await page.setViewportSize({width:1440,height:950})
  await tool("Inspect parcel").selectOption(s.id)
  await click("Focus")
  await wait(1000)
  await click("Edit vertices")
  await panel.getByText(/Perimeter/).waitFor()
  const vertex=await page.locator(".geoVertex").first().boundingBox()
  assert(vertex)
  await page.mouse.move(vertex.x+8,vertex.y+8)
  await page.mouse.down()
  await page.mouse.move(vertex.x+13,vertex.y+10,{steps:5})
  await page.mouse.up()
  await click("Undo")
  await click("Redo")
  await panel.getByText(/Perimeter/).waitFor()
  await click("Review boundary")
  await panel.getByText("Review boundary",{exact:true}).waitFor()
  await panel.locator('input[type=checkbox]').last().check()
  await click("Confirm revision")
  await panel.getByText(/Revision saved/).waitFor()
  const updated=(await state()).sites.find(t=>t.id===s.id)
  assert.equal(updated.geo.revision,1)
  assert.notDeepEqual(updated.geo.boundary,s.geo.boundary)
  assert.equal(updated.status,s.status)
  await panel.getByText(/Revision history/).click()
  await click("Restore v0")
  await panel.getByText("Review restore").waitFor()
  if(await panel.locator('input[type=checkbox]').count())await panel.locator('input[type=checkbox]').last().check()
  await click("Confirm revision")
  await panel.getByText(/Revision saved/).waitFor()
  const restored=(await state()).sites.find(t=>t.id===s.id)
  assert.equal(restored.geo.revision,2)
  assert.deepEqual(restored.geo.boundary,s.geo.boundary)
  console.log('PASS vertex drag, undo, redo, confirmed revision and restore on disposable copy')
  // Verify that editing a search area never edits a parcel or resets the status filter.
  await click('Explore')
  await click('Clear')
  await tool('Availability').selectOption(s.status)
  const mapRect=await page.locator('.center .map').boundingBox()
  const mark=async(x,y)=>page.mouse.click(mapRect.x+mapRect.width*x,mapRect.y+mapRect.height*y)
  const shapeSearch=async()=>{
    const read=page.waitForResponse(r=>r.url().endsWith('/api/geo/search'))
    await click('Search shape')
    const response=await read
    assert(response.ok())
    const payload=response.request().postDataJSON()
    assert.equal(payload.status,s.status)
    await button('Edit area').waitFor()
    return payload
  }
  for(const shape of ['circle','rectangle','polygon']){
    await click(shape)
    await mark(.57,.31);await mark(.82,.61)
    if(shape==='polygon')await mark(.56,.61)
    const first=await shapeSearch()
    await click('Edit area')
    await panel.getByText('Map estimate · WGS84').waitFor()
    const handle=page.locator('.geoVertex').last()
    const handleBox=await handle.boundingBox()
    assert(handleBox)
    await page.mouse.move(handleBox.x+8,handleBox.y+8)
    await page.mouse.down()
    await page.mouse.move(handleBox.x-14,handleBox.y+12,{steps:6})
    await page.mouse.up()
    assert(await button('Undo').isEnabled(),shape+' drag should be undoable')
    const second=await shapeSearch()
    assert.notDeepEqual(first,second)
    await click('Remove area')
    await button('Edit area').waitFor({state:'hidden'})
    assert.equal(await tool('Availability').inputValue(),s.status)
  }
  await click('Measure')
  await mark(.52,.27);await mark(.72,.4);await mark(.81,.65)
  await panel.getByText(/Straight-line .* km/).waitFor()
  await click('Reset')
  assert.equal(await page.locator('.geoVertex').count(),0)
  await click('Cancel')
  assert.equal((await state()).sites.find(t=>t.id===s.id).geo.revision,2)
  console.log('PASS edited three area types, retained filters, reset measurement and no parcel writes')
  const mock=Array.from({length:1000},(_,i)=>{
    const v=d.sites[i%d.sites.length]
    const lat=v.lat+(Math.random()-.5)*.03, lon=v.lon+(Math.random()-.5)*.03
    return {...v,id:'sim-'+i,lat,lon,polygon:[],geo:{marker:{lat,lon},pin:{lat,lon}}}
  })
  await page.route('**/api/state',r=>r.fulfill({json:{...d,sites:mock}}))
  await page.reload()
  if(await page.getByText("Explore demo account",{exact:true}).isVisible())await page.getByText("Explore demo account",{exact:true}).click()
  await page.locator('.geoLaunch').waitFor()
  const before=Date.now()
  await page.locator('.geoLaunch').click()
  await panel.getByText(/1000 properties/).waitFor()
  await page.locator('.geoDot').first().waitFor()
  console.log('Synthetic 1000 pins, open ms',Date.now()-before)
  await title('Zoom in')
  await wait(650)
  console.log('Visible marker groups',await page.locator('.geoDot').count())
  assert.deepEqual(errors,[])
  console.log("PASS browser controls, simulated voice, rollback")
}catch(e){
  await browser?.pages()[0]?.screenshot({path:'tmp/p4-failure.png'})
  throw e
}finally{
  await browser?.close()
  server.kill()
}
