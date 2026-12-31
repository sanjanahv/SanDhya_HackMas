import { chromium } from "playwright-core";
import { spawn, spawnSync } from "node:child_process";
import { strict as assert } from "node:assert";
import fs from "node:fs";
const url = "http://127.0.0.1:8789";
const python = process.env.PYTHON || (fs.existsSync(".venv/Scripts/python.exe")
  ? ".venv/Scripts/python.exe" : process.platform === "win32" ? "python" : "python3");
const prerequisite = spawnSync(python, ["-c",
  "import sqlite3; c=sqlite3.connect('file:storage/flow.db?mode=ro',uri=True); assert c.execute('select count(*) from photos').fetchone()[0] == 100, 'Gallery smoke requires the indexed 100-photo demo fixture. Run npm test for disposable workspace checks.'"
], { encoding: "utf8" });
if (prerequisite.error || prerequisite.status !== 0) {
  console.error(prerequisite.error?.message || prerequisite.stderr);
  process.exit(1);
}
const tmp = process.cwd() + "/tmp/smoke-" + Date.now();
fs.mkdirSync(tmp);
const snapshot = spawnSync(python, ["-c",
  "import sqlite3,sys; source=sqlite3.connect('file:storage/flow.db?mode=ro',uri=True); target=sqlite3.connect(sys.argv[1]); source.backup(target); target.close(); source.close()",
  tmp + "/flow.db"], { encoding: "utf8" });
if (snapshot.error || snapshot.status !== 0) {
  console.error(snapshot.error?.message || snapshot.stderr);
  process.exit(1);
}
for (let f of fs.readdirSync("storage"))
  if (!f.startsWith("flow.db") && fs.statSync("storage/" + f).isFile()) fs.copyFileSync("storage/" + f, tmp + "/" + f);
const server = spawn(
  python,
  ["-m", "uvicorn", "server:app", "--port", "8789", "--log-level", "warning"],
  { env: { ...process.env, FLOW_DATA: tmp }, stdio: "inherit" },
);
let b;
try {
  for (let i = 0; i < 50; i++) {
    if (await fetch(url + "/api/state").catch(() => false)) break;
    await new Promise((r) => setTimeout(r, 500));
  }
  b = await chromium.launchPersistentContext(tmp + "/browser", {
    channel: "chrome",
    headless: true,
    args: [
      "--disable-gpu",
      "--disable-crash-reporter",
      "--use-fake-device-for-media-stream",
      "--use-fake-ui-for-media-stream",
    ],
    viewport: { width: 1440, height: 900 },
    permissions: ["geolocation", "camera", "microphone"],
    geolocation: { latitude: 12.9788, longitude: 77.5114, accuracy: 3 },
  });
  let p = b.pages()[0];
  // The merged build requires an explicit opt-in for spoken answers.
  await p.addInitScript(()=>{
    localStorage.readAnswers="on";
    sessionStorage.setItem("flow.allow.browser","yes");
    localStorage.setItem("flow.voice.v3",JSON.stringify({provider:"browser",auto:true,output:"local"}));
  });
  p.setDefaultTimeout(9000);
  const errors = [];
  p.on("pageerror", (e) => {
    errors.push(e);
    console.log(e.message);
  });
  p.on("requestfailed", (r) => {
    if (!r.url().includes("tile/")) console.log(r.url(), r.failure());
  });
  const click = (t) => p.getByText(t, { exact: true }).first().click();
  const title = (t) => p.getByTitle(t, { exact: true }).first().click();
  await p.goto(url);
  await click("Explore demo account");
  await p.waitForTimeout(4200);
  await p.screenshot({ path: "tmp/desk.png" });
  await title("Boundary plan");
  await p.locator(".map.plan").waitFor();
  await p.locator(".center").screenshot({ path: "tmp/expand/plan.png" });
  await title("Boundary plan");
  await p.evaluate(() => {
    window.SpeechRecognition = class {
      start() {
        this.onstart();
      }
      stop() {
        this.onend();
      }
    };
  });
  await title("Voice search");
  await p.locator(".listener").waitFor();
  await p.waitForFunction(() =>
    Array.from(document.querySelectorAll(".listener i")).some(
      (el) => el.offsetHeight > 4,
    ),
  );
  await p.locator(".listener").screenshot({ path: "tmp/expand/mic.png" });
  await p.locator(".listener button").click();
  await p.locator(".listener").waitFor({ state: "hidden" });
  await p
    .locator('select[aria-label="Focus on a parcel"]')
    .selectOption("BDA-084");
  await p.waitForTimeout(900);
  await p.locator(".center").screenshot({ path: "tmp/plots/detail.png" });

  console.log(
    "pins",
    await p.locator(".refPoint").count(),
    "tiles",
    await p.locator(".leaflet-tile-loaded").count(),
  );
  assert.equal(await p.locator(".refPoint").count(), 83);
  assert.equal(await p.locator(".pin:not(.parcelTag)").count(),0);
  assert.equal(await p.locator('option[value^="BDA-"]').count(),96);
  p.setDefaultTimeout(25000);
  await p.evaluate(() => {
    window.soundStarted = 0;
    const play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () {
      this.addEventListener("playing", () => window.soundStarted++, {
        once: true,
      });
      return play.call(this);
    };
  });
  const question = async (q) => {
    await p.fill("#query", q);
    await p.press("#query", "Enter");
    await p.locator("article .answerBox").waitFor();
  };
  await question("what is the status of Kartik iyer's plot");
  assert.match(await p.locator(".answerBox h3").innerText(), /sold/i);
  assert.equal(await p.locator("article img").count(), 0);
  await p.waitForFunction(() => window.soundStarted > 0);
  await p.waitForFunction(() =>
    Array.from(document.querySelectorAll(".wave i")).some(
      (el) => el.offsetHeight > 5,
    ),
  );
  await p.locator("article").screenshot({ path: "tmp/status.png" });
  await title("Close"); await p.locator("article").waitFor({state:"hidden"});
  await question("when is my next meeting with Karthik Iyer");
  await p.locator("article .dateTile").first().waitFor();
  await p.locator("article").screenshot({ path: "tmp/meeting.png" });
  assert.equal(await p.locator("article img").count(), 0);
  await title("Close"); await p.locator("article").waitFor({state:"hidden"});
  await question("what is the status of Nisha Menon");
  assert.match(await p.locator(".answerBox").innerText(), /Nisha Menon/);
  await title("Close"); await p.locator("article").waitFor({state:"hidden"});
  await p.locator(".left .filter input").fill("Karthik");
  await p.locator(".left .client").first().click();
  await p.locator(".profileLine").getByText("Confirmed").waitFor();
  await title("Close"); await p.locator("article").waitFor({state:"hidden"});
  await p.locator(".left .filter input").fill("");
  await title("Clear");
  console.log(
    "PASS audio started, both example questions, second client, status on profile",
  );

  await click("Aditi Rao");
  await click("Edit");
  await p.locator("textarea").fill("Confirmed");
  await click("Save changes");
  await p.locator("article").waitFor({ state: "hidden" });
  await p.reload();
  await click("Aditi Rao");
  await p.getByText("Confirmed").first().waitFor();
  await title("Close"); await p.locator("article").waitFor({state:"hidden"});
  await title("Schedule meeting");
  await p.locator("article select").first().selectOption("1");
  await p.locator("article input").first().fill("Smoke meeting");
  await click("Save changes");
  await click("Smoke meeting");
  await p.locator("article").getByRole("textbox",{name:"Notes",exact:true}).fill("Verified meeting update");
  await click("Save changes");
  await p.locator("article").waitFor({ state: "hidden" });
  await click("Smoke meeting");
  assert.equal(
    await p.locator("article").getByRole("textbox",{name:"Notes",exact:true}).inputValue(),
    "Verified meeting update",
  );
  for (const [choice, status] of [
    ["Continue meeting", "Reserved"],
    ["Rejected", "Available"],
    ["Confirmed", "Sold"],
  ]) {
    await click("Done");
    await p.locator(".outcomes button").filter({ hasText: choice }).click();
    await p.locator("article").waitFor({ state: "hidden" });
    let fresh = await (await fetch(url + "/api/state")).json();
    assert.equal(fresh.sites[1].status, status);
    assert.equal(
      fresh.meetings.find((m) => m.title === "Smoke meeting").outcome,
      choice,
    );
    await click("Smoke meeting");
  }
  p.once("dialog", (d) => d.accept());
  await click("Delete");
  await p.locator("article").waitFor({ state: "hidden" });
  await p.fill(
    "#query",
    "Show me empty plots containing a large tree and a paved road",
  );
  await p.press("#query", "Enter");
  await p.locator(".result, .ff-empty").first().waitFor();
  let expected = await p
    .locator(".result img")
    .evaluateAll((list) => list.map((i) => i.src));
  await p.getByText(/lower-ranked photos/).click();
  assert.equal(await p.locator(".result").count(), 100);
  await title("Close"); await p.locator("article").waitFor({state:"hidden"});
  await p.evaluate(() => {
    window.SpeechRecognition = class {
      start() {
        const r = [{ transcript: document.querySelector("#query").value }];
        r.isFinal = true;
        this.onresult({ results: [r] });
        this.onend();
      }
    };
  });
  await title("Voice search");
  await p.locator(".result, .ff-empty").first().waitFor();
  assert.deepEqual(
    await p
      .locator(".result img")
      .evaluateAll((list) => list.map((i) => i.src)),
    expected,
  );
  await title("Close"); await p.locator("article").waitFor({state:"hidden"});
  await title("Clear");
  await click("View all");
  await p.locator("article .grid button").first().click();
  await title("Close"); await p.locator("article").waitFor({state:"hidden"});
  await title("Add photograph");
  await p.waitForFunction(
    () => document.querySelector("video")?.videoWidth > 0,
  );
  await click("Capture");
  await p.locator("canvas").waitFor();
  await p.locator("article select").first().selectOption("BDA-090");
  await p.locator("article select").last().selectOption("new");
  await p.getByPlaceholder("New client name").fill("Test contact");
  await p.locator('article input[type="tel"]').fill("0000000000");
  await p.locator('article input[type="email"]').fill("demo@example.com");
  await click("Save & index 1");
  await p.getByText(/1 indexed/).waitFor({ timeout: 30000 });
  assert.equal(
    (await (await fetch(url + "/api/state")).json()).sites[8].status,
    "Reserved",
  );
  await p.locator(".job button").click();
  await title("Upload folder");
  let f = JSON.parse(fs.readFileSync("manifest.json"))[0].file;
  await p
    .locator("article input[type=file]")
    .last()
    .setInputFiles(["test-data/" + f, "Geotagged/" + f]);
  await p.getByText(/1 ready/).waitFor();
  await p.locator("article select").first().selectOption("BDA-083");
  await p.locator("article select").last().selectOption("0");
  await click("Save & index 1");
  await p.getByText(/1 indexed/).waitFor({ timeout: 30000 });
  let after = await (await fetch(url + "/api/state")).json();
  assert.equal(after.sites[1].status, "Sold");
  assert.equal(after.sites[1].client, "1");
  assert.equal(after.photos.length, 102);
  await p.locator(".job button").click();
  await p.selectOption('select[aria-label="Focus on a parcel"]', "");
  await p.setViewportSize({ width: 390, height: 844 });
  await p.waitForTimeout(1200);
  await p.screenshot({ path: "tmp/mobile.png" });
  await p.locator("nav").getByRole("button",{name:"Clients",exact:true}).click();
  await click("Aditi Rao");
  await title("Close"); await p.locator("article").waitFor({state:"hidden"});
  await p.locator("nav").getByRole("button",{name:"Calendar",exact:true}).click();
  assert.equal(await p.locator(".days").isVisible(), true);
  assert.equal(errors.length, 0);
  console.log(
    "PASS desktop mobile, CRM persistence, calendar CRUD, search, camera, indexing, reservation",
  );
} finally {
  await b?.close();
  server.kill();
}
