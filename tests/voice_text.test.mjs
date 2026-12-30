import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {chunks,command,formatSpeech,narration} from "../voiceText.ts";
const prompts=JSON.parse(readFileSync(new URL("./voice_prompts.json",import.meta.url),"utf8"));

test("command grammar is anchored and does not intercept new requests",()=>{
  const expected={40:"clear",41:"stop",42:"repeat",43:"slower",44:"faster",45:"pause",46:"resume",48:"stop",49:"type",50:"end"};
  for(const [i,q] of prompts.entries())assert.equal(command(q),expected[i+1]||"",String(i+1));
  assert.equal(command("Please pause speaking."),"pause");
  assert.equal(command("stop by the property"),"");
});
test("pronounces date, time, ID, currency, dimensions and units",()=>{
  assert.equal(formatSpeech("12 January 2027"),"twelfth of January, twenty twenty seven");
  assert.equal(formatSpeech("2030-08-21T16:30"),"twenty first of August, twenty thirty, at four thirty in the afternoon");
  assert.equal(formatSpeech("4:30 PM"),"four thirty in the afternoon");
  assert.equal(formatSpeech("₹45,00,000"),"forty five lakh rupees");
  assert.equal(formatSpeech("192.60 m²"),"one hundred and ninety two point six square metres");
  assert.equal(formatSpeech("30 × 40 ft"),"thirty by forty feet");
  assert.equal(formatSpeech("BDA-083"),"B D A zero eight three");
  assert.equal(formatSpeech("80%"),"eighty percent");
  assert.equal(formatSpeech("O'Neil"),"O'Neil");
});
test("dynamic answer follows edited source and hides contact details by default",()=>{
  for(let i=1;i<=28;i++){
    const text="Visit at LX-"+String(i).padStart(4,"0")+" on 2031-02-"+String(i).padStart(2,"0")+"T11:05";
    const answer={text,query:"Appointment"};
    const old=narration(answer,false).text;
    answer.text=text.replace("11:05","18:15");
    const next=narration(answer,false).text;
    assert.notEqual(old,next);
    assert.match(next,/six fifteen in the evening/);
    assert.doesNotMatch(next,/\d/);
  }
  const a={text:"0000012345",query:"show record"};
  assert.match(narration(a,true).text,/hidden/);
  a.query="phone number";
  assert.match(narration(a,true).text,/one two three four five/);
});
test("all preview fields, conservative summaries and bounded queue",()=>{
  const a={text:"Review",preview:{items:[{name:"Sample",site:"XY-04",time:"2032-04-18T09:10",end:"2032-04-18T09:40"}]}};
  assert.match(narration(a,false).text,/Sample.*X Y zero four.*nine ten.*nine forty.*confirmation/);
  const s="Results. ".repeat(125)+"Evidence unavailable.";
  assert.match(narration({text:s},false).text,/unavailable/);
  assert.equal(chunks(s).join(""),s);
  assert(chunks(s).every(x=>x.length<=410));
  assert.equal(narration({text:"बैठकें"},false).lang,"hi");
  assert.equal(narration({text:"ಸಭೆಗಳು"},false).lang,"kn");
});
