// Launch against the disposable reindexed gallery. Never upload the resulting images.
import { chromium } from "playwright-core";
import { spawn } from "node:child_process";
import fs from "node:fs";
import assert from "node:assert/strict";

const origin = "http://127.0.0.1:8798";
const dir = process.cwd() + "/tmp/v3gallery";
assert(fs.existsSync(dir + "/flow.db"));
assert(!(await fetch(origin).catch(() => false)), "Test port in use");
const server = spawn(".venv/Scripts/python.exe", ["-m","uvicorn","server:app","--port","8798","--log-level","warning"],{
  stdio:"inherit",env:{...process.env,FLOW_DATA:dir, FLOW_MODE:"demo", PYTHON_DOTENV_DISABLED:"1",
    OPENAI_API_KEY:"",FLOW_CLOUD_DAILY_CALLS:"0",GOOGLE_CLIENT_ID:"",GOOGLE_MAPS_BROWSER_KEY:"",GEOCODING_KEY:""}
});
let browser;
try {
  for (let i=0;i<90;i++) {
    if (await fetch(origin).catch(()=>false)) break;
    await new Promise(resolve=>setTimeout(resolve,500));
  }
  const state = await (await fetch(origin+"/api/state")).json();
  assert(!state.cloudReady && state.photos.every(p=>p.features?.version));
  browser=await chromium.launchPersistentContext(process.cwd()+"/tmp/v3chrome-"+Date.now(),{
    headless:true,channel:"chrome",args:["--disable-gpu","--disable-crash-reporter"],
    viewport:{width:1440,height:950},reducedMotion:"reduce"
  });
  await browser.route("**/*",r=>r.request().url().startsWith(origin+"/") ? r.continue() : r.abort());
  const page=browser.pages()[0];
  page.setDefaultTimeout(18000);
  const errors=[];
  page.on('pageerror', e=>errors.push(e.name));
  await page.goto(origin);
  await page.getByText("Explore demo account",{exact:true}).click();
  const search=async q=>{
    await page.fill("#query",q);
    await page.press("#query","Enter");
    await page.getByRole("dialog").waitFor();
  };
  const close=async()=>{
    await page.getByTitle("Close",{exact:true}).first().click();
    await page.locator("article").waitFor({state:"hidden"});
  };
  fs.mkdirSync("renders",{recursive:true});
  await search("Show me photographs with a car");
  await page.locator(".result").first().waitFor();
  await page.getByText("Why this matched",{exact:true}).first().click();
  await page.waitForTimeout(700);
  console.log('Car results',await page.locator('.result').count());
  await page.screenshot({path:"renders/Phase1-Desktop.png"});
  await page.setViewportSize({width:390,height:844});
  await page.waitForTimeout(450);
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.screenshot({path:"renders/Phase1-Mobile.png"});
  await page.locator(".result").first().click();
  await page.getByText("Inspect detected regions").click();
  await page.locator(".ff-region").first().waitFor();
  await page.waitForTimeout(400);
  await page.screenshot({path:"renders/Phase1-Regions.png"});
  await close();
  await search("Show me a plot with a purple helicopter");
  await page.locator(".ff-empty").waitFor();
  await page.screenshot({path:"renders/Phase1-Empty.png"});
  assert.deepEqual(errors,[]);
  console.log("PASS offline UI, search, evidence, overlays, abstention");
} finally {
  await browser?.close();
  server.kill();
}
