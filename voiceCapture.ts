import { base } from "./api";

type Opt = { provider:string, language:string, sensitivity:number, silence:number, idle:number };
type Handlers = {
  started:()=>void, pending:()=>void, quality:(s:string)=>void,
  words:(s:string,final:boolean,uncertain:boolean)=>void, error:(msg:string)=>void
};
export const consent = (provider:string) =>
  sessionStorage.getItem("flow.allow."+provider)==="yes";
export function headers(provider:string,mime:string) {
  if (provider!=="local" && (!consent(provider) || !navigator.onLine))
    throw Error("Network voice is off. Select local voice or continue typing.");
  const h = {"Content-Type":mime};
  if(provider==="cloud") h["x-flow-voice-consent"]="yes";
  return h;
}

// One utterance owns all resources, including any late permission grant.
export function capture(o:Opt, level:{current:number}, h:Handlers) {
  let stream:MediaStream, ctx:AudioContext, processor:AudioNode, rec:any;
  let ended=false, finishing=false, previous="", active=false, busy=false;
  let deadline:number, browserLimit:number;
  let size=0, strong=0, last=0, sampleAt=20500, noise=.002, clipped=0;
  const pcm=new Int16Array(16000*20);
  const cancel=new AbortController(), interim=new AbortController();
  function release(){
    clearTimeout(deadline);
    level.current=0;
    processor?.disconnect();
    stream?.getTracks().forEach(track=>track.stop());
    if(ctx && ctx.state!=="closed")void ctx.close().catch(()=>{});
    ctx=null;
    interim.abort();
  }
  function abort(){
    if(ended)return;
    ended=true;
    clearTimeout(browserLimit);
    release();
    cancel.abort();
    try{rec?.abort()}catch{}
    pcm.fill(0);
  }
  function fail(msg:string){
    if(ended)return;
    abort();
    h.error(msg);
  }
  function done(text:string, uncertain:boolean){
    if(ended)return;
    if(!text.trim())return fail("No clear speech. Try again or type a question.");
    abort();
    h.words(text.trim(),true,uncertain);
  }
  async function recognize(partial:boolean){
    const provider=partial?"local":o.provider;
    const query=new URLSearchParams({language:o.language,provider,partial:String(partial)});
    const response=await fetch(base+"/api/voice/recognize?"+query,{
      method:"POST",headers:headers(provider,"application/octet-stream"),
      body:pcm.slice(0,size),signal:AbortSignal.any([(partial?interim:cancel).signal,AbortSignal.timeout(partial?6000:25000)])
    });
    if(!response.ok)throw Error("Speech service unavailable. Check the model or continue typing.");
    return response.json();
  }
  function finish(){
    if(ended || finishing)return;
    finishing=true;
    h.pending();
    if(rec){
      browserLimit=window.setTimeout(()=>fail("No final transcript. Retry or type."),3000);
      try{rec.stop()}catch{fail("Recognition stopped. Type or retry.")}
      release();
      return;
    }
    release();
    if(!active)return fail("No clear speech. Check microphone level or type.");
    recognize(false).then(r=>done(r.text,r.uncertain || size>=pcm.length || clipped>size*.02))
      .catch(()=>fail("Could not transcribe. Check the provider, language or microphone and retry."));
  }
  function frame(data:Float32Array){
    if(ended || finishing)return;
    let power=0;
    for(let i=0;i<data.length && size<pcm.length;i++){
      const s=Math.max(-1,Math.min(1,data[i]));
      power+=s*s;
      if(Math.abs(s)>.985)clipped++;
      pcm[size++]=Math.round(s*32767);
    }
    const rms=level.current=Math.sqrt(power/data.length);
    const threshold=Math.max(.004,.027-.00022*o.sensitivity,noise*2.7);
    if(rms>threshold){
      strong+=data.length;
      if(strong>=1920)active=true;
      last=size;
    }else{
      strong=Math.max(0,strong-data.length);
      if(!active)noise=Math.min(.03,noise*.94+rms*.06);
    }
    const info=clipped>size*.02?"Clipping · move away slightly":!active && size>32000?
        (noise>.01?"Background noise · try a quieter space":"Low level · speak closer"):"";
    if(previous!==info)h.quality(previous=info);
    if(size>=pcm.length || (active && size-last>=o.silence*16))return finish();
    if(!active && size>=o.idle*16000)return fail("Silence timeout. Microphone released.");
    if(!rec && active && !busy && size>=sampleAt && size-last<4000){
      busy=true;
      sampleAt=size+20800;
      recognize(true).then(r=>{
        if(!ended && !finishing && r.text)h.words(r.text,false,r.uncertain);
      }).catch(()=>{}).finally(()=>{busy=false});
    }
  }
  function browser(){
    const Engine=(window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if(!Engine)return fail("Browser recognition unavailable. Use local voice.");
    rec=new Engine();
    rec.lang=(o.language==="auto"?"en":o.language)+"-IN";
    rec.interimResults=true;
    rec.continuous=false;
    rec.onstart=()=>{};
    rec.onresult=e=>{
      if(ended)return;
      const parts=Array.from(e.results) as any[];
      const text=parts.map(r=>r[0].transcript).join(" ").trim();
      const uncertain=parts.some(r=>r[0].confidence>0 && r[0].confidence<.68);
      if(parts.length && parts.every(r=>r.isFinal))done(text,uncertain);
      else if(!finishing)h.words(text,false,uncertain);
    };
    rec.onerror=()=>fail("Browser recognition failed. Switch to local or type.");
    rec.onend=()=>fail("No final browser transcript. Retry or type.");
    rec.start(stream.getAudioTracks()[0]);
  }
  async function start(){
    if(!navigator.mediaDevices?.getUserMedia || !window.AudioContext)
      return fail("Microphone unavailable. Use localhost or HTTPS, or continue typing.");
    try{
      headers(o.provider,"application/octet-stream");
      deadline=window.setTimeout(()=>fail("Microphone permission timed out."),30000);
      ctx=new AudioContext({sampleRate:16000});
      const resumed=ctx.resume().catch(()=>{});
      stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,
        noiseSuppression:true,autoGainControl:true,channelCount:1}});
      if(ended)return release();
      stream.getAudioTracks()[0].onended=()=>fail("Microphone disconnected. Continue typing.");
      h.started();
      await resumed;
      if(ended)return;
      if(ctx.sampleRate!==16000 || ctx.state!=="running")return fail("Audio unavailable. Tap Retry or use text.");
      const source=ctx.createMediaStreamSource(stream);
      if(ctx.audioWorklet){
        const url=URL.createObjectURL(new Blob([
          "registerProcessor('mono', class extends AudioWorkletProcessor { constructor(){super();this.buf=new Float32Array(512);this.pos=0} process(inputs){const a=inputs[0]?.[0]; if(a)for(const x of a){this.buf[this.pos++]=x;if(this.pos===512){this.port.postMessage(this.buf);this.pos=0}}return true} })"
        ],{type:"text/javascript"}));
        try{await ctx.audioWorklet.addModule(url)}finally{URL.revokeObjectURL(url)}
        if(ended)return;
        const node=new AudioWorkletNode(ctx,"mono");
        node.port.onmessage=e=>frame(e.data);
        processor=node;
      }else{
        const node=ctx.createScriptProcessor(512,1,1);
        node.onaudioprocess=e=>frame(e.inputBuffer.getChannelData(0));
        processor=node;
      }
      source.connect(processor).connect(ctx.destination);
      clearTimeout(deadline);
      deadline=window.setTimeout(finish,20500);
      if(o.provider==="browser")browser();
    }catch(e){
      fail(e.name==="NotAllowedError"?"Microphone permission denied. Continue typing.":
        e.name==="NotFoundError"?"No microphone found. Connect one or type.":
        "Microphone or provider unavailable. Check permissions or type.");
    }
  }
  void start();
  return {abort,finish};
}
