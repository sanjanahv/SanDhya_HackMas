// Local evidence only. Use a fresh disposable copy, including for confirmed edits.
import { chromium } from "playwright-core";
import { spawn } from "node:child_process";
import fs from "node:fs";
import assert from "node:assert/strict";

const origin = "http://127.0.0.1:8805";
const dir = fs.mkdtempSync(process.cwd()+"/tmp/voice-ui-");
assert(fs.existsSync("tmp/v3gallery/flow.db"));
fs.cpSync("tmp/v3gallery",dir,{recursive:true});
assert(!(await fetch(origin).catch(()=>false)), "Test port in use");
const server = spawn(".venv/Scripts/python.exe", ["-m","uvicorn","server:app","--port","8805","--log-level","warning"],{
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
    headless:true,channel:"chrome",args:["--disable-gpu","--disable-crash-reporter"],
    viewport:{width:1440,height:950},reducedMotion:"reduce"
  });
  await browser.route("**/*",r=>r.request().url().startsWith(origin+"/") ? r.continue() : r.abort());
  const page=browser.pages()[0];
  page.setDefaultTimeout(25000);
  const errors=[];
  page.on("pageerror",e=>errors.push(e.name));
  await page.goto(origin);
  await page.getByText("Explore demo account",{exact:true}).click();
  const title=page.locator(".answerBox h3");
  const dialog=page.getByRole("dialog");
  const button=name=>page.getByRole("button",{name,exact:true});
  async function search(q,pattern) {
    await page.fill("#query",q);
    await page.press("#query","Enter");
    await title.waitFor();
    const answer=await title.innerText();
    console.log(q,answer.slice(0,110));
    if(pattern) assert.match(answer,pattern);
    await page.keyboard.press("Tab");
    assert(await dialog.evaluate(el=>el.contains(document.activeElement)));
  }
  async function close() {
    await page.keyboard.press("Escape");
    await dialog.waitFor({state:"hidden"});
  }
  fs.mkdirSync("renders",{recursive:true});
  async function capture(name) {
    await page.waitForTimeout(350);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await page.screenshot({path:"renders/Phase3-"+name+".png"});
    console.log("Captured",name);
  }
  // Real AudioWorklet and local inference. The only input is locally synthesized speech.
  const mic=page.getByTitle("Voice search",{exact:true});
  const settings=page.locator("header").getByTitle("Voice settings");
  const vx=page.locator(".vx");
  const stage=name=>page.locator(".vxTitle strong").filter({hasText:name}).waitFor();
  const wait=n=>page.waitForTimeout(n);
  const log=[];
  let asks=0, partials=0, finals=0,delay=0,failAudio=false;
  await page.route("**/api/ask",async r=>{asks++;await wait(delay);await r.continue().catch(()=>{})});
  await page.route("**/api/voice/recognize?*",r=>{
    assert(!r.request().url().includes("provider=cloud"));
    if(r.request().url().includes("partial=true"))partials++;else finals++;
    return r.continue();
  });
  await page.route("**/api/voice/synthesize",r=>{
    assert.equal(r.request().postDataJSON().provider,"local");
    return failAudio?r.abort():r.continue();
  });
  const sample="Could you please show me all the available properties in our records?";
  await page.evaluate(async text=>{
    const response=await fetch("/api/voice/synthesize",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({text,provider:"local"})});
    const ctx=new AudioContext();
    const syntheticInput=await response.arrayBuffer();
    window.clipBytes=async data=>await new Promise(resolve=>{
      const reader=new FileReader();
      reader.onload=()=>resolve(reader.result.split(",")[1]);
      reader.readAsDataURL(new Blob([data]));
    });
    window.inputWav=await window.clipBytes(syntheticInput);
    const audio=await ctx.decodeAudioData(syntheticInput);
    window.synthDuration=audio.duration;
    window.tracks=[];window.playCount=0;window.overlap=0;
    window.times={};
    document.addEventListener("playing",()=>{},true);
    const original=HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play=function(){
      window.lastAudio=this;
      this.addEventListener("playing",()=>{
        window.rateAtStart=this.playbackRate;
        window.times.playing=performance.now();
        window.playCount++;
        if(window.tracks.some(t=>t.readyState==="live"))window.overlap++;
      },{once:true});
      return original.call(this);
    };
    navigator.mediaDevices.getUserMedia=async ()=>{
      if(window.failure)throw new DOMException("Unavailable",window.failure);
      if(window.lastAudio && !window.lastAudio.paused)window.overlap++;
      await ctx.resume();
      const dest=ctx.createMediaStreamDestination();
      const src=ctx.createBufferSource();
      src.connect(dest);
      if(window.noise){
        const n=ctx.createBuffer(1,ctx.sampleRate*5,ctx.sampleRate);
        const x=n.getChannelData(0);
        for(let i=0;i<x.length;i++){
          const t=i/ctx.sampleRate;
          if(window.noise==="fan")x[i]=.009*Math.sin(2*Math.PI*115*t);
          if(window.noise==="rumble")x[i]=(.009+.003*Math.sin(7*t))*Math.sin(2*Math.PI*62*t);
          if(window.noise==="keys")x[i]=t%.68<.045?.21*Math.sin(2*Math.PI*800*t):0;
        }
        src.buffer=n;
      }else src.buffer=audio;
      if(!window.quiet)src.start(ctx.currentTime+.25);
      const track=dest.stream.getAudioTracks()[0];
      window.tracks.push(track);
      window.times.granted=performance.now();
      return dest.stream;
    };
    const request=window.fetch.bind(window);
    window.fetch=async (url,opts)=>{
      const path=String(url).split("/api/").pop();
      const k=path.startsWith("voice/recognize")?(path.includes("partial=true")?"partial":"final"):path;
      window.times[k]=performance.now();
      const r=await request(url,opts);
      window.times[k+"End"]=performance.now();
      if(window.movie && k==="voice/synthesize" && r.ok){
        window.outputWav=r.clone().arrayBuffer().then(window.clipBytes);
      }
      return r;
    };
  },sample);
  // Warm the model using only the generated sample. Never log the raw audio.
  const warm=await page.evaluate(async text=>{
    const start=performance.now();
    const ctx=new OfflineAudioContext(1,1,16000);
    const wav=await (await fetch("/api/voice/synthesize",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({text,provider:"local"})})).arrayBuffer();
    const samples=(await ctx.decodeAudioData(wav)).getChannelData(0);
    const data=Int16Array.from(samples,x=>Math.round(x*32767));
    const r=await fetch("/api/voice/recognize?language=en",{method:"POST",headers:{"Content-Type":"application/octet-stream"},body:data});
    if(!r.ok)throw Error("Missing model");
    return [performance.now()-start,(await r.json()).text];
  },sample);
  console.log("Warm-up",warm);
  const released=async()=>assert(await page.evaluate(()=>window.tracks.every(t=>t.readyState==="ended")));
  if(process.argv.includes("--profile")){
    const {profile}=await import("./voice_profile.mjs");
    await profile({page,settings,stage,button,mic,released,wait,dir});
  }else{
  await capture("01-Workspace");
  await settings.click();
  await stage("Idle");
  console.log("Available local voices",await page.getByLabel("Local device voice").locator("option").allTextContents());
  await capture("10-Settings");
  await page.getByLabel("Speech output").selectOption("local");
  await page.getByLabel("Read answers aloud").check();
  await page.getByLabel("Speech speed").selectOption("1.15");
  await capture("11-Speed");
  await vx.getByTitle("Voice settings").click();
  await capture("02-Idle");
  let recording=true,frame=0;
  const frames=dir+"/frames";fs.mkdirSync(frames);
  const start=Date.now();
  const movie=(async()=>{
    while(recording){
      const filename=String(Date.now()-start).padStart(7,"0");
      await page.screenshot({path:frames+"/"+filename+".jpg",type:"jpeg",quality:84}).catch(()=>{});
      frame++;
      await new Promise(r=>setTimeout(r,100));
    }
  })();
  try{
    await page.evaluate(start=>{
      window.movie=true;
      window.times={click:performance.now(),base:performance.now()-(Date.now()-start)};
    },start);
    await button("Speak").click();
    await stage("Listening");
    await page.waitForFunction(()=>[...document.querySelectorAll(".listener i")].some(b=>b.offsetHeight>4));
    await capture("03-Listening");
    await page.locator(".vxWords p").waitFor();
    await capture("04-Transcript");
    await stage("Review");
    assert.equal(asks,0);assert(partials>0);assert.equal(finals,2);
    await released();
    const transcript=await page.getByLabel("Edit transcript").inputValue();
    console.log("ASR",transcript);
    await page.getByLabel("Edit transcript").fill("Show all available properties over 150 square metres");
    await capture("05-Edit");
    delay=760;
    await button("Send question").click();
    await stage("Thinking");await capture("06-Thinking");
    await stage("Speaking");delay=0;
    console.log("Playback",await page.evaluate(()=>[window.rateAtStart,window.playCount]));
    await page.waitForFunction(()=>[...document.querySelectorAll(".wave i")].some(b=>b.offsetHeight>4));
    log.push(await page.evaluate(()=>({...window.times,duration:window.synthDuration})));
    await capture("07-Speaking");
    assert.equal(await page.evaluate(()=>window.rateAtStart),1.15);
    await button("Stop").click();
    const clip=await page.evaluate(async()=>{
      window.movie=false;
      const t=window.times;
      return {input:window.inputWav,output:await window.outputWav,
        inputAt:t.granted+250-t.base,outputAt:t.playing-t.base,
        rate:window.rateAtStart,stopAt:performance.now()-t.base};
    });
    for(const key of ["input","output"]){
      fs.writeFileSync(dir+"/"+key+".wav",Buffer.from(clip[key],"base64"));
      delete clip[key];
    }
    fs.writeFileSync(dir+"/timing.json",JSON.stringify(clip));
    await stage("Interrupted");await capture("08-Interrupted");
    await wait(500);
  }finally{recording=false;await movie;console.log("Capture",dir,frame)}
  await button("Replay").click();await stage("Speaking");
  await button("Pause").click();await stage("Paused");assert(await page.evaluate(()=>window.lastAudio.paused));
  await button("Resume").click();await stage("Speaking");
  await button("Interrupt").click();await stage("Listening");assert(await page.evaluate(()=>window.lastAudio.paused));
  await button("Cancel").click();await released();
  await button("Replay").click();await stage("Speaking");
  await page.keyboard.press("Alt+v");await stage("Listening");await button("Cancel").click();
  await button("Replay").click();await stage("Preparing voice");await button("Stop").click();
  const playCount=await page.evaluate(()=>window.playCount);await wait(600);
  assert.equal(await page.evaluate(()=>window.playCount),playCount);
  failAudio=true;await button("Replay").click();await stage("Error");assert(await title.isVisible());failAudio=false;
  await button("Type").click();await dialog.waitFor({state:"hidden"});
  await capture("14-Text");
  // Simulated browser provider, including repeated and late events. No browser audio service is contacted.
  await page.evaluate(()=>{
    window.quiet=true;
    window.SpeechRecognition=class {
      start(){window.rec=this;this.onstart()}
      stop(){this.onend()}
      abort(){}
      emit(transcript,isFinal){
        const r=[{transcript,confidence:.92}];r.isFinal=isFinal;
        this.onresult({results:[r]});
      }
    };
  });
  await settings.click();
  await page.locator(".vx details summary").click();
  await page.getByLabel(/Allow browser recognition/).check();
  await page.getByLabel("Speech input").selectOption("browser");
  await page.getByLabel("Idle timeout").selectOption("5");
  await page.getByLabel("Speech speed").selectOption("2");
  await vx.getByTitle("Voice settings").click();
  const speak=async q=>{
    await stage("Listening");await wait(180);
    const before=asks;
    await page.evaluate(q=>window.rec.emit(q.slice(0,8),false),q);
    await wait(80);assert.equal(asks,before);
    await page.evaluate(q=>{window.rec.emit(q,true);window.rec.emit(q,true)},q);
  };
  await button("Start conversation").click();await stage("Listening");
  await capture("09-Conversation");
  const prior=asks;
  await speak("Show all available properties");
  await stage("Speaking");await released();await stage("Listening");assert.equal(asks,prior+1);
  await speak("Compare the first two");
  await title.filter({hasText:/Comparison/i}).waitFor();await stage("Speaking");
  await button("Stop").click();await wait(900);await released();
  assert.equal(asks,prior+2);
  await vx.getByTitle("Mute spoken answers").click();
  await button("Start conversation").click();
  await speak("कार्तिक के साथ मेरी अगली मीटिंग कब है?");
  await title.filter({hasText:/[\u0900-\u097f]/}).waitFor();
  await stage("Listening");await button("Cancel").click();
  await capture("12-Multilingual");
  await button("Start conversation").click();
  const person=d.clients.find(c=>d.sites.filter(t=>["Enquiry","Continue meeting","Confirmed"].includes(t.interests[c.id])).length===1);
  const date=new Date(Date.now()+86400000*120).toISOString().slice(0,10);
  await speak("Schedule a meeting with "+person.name+" on "+date+" at 2 pm");
  await page.locator(".scheduleReview").waitFor();
  await stage("Listening");await vx.getByRole("button",{name:"Cancel"}).click();
  await capture("13-Preview");
  await page.locator(".scheduleReview").getByRole("button",{name:"Cancel"}).click();
  await title.filter({hasText:/cancelled/}).waitFor();
  await close();
  assert.deepEqual((await state()).meetings,d.meetings);
  await mic.click();await stage("Listening");await wait(160);
  await page.evaluate(()=>{window.oldRec=window.rec});
  await button("Cancel").click();
  const stale=asks;
  await page.evaluate(()=>window.oldRec.emit("late",true));await wait(300);assert.equal(asks,stale);
  await page.setViewportSize({width:390,height:844});
  await button("Speak").click();await stage("Listening");await wait(160);
  await page.evaluate(()=>window.rec.emit("Find the available sites",false));
  await capture("15-Mobile");
  await button("Cancel").click();await released();
  await page.setViewportSize({width:1440,height:950});
  for(let i=0;i<8;i++){
    await button("Speak").click();await stage("Listening");
    await button("Cancel").click();await released();
  }
  await button("Speak").click();await stage("Listening");await stage("Error");
  assert.match(await vx.innerText(),/silence timeout/i);
  await released();
  await button("Retry").click();await stage("Listening");
  await page.evaluate(()=>{
    Object.defineProperty(document,"hidden",{value:true,configurable:true});
    document.dispatchEvent(new Event("visibilitychange"));delete document.hidden;
  });
  await stage("Interrupted");await released();
  for(const name of ["NotAllowedError","NotFoundError"]){
    await page.evaluate(n=>window.failure=n,name);
    await mic.click();await stage("Error");await released();
    assert.match(await vx.innerText(),/denied|No microphone/);
  }
  await page.evaluate(()=>window.failure="");
  await button("Type").click();
  await search("How many clients are there?",/clients/i);
  await close();
  await page.locator(".workTools button").first().click();
  const rail=page.locator(".assistantPanel");
  await rail.waitFor();
  await rail.getByLabel("Microphone").click();
  await speak("How many clients do we have?");
  await stage("Review");
  await button("Send question").click();
  await rail.locator(".answerBox h3").filter({hasText:/clients/i}).waitFor();
  assert.equal(await page.locator(".vx").count(),1);
  await capture("16-Sidebar");
  await button("Return to calendar").click();
  await released();
  assert.equal(await page.evaluate(()=>window.overlap),0);
  assert.deepEqual(errors,[]);
  console.log("PASS",JSON.stringify({asks,partials,finals,log,overlap:0}));
  }
}finally{
  await browser?.close();
  server.kill();
}
