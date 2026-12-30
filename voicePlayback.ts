import { base } from "./api";
import { headers } from "./voiceCapture";
import { decodeTrack, type Track } from "./Waveform";
import { chunks } from "./voiceText";

export function localVoices(){
  return (window.speechSynthesis?.getVoices() || []).filter(v=>v.localService && /^(en|kn|hi)\b/i.test(v.lang))
    .sort((a,b)=>score(b)-score(a));
}
function score(v:SpeechSynthesisVoice){
  return Number(/-IN$/i.test(v.lang))*2 + Number(/female|heera|veena|zira|hazel|samantha/i.test(v.name));
}

export function speak(script:{text:string,lang:string}, o, status, done, fail){
  const ctrl=new AbortController();
  let disposed=false, track:Track=null, utter:SpeechSynthesisUtterance;
  let url="", timer:number, rate=o.speed, volume=o.volume;
  const queue=chunks(script.text);
  function clean(){
    clearTimeout(timer);
    if(track){
      track.audio.onended=track.audio.onerror=null;
      track.audio.pause();
      track.audio.removeAttribute("src");
      track.audio.load();
      track=null;
    }
    if(url)URL.revokeObjectURL(url);
    url="";
    if(utter){
      utter.onend=utter.onerror=utter.onstart=null;
      utter=null;
      window.speechSynthesis.cancel();
    }
  }
  function stop(){
    disposed=true;
    ctrl.abort();
    queue.length=0;
    clean();
  }
  function error(msg="Audio unavailable. Your answer is still on screen."){
    if(disposed)return;
    stop();
    fail(msg);
  }
  function device(text:string,voice:SpeechSynthesisVoice){
    utter=new SpeechSynthesisUtterance(text);
    utter.voice=voice;
    utter.lang=voice.lang;
    utter.volume=volume;
    utter.rate=rate;
    utter.onstart=()=>{clearTimeout(timer);status("Speaking",null)};
    utter.onend=()=>{utter=null;void next()};
    utter.onerror=()=>error();
    timer=window.setTimeout(()=>error(),9000);
    speechSynthesis.speak(utter);
  }
  async function next(){
    if(disposed)return;
    clean();
    const text=queue.shift();
    if(!text){stop();done();return}
    status("Preparing voice",null);
    const devices=localVoices().filter(v=>v.lang.toLowerCase().startsWith(script.lang));
    const selected=devices.find(v=>v.voiceURI===o.voice) || devices[0];
    if(o.output!=="cloud" && (script.lang!=="en" || o.output==="device" ||
       (o.output==="auto" && selected && score(selected)===3))){
      if(selected)return device(text,selected);
      if(script.lang!=="en")return error("No matching local voice. Read the text or choose English replies.");
    }
    try{
      const provider=o.output==="cloud"?"cloud":"local";
      const r=await fetch(base+"/api/voice/synthesize",{method:"POST",
        headers:headers(provider,"application/json"),body:JSON.stringify({text,provider}),
        signal:AbortSignal.any([ctrl.signal,AbortSignal.timeout(22000)])});
      if(!r.ok)throw Error();
      const blob=await r.blob();
      if(disposed)return;
      const audio=new Audio();
      track={audio};
      audio.src=url=URL.createObjectURL(blob);
      audio.preservesPitch=true;
      audio.defaultPlaybackRate=rate;
      audio.playbackRate=rate;
      audio.volume=volume;
      audio.onended=()=>void next();
      audio.onerror=()=>error();
      void decodeTrack(track,blob).catch(()=>{});
      await audio.play();
      if(!disposed && audio===track?.audio && !audio.paused)status("Speaking",track);
    }catch{
      if(!disposed && o.output==="auto" && selected){clean();device(text,selected)}
      else error("Could not play audio. Tap Replay or read the answer.");
    }
  }
  void next().catch(()=>error());
  return {stop,
    pause(){if(track)track.audio.pause();else if(utter)speechSynthesis.pause()},
    resume(){if(track)void track.audio.play().catch(()=>error());else if(utter)speechSynthesis.resume()},
    adjust(speed:number,gain:number){
      rate=speed;volume=gain;
      if(track){track.audio.playbackRate=speed;track.audio.volume=gain}
    }
  };
}
