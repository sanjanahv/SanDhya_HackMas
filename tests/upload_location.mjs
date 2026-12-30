// Run from the project root after the production build. Uses a fresh disposable CRM.
import { chromium } from "playwright-core";
import { execFileSync, spawn } from "node:child_process";
import { strict as assert } from "node:assert";
import fs from "node:fs";
import path from "node:path";
import { createHash, randomUUID, randomInt } from "node:crypto";
import { setTimeout as wait } from "node:timers/promises";

const url = "http://127.0.0.1:8836";
fs.mkdirSync("tmp",{recursive:true});
fs.mkdirSync("renders",{recursive:true});
assert(!(await fetch(url).catch(()=>false)),"Test port already in use");
const tmp = fs.mkdtempSync(path.resolve("tmp", "upload-location-"));
const python = process.platform === "win32" ? ".venv/Scripts/python.exe" : "python";
// Optional arguments: private demo folder and an object seen in exactly one JPEG.
// Hold that photograph out of the disposable database until the UI uploads it.
const [demo, label] = process.argv.slice(2);
const fixture = demo && JSON.parse(execFileSync(python, ["tests/holdout_photo.py",demo,tmp,label],
  {encoding:"utf8"}));
const server = spawn(python, ["-m", "uvicorn", "server:app", "--host", "127.0.0.1",
  "--port", "8836", "--no-access-log", "--log-level", "warning"], {
  stdio: "inherit",
  env: { ...process.env, FLOW_DATA:tmp, FLOW_MODE:"demo", FLOW_TEST_MEMORY:fixture?"0":"1",
    PYTHON_DOTENV_DISABLED:"1", OPENAI_API_KEY:"", FLOW_CLOUD_DAILY_CALLS:"0" },
});
let browser;
try {
  for (let i=0; i<90; i++) {
    assert.equal(server.exitCode,null);
    if (await fetch(url+"/api/state").then(r=>r.ok).catch(()=>false)) break;
    await wait(500);
  }
  const state=async()=> (await fetch(url+"/api/state")).json();
  const initial=await state();
  assert.equal(initial.photos.length,fixture ? fixture.count-1 : 0);
  assert(!initial.cloudReady);
  const pin=initial.sites[0].geo.pin;
  const preview={latitude:pin.lat+0.001,longitude:pin.lon,accuracy:15};
  const actual={latitude:pin.lat,longitude:pin.lon,accuracy:9};
  browser=await chromium.launch({channel:"chrome",headless:true,
    args:["--disable-gpu","--disable-crash-reporter","--use-fake-device-for-media-stream"]});
  const context=await browser.newContext({permissions:["camera","microphone"],geolocation:preview,viewport:{width:1280,height:920}});
  const p=await context.newPage();
  const errors=[];
  p.on("pageerror",e=>errors.push(e.message));
  await p.route("**/*",r=>r.request().url().startsWith(url+"/")?r.continue():r.abort());
  await p.addInitScript(() => {
    sessionStorage.setItem("flow.allow.browser","yes");
    localStorage.setItem("flow.voice.v3",JSON.stringify({provider:"browser",auto:false,output:"local"}));
    window.readings=[];
    const locate=navigator.geolocation.getCurrentPosition.bind(navigator.geolocation);
    Object.defineProperty(navigator.geolocation,"getCurrentPosition",{value:(success,fail,options)=>{
      window.readings.push(options.maximumAge);
      if (window.deferFix) { window.releaseFix=()=>success({coords:window.deferFix,timestamp:Date.now()}); return; }
      locate(success,fail,options);
    }});
  });
  await p.goto(url);
  await p.getByText("Explore demo account",{exact:true}).click();
  const toggle=p.getByRole("switch",{name:"Auto update location"});
  const submit=()=>p.getByRole("button",{name:/Save & index/}).click();
  const readings=()=>p.evaluate(()=>window.readings);
  const choose=async(index,folder=false,photo=null)=>{
    await p.getByTitle(folder?"Upload folder":"Add photograph",{exact:true}).click();
    assert.equal(await toggle.isChecked(),false);
    const files=await p.evaluate(({index,folder})=>Array.from({length:folder?2:1},(_,n)=>{
      const c=document.createElement("canvas");
      c.width=320+index+n;c.height=160;
      const ctx=c.getContext("2d");
      ctx.fillStyle="#284c61";ctx.fillRect(0,0,c.width,c.height);
      ctx.fillStyle="white";ctx.fillText("Test "+(index+n),40,70);
      return c.toDataURL("image/png").split(",")[1];
    }),{index,folder});
    const inputs=photo ? [photo] : files.map((data,i)=>({name:"upload-"+(index+i)+".png",mimeType:"image/png",buffer:Buffer.from(data,"base64")}));
    await p.locator("article input[type=file]").last().setInputFiles(inputs);
    await p.locator(".geoImport").first().waitFor();
    for (const section of await p.locator(".uploadFields section").all()){
      await section.locator("select").first().selectOption("pending");
      await section.locator("select").last().selectOption(initial.clients[0].id);
    }
    return inputs.map(f=>createHash("sha256").update(f.buffer).digest("hex"));
  };
  let count=initial.photos.length;
  const finish=async (ids,inspect=false)=>{
    count+=ids.length;
    await p.locator(".job").getByText(new RegExp(ids.length+" indexed")).waitFor({timeout:65000});
    await p.locator(".job").getByText(new RegExp("^"+count+" searchable photo")).waitFor();
    const photos=(await state()).photos;
    assert.equal(photos.length,count);
    const result=ids.map(id=>photos.find(m=>m.id===id));
    assert(result.every(Boolean));
    for (const id of ids)assert.equal(createHash("sha256").update(fs.readFileSync(path.join(tmp,id))).digest("hex"),id);
    if (inspect) {
      await p.getByRole("button",{name:"View extracted features"}).click();
      await p.locator(".ff-evidence[open]").filter({hasText:label}).first().waitFor();
      await p.getByRole("dialog").getByTitle("Close",{exact:true}).first().click();
      await p.getByRole("dialog").waitFor({state:"hidden"});
    } else await p.getByRole("button",{name:"Dismiss indexing summary"}).click();
    return result;
  };
  const first=await choose(1);
  assert.deepEqual(await readings(),[]);
  await toggle.check();
  await p.locator(".uploadLocationError").waitFor();
  assert(await p.getByRole("button",{name:/Save & index/}).isDisabled());
  assert.equal((await state()).photos.length,count);
  await context.grantPermissions(["geolocation","camera","microphone"],{origin:url});
  await p.getByRole("button",{name:"Retry location"}).click();
  await p.locator(".uploadDevice").getByText(/Device pin/).waitFor();
  await p.evaluate(fix=>{window.deferFix=fix},actual);
  await p.getByRole("button",{name:"Refresh location"}).click();
  await toggle.uncheck();
  await p.evaluate(()=>{window.releaseFix();window.deferFix=null});
  assert.equal(await p.locator(".uploadDevice").count(),0);
  await p.getByLabel("Locality / address").fill("Later upload");
  await p.getByLabel("Latitude",{exact:true}).fill(String(pin.lat));
  await p.getByLabel("Longitude",{exact:true}).fill(String(pin.lon));
  await p.locator(".uploadLocationMode").scrollIntoViewIfNeeded();
  await p.screenshot({path:"renders/Upload-manual.png"});
  await submit();
  const [manual]=await finish(first);
  assert.equal(manual.address,"Later upload");
  assert.equal(manual.geo.display.lat,pin.lat);
  assert(!manual.geo.device);
  assert.deepEqual(await readings(),[0,0,0]);
  console.log("PASS denial, retry, stale GPS ignored, manual location and original");
  if (fixture) {
    const {id}=fixture;
    const input={name:"upload.jpg",mimeType:"image/jpeg",buffer:fs.readFileSync(path.join(demo,id))};
    const dismiss=async()=>{
      await p.getByRole("dialog").getByTitle("Close",{exact:true}).first().click();
      await p.getByRole("dialog").waitFor({state:"hidden"});
    };
    const voice=async (question,kind="visual")=>{
      await p.evaluate(transcript=>{
        window.SpeechRecognition=class {
          start(){
            const r=[{transcript,confidence:1}];
            r.isFinal=true;
            this.onresult({resultIndex:0,results:[r]});
            this.onend();
          }
          abort(){}
          stop(){}
        };
      },question);
      await p.getByTitle("Voice search",{exact:true}).click();
      const [reply]=await Promise.all([
        p.waitForResponse(r=>r.url().endsWith("/api/ask"),{timeout:60000}),
        p.getByRole("button",{name:"Send question",exact:true}).click({timeout:10000})
      ]);
      assert.equal(reply.request().postDataJSON().context.voice,true);
      assert(reply.ok());
      const answer=await reply.json();
      if(kind) assert.equal(answer.kind,kind);
      await p.getByRole("dialog").waitFor();
      return answer;
    };
    const before=await voice("Show me the photo with a "+label);
    assert(!before.photos.some(m=>m.id===id));
    await dismiss();
    await p.locator(".strip").getByText("Nearest images",{exact:false}).waitFor();
    const ids=await choose(4,false,input);
    const name="Demo "+randomUUID().slice(0,8), phone="000"+randomInt(1000000,10000000);
    await p.getByRole("button",{name:"Add new client"}).click();
    await p.getByLabel("Full name",{exact:true}).fill(name);
    const contact=p.getByLabel("Contact number",{exact:true});
    await contact.fill("bad");
    assert(!await contact.evaluate(el=>el.checkValidity()));
    await contact.fill(phone);
    assert(await contact.evaluate(el=>el.checkValidity()));
    await p.getByRole("button",{name:"Choose existing client"}).click();
    await p.getByRole("button",{name:"Add new client"}).click();
    assert.equal(await contact.inputValue(),phone);
    await toggle.check();
    await p.locator(".uploadDevice").getByText(/Device pin/).waitFor();
    assert((await p.locator(".uploadDevice").innerText()).includes(preview.latitude.toFixed(6)));
    await context.setGeolocation(actual);
    await submit();
    const [m]=await finish(ids,true);
    assert.equal(m.id,id);
    assert(!m.landmark);
    const saved=(await state()).clients.filter(c=>c.name===name);
    assert.equal(saved.length,1);
    assert.equal(saved[0].phone,phone);
    assert.equal(m.client,saved[0].id);
    assert.equal(m.geo.display.lat,actual.latitude);
    assert.equal(m.geo.display.accuracyM,actual.accuracy);
    assert(/^(Near |Device location)/.test(m.address));
    console.log("PASS new client, contact, changed upload location, feature inspection and empty landmark");
    assert(m.features.objects.some(o=>o.label===label));
    const checkLibrary=async()=>{
      await p.locator(".strip sup").filter({hasText:new RegExp("^"+count+"$")}).waitFor();
      const first=p.locator(".reel img").first();
      await first.waitFor();
      assert((await first.getAttribute("src")).includes(id));
      await first.evaluate(img=>img.decode());
    };
    await checkLibrary();
    execFileSync(python,["tests/holdout_photo.py","--verify",tmp,String(count),id]);
    console.log("PASS visible library, decoded thumbnail and count",count-1,"->",count);
    const answer=await voice("Show me the photo I uploaded with a "+label+" in it.");
    assert(answer.photos.some(r=>r.id===id && r.evidence.matched.some(x=>x.includes("DETR"))));
    const match=p.locator("button.result img[src*='"+id+"']");
    await match.scrollIntoViewIfNeeded();
    await match.evaluate(img=>img.decode());
    console.log("PASS voice transcript, detector evidence and visible result for held-out photo");
    await dismiss();
    await p.getByTitle("Add photograph",{exact:true}).click();
    await p.locator("article input[type=file]").last().setInputFiles([input]);
    await p.getByText(/1 duplicates/).waitFor();
    assert.equal((await state()).photos.length,count);
    await p.reload();
    await p.locator(".strip, .login").first().waitFor();
    const explore=p.getByText("Explore demo account",{exact:true});
    if(await explore.isVisible()) await explore.click();
    await checkLibrary();
    console.log("PASS duplicate ignored and library restored on reload");
    const total=await voice("How many photos are indexed?",null);
    assert(total.text.includes(String(count)));
    await dismiss();
    console.log("PASS spoken count question matched the persisted vector count");
  }
  await p.setViewportSize({width:390,height:844});
  const priorReadings=await readings();
  const batch=await choose(2,true);
  await context.setGeolocation(preview);
  await toggle.check();
  await p.locator(".uploadDevice").first().getByText(/Device pin/).waitFor();
  assert.equal(await p.locator(".uploadDevice").count(),2);
  await p.locator(".uploadLocationMode").scrollIntoViewIfNeeded();
  await p.screenshot({path:"renders/Upload-auto.png"});
  await context.setGeolocation(actual);
  await submit();
  const uploaded=await finish(batch);
  assert.deepEqual(await readings(),[...priorReadings,0,0]);
  for(const m of uploaded) {
    assert.equal(m.geo.locationMode,"upload");
    assert.equal(m.geo.device.accuracyM,9);
    assert.equal(m.geo.display.lon,pin.lon);
    assert.equal(m.geo.display.lat,pin.lat);
    assert.equal(m.geo.display.source,"Upload location");
    assert(!m.geo.capture);
    assert(!m.geo.display.verified);
  }
  assert.equal(uploaded[0].geo.device.observedAt,uploaded[1].geo.device.observedAt);
  assert.deepEqual(errors,[]);
  console.log("PASS one fresh device fix per batch, mobile, saved location and original hashes");
} finally {
  await browser?.close();
  server.kill();
}
