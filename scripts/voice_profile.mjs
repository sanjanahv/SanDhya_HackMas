// Invoked from phase3_render.mjs --profile with the same isolated server, model and mock input.
import assert from "node:assert/strict";
import fs from "node:fs";

export async function profile({page,settings,stage,button,mic,released,wait,dir}){
  await settings.click();
  await page.getByLabel("Speech output").selectOption("local");
  await page.getByLabel("Read answers aloud").check();
  await page.getByLabel("Send confident").check();
  await page.getByLabel("Idle timeout").selectOption("5");
  await page.getByTitle("Close voice").click();
  const measures=[];
  for(let i=0;i<10;i++){
    await page.evaluate(()=>{window.times={};document.querySelector('[title="Voice search"]').addEventListener("click",()=>{
      window.times.click=performance.now();
    },{once:true})});
    await mic.click();
    await stage("Speaking");
    const t=await page.evaluate(()=>({...window.times,duration:window.synthDuration*1000}));
    const row={permission:t.granted-t.click,record:t.final-t.granted,
      endpoint:t.final-t.granted-250-t.duration,asr:t.finalEnd-t.final,ask:t.askEnd-t.ask,
      synthesis:t["voice/synthesizeEnd"]-t["voice/synthesize"],play:t.playing-t["voice/synthesizeEnd"],
      afterSpeech:t.playing-t.granted-250-t.duration,total:t.playing-t.click};
    measures.push(row);
    await released();
    await button("Stop").click();
    await stage("Interrupted");
    if(i!==9)await button("Type").click();
    console.log("Turn",i+1,Math.round(row.total),"ms");
  }
  let interrupted=0;
  for(let i=0;i<50;i++){
    await button("Replay").click();
    await stage("Speaking");
    await wait(30+(i%5)*35);
    await button("Stop").click();
    await stage("Interrupted");
    if(await page.evaluate(()=>window.lastAudio.paused))interrupted++;
  }
  await button("Type").click();
  const overlap=await page.evaluate(()=>window.overlap);
  console.log("Interruptions",interrupted,"overlap",overlap);
  const noise=[];
  for(const stimulus of ["silence","fan","keys","rumble"]){
    console.log("Noise control",stimulus);
    await page.evaluate(n=>{
      window.times={};
      window.noise=n;window.quiet=n==="silence";
    },stimulus);
    await mic.click();await stage("Listening");
    await wait(5400);
    await released();
    noise.push([stimulus,await page.evaluate(()=>!!window.times.final)]);
    await page.keyboard.press("Escape");
  }
  const stats={};
  for(const k of Object.keys(measures[0])){
    const values=measures.map(r=>r[k]).sort((a,b)=>a-b);
    stats[k]=[Math.round((values[4]+values[5])/2),Math.round(values[9])];
  }
  const report={interrupted,overlap,noise,early:measures.filter(r=>r.endpoint<0).length,stats};
  console.log(JSON.stringify(report));
  fs.writeFileSync(dir+"/measurements.json",JSON.stringify({report,measures}));
  assert.equal(interrupted,50);assert.equal(overlap,0);
}
