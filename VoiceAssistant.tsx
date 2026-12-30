import React from "react";
import { Mic, Pause, Play, RotateCcw, SlidersHorizontal, Square, Volume2, VolumeX, X, AudioLines, Keyboard } from "lucide-react";
import { Waveform } from "./Waveform";
import { type Voice, speeds } from "./useVoiceSession";
import { consent } from "./voiceCapture";
import "./voice.css";

function Transcript({v,data}:{v:Voice,data:any}){
  const terms:string[]=[...data.clients.map(c=>c.name),...data.sites.flatMap(s=>[s.id,...s.name.split(",")])];
  const entries=[...new Set(terms.map(x=>x.trim()).filter(x=>x.length>2))].sort((a,b)=>b.length-a.length);
  const matches=entries.filter(s=>v.text.toLowerCase().includes(s.toLowerCase()));
  const pattern=matches.length && new RegExp("("+matches.map(s=>s.replace(/[.*+?^$/{}()|[\]\\]/g,"\\$&")).join("|")+")","gi");
  const review=v.stage==="Review";
  return <div className="vxWords">
    <small>{review?"Final transcript":v.stage==="Understanding"?"Finalizing":"Interim"}{v.uncertain?" · Check wording":""}</small>
    {!review ? <p>{pattern?v.text.split(pattern).map((s,i)=>i%2?<mark key={i}>{s}</mark>:s):v.text}</p> :
      <form onSubmit={e=>{e.preventDefault();v.submit(v.text)}}>
        <textarea aria-label="Edit transcript" maxLength={450} value={v.text} rows={2}
          onChange={e=>v.setText(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.nativeEvent.isComposing){
            e.preventDefault();v.submit(v.text)}}}/>
        {!!matches.length && <small>In records · {matches.slice(0,4).join(" · ")}</small>}
        <button type="submit" className="vxGo" disabled={!v.text.trim()}>Send question</button>
      </form>}
  </div>
}

function Settings({v}:{v:Voice}){
  const {o,change,devices,service}=v;
  const langs=<><option value="auto">Automatic</option><option value="en">English</option>
    <option value="kn">ಕನ್ನಡ · Kannada</option><option value="hi">हिन्दी · Hindi</option></>;
  const cloud=service.cloud?.startsWith("Configured");
  return <div className="vxSettings">
    <strong>Voice settings</strong>
    <small>Local voice uses this FlowFiles server. AI-generated speech can be heard by others.</small>
    <div className="vxPair">
      <label>Recognize<select value={o.language} onChange={e=>change({language:e.target.value})}>{langs}</select></label>
      <label>Reply in<select value={o.reply} onChange={e=>change({reply:e.target.value})}>{langs}</select></label>
      <label>Speech input<select value={o.provider} onChange={e=>change({provider:e.target.value})}>
        <option value="local">Local · Whisper</option>
        <option value="browser" disabled={!consent("browser")}>Browser · network</option>
        <option value="cloud" disabled={!consent("cloud")||!cloud}>OpenAI · cloud</option>
      </select></label>
      <label>Speech output<select value={o.output} onChange={e=>change({output:e.target.value})}>
        <option value="auto">Local · preferred</option>
        <option value="local">Piper · US English</option>
        <option value="device">Device voice</option>
        <option value="cloud" disabled={!consent("cloud")||!cloud}>OpenAI · cloud</option>
      </select></label>
    </div>
    {o.provider==="browser" && <small>Automatic uses Indian English in browser mode. Select Hindi or Kannada explicitly.</small>}
    {service.local===false && <small>Local recognition model unavailable. See Voice setup or use text.</small>}
    <label>Local device voice<select value={o.voice} onChange={e=>change({voice:e.target.value,output:"device"})}>
      <option value="">{devices.length?"Match reply language":"None detected · Piper for English"}</option>
      {devices.map(d=><option value={d.voiceURI} key={d.voiceURI}>{d.name} · {d.lang}</option>)}
    </select></label>
    <div className="vxPair">
      <label>Speech speed<select value={o.speed} onChange={e=>change({speed:+e.target.value})}>
        {speeds.map(s=><option key={s} value={s}>{s.toFixed(2)}×</option>)}</select></label>
      <label>Volume · {Math.round(o.volume*100)}%<input type="range" min="0" max="1" step=".05" value={o.volume}
        onChange={e=>change({volume:+e.target.value})}/></label>
      <label>Sensitivity · {o.sensitivity}<input type="range" min="1" max="100" value={o.sensitivity}
        onChange={e=>change({sensitivity:+e.target.value})}/></label>
      <label>End pause · {o.silence} ms<input type="range" min="480" max="2400" step="80" value={o.silence}
        onChange={e=>change({silence:+e.target.value})}/></label>
      <label>Idle timeout<select value={o.idle} onChange={e=>change({idle:+e.target.value})}>
        {[5,10,15,20].map(t=><option key={t} value={t}>{t} seconds</option>)}</select></label>
      <label>Spoken answer<select value={Number(o.full)} onChange={e=>change({full:!!+e.target.value})}>
        <option value="0">Summary</option><option value="1">Full answer</option></select></label>
    </div>
    {Object.entries({sound:"Read answers aloud",auto:"Send confident final transcripts automatically",interrupt:"Allow microphone interruption"}).map(([k,label])=>
      <label key={k}><input type="checkbox" checked={o[k]} onChange={e=>change({[k]:e.target.checked})}/>{label}</label>)}
    <details><summary>Network voice · this tab only</summary>
      <small>{service.cloud || "Cloud unavailable"} · Cloud sends final audio or answer text, may include private details and can incur charges. Provider retention applies. Only send authorized data.</small>
      <label><input type="checkbox" disabled={!cloud && !consent("cloud")} checked={consent("cloud")} onChange={e=>v.allow("cloud",e.target.checked)}/>Allow OpenAI voice</label>
      <label><input type="checkbox" checked={consent("browser")} onChange={e=>v.allow("browser",e.target.checked)}/>Allow browser recognition to send audio to its provider</label>
      <small>Select a provider above after opting in. Local interim processing only.</small>
    </details>
    <div className="vxRow"><button onClick={v.preview}><Play/>Preview voice</button><button onClick={v.reset}>Reset preferences</button></div>
  </div>;
}

export function VoiceAssistant({v,data,inline=false}:{v:Voice,data:any,inline?:boolean}){
  const {o,stage}=v;
  const recording=stage==="Listening", paused=stage==="Paused", speaking=stage==="Speaking";
  const active=["Listening","Requesting permission","Transcribing","Understanding","Thinking","Speaking","Preparing voice","Paused"].includes(stage);
  const network=o.provider!=="local" || o.output==="cloud";
  const mode=!navigator.onLine?"Offline":network?(o.provider==="browser"?"Browser network":"Cloud-assisted voice"):"Local voice";
  return <section className={"vx "+(inline?"vxInline":"vxDock")} aria-label="Voice assistant">
    <div className="vxRow vxHead">
      <div className="vxTitle"><AudioLines/><div><strong role="status">{stage}{v.continuous?" · Conversation":""}</strong>
        <small>{mode} · {o.speed}× · AI-generated</small></div></div>
      <button title={o.sound?"Mute spoken answers":"Enable spoken answers"} aria-pressed={o.sound} onClick={()=>v.change({sound:!o.sound})}>{o.sound?<Volume2/>:<VolumeX/>}</button>
      <button title="Voice settings" aria-expanded={v.config} onClick={v.panel}><SlidersHorizontal/></button>
      {!inline && <button title="Close voice" onClick={v.close}><X/></button>}
    </div>
    {recording && <div className="listener">
      <strong>Mic on</strong><Waveform mic={v.level}/><button onClick={v.finish}>Finish</button>
    </div>}
    {(speaking||paused) && v.track && <Waveform track={v.track}/>}
    {v.note && <small role="status">{v.note}</small>}
    {(v.text || stage==="Review") && <Transcript v={v} data={data}/>}
    <div className="vxRow">
      {!recording && !paused && (!active || o.interrupt) && stage!=="Requesting permission" &&
        <button className="vxGo" title="Alt + V" onClick={v.listen}><Mic/>{active?"Interrupt":stage==="Review"||stage==="Error"?"Retry":"Speak"}</button>}
      {(speaking || (v.continuous && recording)) && <button onClick={v.pause}><Pause/>Pause</button>}
      {paused && <button onClick={v.resume}><Play/>Resume</button>}
      {(active || v.continuous || stage==="Review") && <button onClick={()=>v.stop()}><Square/>{recording?"Cancel":"Stop"}</button>}
      {inline && !active && stage!=="Review" && <>
        <button onClick={()=>v.replay()}><RotateCcw/>Replay</button>
        <button onClick={()=>v.replay(!o.full)}>{o.full?"Read summary":"Read full answer"}</button>
      </>}
      {!active && !v.continuous && stage!=="Review" && <button onClick={v.conversation}>Start conversation</button>}
      <button onClick={()=>v.typing()}><Keyboard/>Type</button>
      {v.continuous && <button onClick={v.clear}>Clear conversation</button>}
    </div>
    {(!inline || v.continuous || v.config) && <small>Mic permission required · 20 s per turn. Conversation auto-sends final turns for up to 5 minutes. Esc stops voice.</small>}
    {v.config && <Settings v={v}/>}
  </section>
}
