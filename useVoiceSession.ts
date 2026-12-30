import {useEffect,useRef,useState} from "react";
import {capture,consent} from "./voiceCapture";
import {speak,localVoices} from "./voicePlayback";
import {command,narration} from "./voiceText";
import {api} from "./api";

export const speeds=[.75,.85,1,1.15,1.25,1.5,1.75,2];
const defaults={
  provider:"local",output:"auto",language:"en",reply:"auto",voice:"",
  volume:.85,speed:1,silence:960,sensitivity:55,idle:10,auto:false,full:false,
  interrupt:true,sound:false
};
const key="flow.voice.v3";
function initial(){
  let saved={...defaults};
  try{saved={...saved,...JSON.parse(localStorage.getItem(key)||"{}")}}catch{}
  if(!consent(saved.provider))saved.provider="local";
  if(saved.output==="cloud" && !consent("cloud"))saved.output="auto";
  saved.sound=localStorage.readAnswers==="on";
  return saved;
}
type Stage="Idle"|"Requesting permission"|"Listening"|"Transcribing"|"Understanding"|
  "Thinking"|"Speaking"|"Interrupted"|"Paused"|"Muted"|"Error"|"Offline"|"Preparing voice"|"Review";
export function useVoiceSession(callbacks){
  const current=useRef(callbacks);
  current.current=callbacks;
  const [o,prefs]=useState(initial), settings=useRef(o);
  const [stage,show]=useState<Stage>("Idle"), state=useRef<Stage>("Idle");
  const [visible,display]=useState(false), [config,configure]=useState(false);
  const [text,setText]=useState(""), [uncertain,doubt]=useState(false);
  const [note,tell]=useState(""), [track,setTrack]=useState(null);
  const [continuous,mode]=useState(false), live=useRef(false), level=useRef(0);
  const [devices,list]=useState(localVoices), [service,info]=useState<any>({});
  const generation=useRef(0), input=useRef<ReturnType<typeof capture>>(null);
  const output=useRef<ReturnType<typeof speak>>(null), answer=useRef<any>(null);
  const next=useRef<number>(0), maximum=useRef<number>(0);
  const last=useRef({text:"",at:0});
  function move(s:Stage,msg=""){state.current=s;show(s);tell(msg)}
  function halt(){
    generation.current++;
    clearTimeout(next.current);
    input.current?.abort();input.current=null;
    output.current?.stop();output.current=null;
    setTrack(null);
    if(state.current==="Thinking")current.current.cancel();
  }
  function end(){
    clearTimeout(maximum.current);
    mode(live.current=false);
  }
  function stop(s:Stage="Interrupted",msg=""){
    halt();end();move(s,msg);setText("");doubt(false);
  }
  function close(){
    stop("Idle");display(false);configure(false);
  }
  function forget(){close();answer.current=null;last.current={text:"",at:0}}
  function change(p:Partial<typeof defaults>){
    const updated=settings.current={...settings.current,...p};
    prefs(updated);
    localStorage.setItem(key,JSON.stringify(updated));
    localStorage.readAnswers=updated.sound?"on":"off";
    output.current?.adjust(updated.speed,updated.volume);
    if(p.sound===false)stop("Muted");
    else if(p.sound && state.current==="Muted")move("Idle");
  }
  function reset(){
    close();change(defaults);
    for(const p of ["browser","cloud"])sessionStorage.removeItem("flow.allow."+p);
    display(true);configure(true);
  }
  function allow(provider:string,checked:boolean){
    sessionStorage.setItem("flow.allow."+provider,checked?"yes":"no");
    if(!checked)stop("Idle");
    change({provider:!checked && o.provider===provider?"local":o.provider,
      output:!checked && o.output===provider?"auto":o.output});
  }
  function error(message:string){
    stop(navigator.onLine?"Error":"Offline",message);display(true);
  }
  function rearm(){
    move("Idle");
    if(live.current){
      const id=generation.current;
      next.current=window.setTimeout(()=>{
        if(generation.current===id && live.current && !document.hidden)listen();
      },550);
    }
  }
  function play(a=answer.current,full=settings.current.full,preview=false){
    if(!a)return stop("Idle","Ask a question before replaying.");
    halt();setText("");
    const token=generation.current;
    const script=narration(a,full);
    output.current=speak(script,settings.current,
      (s,t)=>{if(generation.current===token){setTrack(t);move(s)}},
      ()=>{
        if(generation.current!==token)return;
        setTrack(null);output.current=null;
        if(preview)move("Idle");else rearm();
      },msg=>{if(generation.current===token)error(msg)});
  }
  function pause(){
    if(state.current==="Speaking"){output.current?.pause();move("Paused")}
    else {halt();setText("");move("Paused","Microphone released.")}
  }
  function resume(){
    if(output.current){output.current.resume();move("Speaking")}
    else listen();
  }
  function submit(raw:string){
    const q=raw.trim();
    if(!q || state.current==="Thinking")return;
    const cmd=command(q);
    const pref=settings.current;
    if(cmd==="clear"){current.current.clear();return}
    if(cmd==="type"){typing("");return}
    if(cmd==="stop" && /^cancel\b/i.test(q) && answer.current?.preview){
      current.current.ask("cancel proposal");return;
    }
    if(cmd==="stop"||cmd==="end"){stop();return}
    if(cmd==="mute"){change({sound:false});return}
    if(cmd==="pause"){pause();return}
    if(cmd==="resume"){resume();return}
    if(cmd==="repeat"){play();return}
    if(cmd==="faster"||cmd==="slower"){
      const i=speeds.indexOf(pref.speed)+(cmd==="faster"?1:-1);
      change({speed:speeds[Math.max(0,Math.min(i,speeds.length-1))]});
      if(answer.current && pref.sound)play();else rearm();
      return;
    }
    const now=performance.now();
    if(q===last.current.text && now-last.current.at<1200)return stop("Idle","Duplicate ignored.");
    last.current={text:q,at:now};
    current.current.ask(q);
  }
  function typing(value=text){close();current.current.type(value)}
  function listen(){
    if(document.hidden)return;
    if(input.current || state.current==="Requesting permission")return;
    if(output.current && !settings.current.interrupt)return;
    halt();display(true);configure(false);setText("");doubt(false);
    const token=generation.current;
    move("Requesting permission");
    input.current=capture(settings.current,level,{
      started:()=>move("Listening"),quality:tell,pending:()=>move("Transcribing"),
      words(value,final,low){
        if(token!==generation.current)return;
        setText(value);doubt(low);
        if(!final)return;
        input.current=null;
        move("Understanding");
        next.current=window.setTimeout(()=>{
          if(token!==generation.current)return;
          if(low || (!settings.current.auto && !live.current))
            move("Review",low?"Please check this uncertain transcript.":"Check spelling before sending.");
          else submit(value);
        },160);
      },error
    });
  }
  function conversation(){
    if(live.current)return stop();
    stop("Idle");mode(live.current=true);
    maximum.current=window.setTimeout(()=>stop("Idle","Five-minute session ended."),300000);
    listen();
  }
  function begin(fromVoice:boolean){
    halt();
    if(!fromVoice){end();display(false)}else display(true);
    setText("");configure(false);move("Thinking");
  }
  function result(a){
    answer.current=a;move("Idle");display(false);
    if(settings.current.sound)play(a);
    else rearm();
  }
  function panel(){
    if(!config){stop("Idle");display(true);configure(true)}
    else configure(false);
  }
  useEffect(()=>{
    if(!visible && !config)return;
    let active=true;
    void api("voice/status").then(s=>{if(active)info(s)}).catch(()=>{if(active)info({offline:true})});
    return ()=>{active=false};
  },[visible,config]);
  useEffect(()=>{
    const voices=()=>list(localVoices());
    const hide=()=>{if(document.hidden && (input.current || output.current || live.current || visible))stop("Interrupted","Voice stopped while hidden.")};
    const leave=()=>{halt();end()};
    const hot=(e:KeyboardEvent)=>{
      if(e.repeat)return;
      if(e.altKey && e.code==="KeyV" && current.current.enabled){
        e.preventDefault();
        if(input.current)input.current.finish();else listen();
      }else if(e.key==="Escape" && (visible || input.current || output.current || live.current)){
        e.stopImmediatePropagation();e.preventDefault();close();
      }
    };
    window.speechSynthesis?.addEventListener("voiceschanged",voices);
    document.addEventListener("visibilitychange",hide);
    window.addEventListener("pagehide",leave);
    window.addEventListener("keydown",hot,true);
    return ()=>{
      window.speechSynthesis?.removeEventListener("voiceschanged",voices);
      document.removeEventListener("visibilitychange",hide);
      window.removeEventListener("pagehide",leave);
      window.removeEventListener("keydown",hot,true);
    };
  },[visible]);
  useEffect(()=>()=>{halt();clearTimeout(maximum.current)},[]);
  return {stage,o,change,reset,allow,continuous,conversation,level,note,track,visible,config,panel,devices,service,
    stop,close,forget,pause,resume,listen,finish:()=>input.current?.finish(),text,setText,uncertain,submit,typing,begin,result,
    sync:a=>{answer.current=a},replay:(full?:boolean)=>play(answer.current,full),error,preview:()=>play({
      text:"Welcome to FlowFiles. Your spoken answers will play at "+Math.round(o.speed*100)+" percent speed."
    },false,true),clear:()=>current.current.clear()};
}
export type Voice=ReturnType<typeof useVoiceSession>;
