// Local evidence only. Use a fresh disposable copy, including for confirmed edits.
import { chromium } from "playwright-core";
import { spawn } from "node:child_process";
import fs from "node:fs";
import assert from "node:assert/strict";

const origin = "http://127.0.0.1:8803";
const dir = fs.mkdtempSync(process.cwd()+"/tmp/nlp-ui-");
assert(fs.existsSync("tmp/v3gallery/flow.db"));
fs.cpSync("tmp/v3gallery",dir,{recursive:true});
assert(!(await fetch(origin).catch(()=>false)), "Test port in use");
const server = spawn(".venv/Scripts/python.exe", ["-m","uvicorn","server:app","--port","8803","--log-level","warning"],{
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
  page.setDefaultTimeout(18000);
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
    await page.screenshot({path:"renders/Phase2-"+name+".png"});
    console.log("Captured",name);
  }
  await search("List properties except sold ones over 150 square metres",/properties/);
  await capture("Filters");
  await close();
  await search("Compare the first two",/Comparison/);
  assert.equal(await page.locator(".compareScroll thead button").count(),2);
  await capture("Compare");
  await page.setViewportSize({width:390,height:844});
  await capture("Mobile");
  await page.setViewportSize({width:1440,height:950});
  await button("Larger").click();
  await page.getByText(/Highest recorded area/).first().waitFor();
  await page.locator("summary").filter({hasText:"Conversation ("}).first().click();
  await page.locator(".turn").first().scrollIntoViewIfNeeded();
  await capture("History");
  await button("Clear conversation").click();
  await dialog.waitFor({state:"hidden"});
  await search("Which one is larger?",/which|select|choose/i);
  await close();
  await search("What is the status of the client named Zorivo Talden?",/No clients/);
  await capture("Unknown");
  await close();
  await search("Is Kartik Ayer confirmed?",/Did you mean/);
  await capture("Suggestion");
  await page.locator(".turnActions button").first().click();
  await page.locator(".answerBox h3").filter({hasText:"Confirmed"}).waitFor();
  await page.locator("summary").filter({hasText:"View supporting records"}).first().click();
  await page.locator(".sourceRecord").first().waitFor();
  await capture("Sources");
  await close();
  await search("ಕಾರ್ತಿಕ್ ಅವರ ಪ್ರಾಪರ್ಟಿ ಸ್ಥಿತಿ ಏನು?",/[\u0c80-\u0cff]/);
  await capture("Kannada");
  await close();
  await search("कार्तिक के साथ मेरी अगली मीटिंग कब है?",/[\u0900-\u097f]/);
  await capture("Hindi");
  await close();
  await search("How many sites were sold this month compared with last month?",/versus/);
  await capture("Sales");
  await close();
  const person=d.clients.find(c=>d.sites.filter(t=>["Enquiry","Continue meeting","Confirmed"].includes(t.interests[c.id])).length===1);
  const date=new Date(Date.now()+86400000*120).toISOString().slice(0,10);
  const proposal="Schedule a meeting with "+person.name+" on "+date+" at 2 pm";
  await search(proposal,/Review/);
  await capture("Preview");
  await button("Edit").click();
  await page.getByLabel("Start time").fill("15:30");
  await button("Update preview").click();
  await page.locator(".scheduleReview time").filter({hasText:"15:30"}).waitFor();
  await button("Cancel").click();
  await title.filter({hasText:"cancelled"}).waitFor();
  assert.equal((await state()).meetings.length,d.meetings.length);
  await close();
  await search(proposal,/Review/);
  await button("Confirm").click();
  await title.filter({hasText:"Saved"}).waitFor();
  assert.equal((await state()).meetings.length,d.meetings.length+1);
  await close();
  await search("Show photographs with a car",/photographs/);
  await page.locator(".result").first().waitFor();
  await close();
  await search("Show similar photographs",/similar/i);
  await page.locator(".result").first().waitFor();
  await capture("Visual");
  assert.deepEqual(errors,[]);
  console.log("PASS local browser, scope, mobile, keyboard, edits, cancel and confirm");
} finally {
  await browser?.close();
  server.kill();
}
