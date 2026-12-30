// Pure transformations shared by playback, transcript editing and offline evaluation.
const ones = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(" ");
const tens = "zero ten twenty thirty forty fifty sixty seventy eighty ninety".split(" ");
const months = "January February March April May June July August September October November December".split(" ");
const digits = (s: string) => [...s].filter(c => /\d/.test(c)).map(c => ones[+c]).join(" ");

function integer(n: number): string {
  if (n < 20) return ones[n];
  if (n < 100) return tens[Math.floor(n / 10)] + (n % 10 ? " " + ones[n % 10] : "");
  for (const [unit, word] of [[10000000,"crore"],[100000,"lakh"],[1000,"thousand"],[100,"hundred"]] as const) {
    if (n >= unit) return integer(Math.floor(n / unit)) + " " + word +
      (n % unit ? (n % unit < 100 ? " and " : " ") + integer(n % unit) : "");
  }
}
function number(s: string) {
  const [whole, decimal=""] = s.replaceAll(",","").split(".");
  const part = decimal.replace(/0+$/,"");
  return (whole.length > 10 || /^0\d/.test(whole) ? digits(whole) : integer(+whole)) +
    (part ? " point " + digits(part) : "");
}
function ordinal(n:number) {
  const forms = {one:"first",two:"second",three:"third",five:"fifth",eight:"eighth",nine:"ninth",twelve:"twelfth",twenty:"twentieth",thirty:"thirtieth"};
  return integer(n).replace(/\w+$/, w=>forms[w] || w+"th");
}
function day(d:string, m:string, y:string) {
  const year = +y >= 2010 && +y < 2100 ? "twenty " + integer(+y % 100) : number(y);
  return ordinal(+d) + " of " + m + ", " + year;
}
function time(h:string,m:string,ap?:string) {
  const hour = ap ? (+h%12 + (/p/i.test(ap)?12:0)) : +h;
  if (hour===12 && +m===0) return "noon";
  if (!hour && +m===0) return "midnight";
  return integer(hour%12 || 12) + (+m ? " " + (+m<10 ? "oh " : "") + integer(+m) : "") +
    (hour<12 ? " in the morning" : hour<17 ? " in the afternoon" : hour<21 ? " in the evening" : " at night");
}

export function formatSpeech(value:string, language="en", phone=false) {
  let text = value.replace(/https?:\/\/\S+|\b[0-9a-f]{24,}\b/gi, "")
    .replace(/[*_#"~\x60{}\[\]]/g," ").replace(/[·•|—]+/g,", ").replace(/\s+/g," ").trim();
  const stash:string[] = [];
  const keep = (s:string) => String.fromCharCode(0xe000+stash.push(s)-1);
  text=text.replace(/[\uE000-\uF8FF]/g,"")
    .replace(/\b([A-Za-z]{2,10})-(\d+)\b/g,(_,prefix,id)=>keep([...prefix.toUpperCase()].join(" ")+" "+digits(id)))
    .replace(/(?<![\d-])(?:\+?\d{1,3}[ -])?\d{5}[ -]?\d{5}(?!\d)/g,s=>keep(phone?digits(s):"contact number hidden"));
  if (language==="en") {
    text=text.replace(/\b(\d{4})-(\d\d)-(\d\d)(?:T(\d\d):(\d\d)(?::\d\d)?)?/g,
      (s,y,m,d,h,mm)=>+d>0 && +d<=31 && months[+m-1] ? keep(day(d,months[+m-1],y)+(h?", at "+time(h,mm):"")) : s)
      .replace(new RegExp("\\b(\\d{1,2}) ("+months.join("|")+") (\\d{4})\\b","gi"),
        (s,d,m,y)=>+d>0 && +d<=31 ? keep(day(d,m,y)) : s)
      .replace(/\b(\d{1,2}):([0-5]\d)(?:\s*([ap]m))?\b/gi,(_,h,m,a)=>keep(time(h,m,a)))
      .replace(/₹\s*([\d,]+(?:\.\d+)?)/g,(_,v)=>keep(number(v)+" rupees"))
      .replace(/(\d)\s*[x×]\s*(?=\d)/gi,"$1 by ")
      .replace(/(\d)\s*(?:m²|sq\.?\s*m\b)/gi,"$1 square metres")
      .replace(/(\d)\s*(?:ft²|sq\.?\s*ft\b)/gi,"$1 square feet")
      .replace(/\bft\b/gi,"feet").replace(/%/g," percent")
      .replace(/\b(?:BDA|BBMP|INR|CRM)\b/g,s=>[...s].join(" "))
      .replace(/\b\d+(?:\.\d+)?\b/g,number);
  }
  return text.replace(/[\uE000-\uF8FF]/g,c=>stash[c.charCodeAt(0)-0xe000]).replace(/\s+,/g,",").trim();
}

export function narration(answer:any, full:boolean) {
  let value=answer.text || "";
  if (answer.preview) {
    value += " "+answer.preview.items.map(r=>[r.name,r.site,r.time,"until",r.end].join(", ")).join(". ")+
      ". Review the details and use the confirmation button to save.";
  } else if (answer.comparison && (full || /comparison/i.test(value))) {
    value += " "+answer.comparison.map(r=>[r.id,r.status,r.area==null?"":r.area+" m²",full?r.location:""].filter(Boolean).join(", ")).join(". ");
  } else if (!full && value.length>310 && !/unverified|unknown|uncertain|unavailable|undated|incomplete|missing|estimate|excluded|only|possible/i.test(value)) {
    const first=value.match(/^.{12,235}?[.!?](?=\s)/s);
    if(first) value=first[0]+" More details are on screen.";
  }
  const lang=/[\u0c80-\u0cff]/.test(value)?"kn":/[\u0900-\u097f]/.test(value)?"hi":"en";
  const contact=/\b(?:contact|phone|mobile|telephone|call number)\b/i.test(answer.query || "");
  return {text:formatSpeech(value,lang,contact),lang};
}

export function chunks(text:string) {
  const parts:string[]=[];
  while(text.length>410){
    let n=text.slice(0,410).lastIndexOf(". ");
    if(n<80)n=text.lastIndexOf(" ",405);
    if(n<1)n=405;
    parts.push(text.slice(0,n+1));
    text=text.slice(n+1);
  }
  if(text.trim())parts.push(text);
  return parts;
}

export function command(raw:string) {
  const t=raw.trim().toLowerCase().replace(/[.!?]+$/,"").replace(/^(please|kindly) /,"").replace(/ please$/,"");
  for(const [key,rx] of Object.entries({
    end:/^(stop|end|exit|quit) (listening|conversation|voice|voice mode)$/,
    clear:/^(clear|reset) (this |the |our )?(conversation|chat|context)$/,
    type:/^(switch|go)( back)? to (text|typing)$/,
    repeat:/^(repeat|replay)( (that|it|the answer))?$/,
    pause:/^(pause|hold on)( speaking| listening)?$/,
    resume:/^(continue|resume)( speaking| listening)?$/,
    stop:/^(stop|stop speaking|be quiet|silence|cancel that)$/,
    slower:/^(speak |talk |go )?(slower|more slowly)$/,
    faster:/^(speak |talk |go )?(faster|more quickly)$/,
    mute:/^mute( voice| speech)?$/,
  })) if(rx.test(t))return key;
  return "";
}
