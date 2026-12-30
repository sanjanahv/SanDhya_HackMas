import { chromium } from "playwright-core";
import { spawn } from "node:child_process";
import { strict as assert } from "node:assert";
import fs from "node:fs";
fs.mkdirSync("tmp/elite", { recursive: true });
const url = "http://127.0.0.1:8797";
const tmp = process.cwd() + "/tmp/smoke-" + Date.now();
fs.mkdirSync(tmp);
fs.copyFileSync("storage/flow.db", tmp + "/flow.db");
for (let f of fs.readdirSync("storage"))
  if (!f.startsWith("flow.db") && fs.statSync("storage/" + f).isFile()) fs.copyFileSync("storage/" + f, tmp + "/" + f);
const server = spawn(
  ".venv/Scripts/python.exe",
  ["-m", "uvicorn", "server:app", "--port", "8797", "--log-level", "warning"],
  { env: { ...process.env, FLOW_DATA: tmp }, stdio: "inherit" },
);
let b;
try {
  for (let i = 0; i < 120; i++) {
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
  p.setDefaultTimeout(20000);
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
  await p.screenshot({ path: "tmp/elite/desktop.png" });

  await p.locator(".reel button").first().hover();
  await p.locator(".refPoint.match").first().waitFor();
  assert.equal(await p.locator(".refPoint.match").count(), 1);
  await title("Confirmed clients");
  assert.ok((await p.locator(".people .client").count()) > 0);
  assert.equal(
    await p.locator(".people .client").count(),
    await p.locator(".people .client").filter({ hasText: "Confirmed" }).count(),
  );
  await title("All clients");
  await title("Next photos");
  await p.waitForFunction(
    () => document.querySelector(".reel").scrollLeft > 50,
  );
  await title("Previous photos");
  await p.keyboard.press("Control+k");
  await p.locator(".suggest").waitFor();
  await p.fill("#query", "Karthik");
  await p.keyboard.press("ArrowDown");
  await p.waitForTimeout(450);
  await p.screenshot({ path: "tmp/elite/palette.png" });
  await p.keyboard.press("Enter");
  await p.locator("article .answerBox").waitFor();
  assert.match(await p.locator(".answerBox h3").innerText(), /Karthik Iyer/);
  await title("Close");
  await p.locator("article").waitFor({ state: "hidden" });
  await title("Clear");
  await p.locator(".parcelTag").first().waitFor();
  await p.waitForTimeout(800);
  await p.screenshot({ path: "tmp/elite/focused.png" });
  await p.emulateMedia({ reducedMotion: "reduce" });
  for (const width of [1152, 1024, 768, 390, 320]) {
    await p.setViewportSize({ width, height: 840 });
    await p.waitForTimeout(500);
    console.log(
      width,
      await p.evaluate(() => document.documentElement.scrollWidth),
    );
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    if (width === 390) await p.screenshot({ path: "tmp/elite/phone.png" });
  }
  await p.locator(".reel button").first().click();
  await p.locator("article").waitFor();
  await title("Close");
  await p.locator("article").waitFor({ state: "hidden" });
  assert.equal(errors.length, 0);
  console.log(
    "PASS filters, dock paging, keyboard autocomplete, phone sizing, reduced motion",
  );
} finally {
  await b?.close();
  server.kill();
}
