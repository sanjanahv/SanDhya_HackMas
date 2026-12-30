import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import fs from "node:fs";
const tmp = process.cwd() + "/tmp/seven/fresh" + Date.now();
fs.mkdirSync(tmp, { recursive: true });
fs.copyFileSync("storage/flow.db", tmp + "/flow.db");
process.env.CHECK_URL = "http://127.0.0.1:8794/";
if (await fetch(process.env.CHECK_URL).catch(() => false))
  throw Error("Test port busy");
const server = spawn(
  ".venv/Scripts/python.exe",
  ["-m", "uvicorn", "server:app", "--port", "8794", "--log-level", "warning"],
  { env: { ...process.env, FLOW_DATA: tmp }, stdio: "inherit" },
);
try {
  for (let n = 0; n < 90; n++) {
    if (await fetch(process.env.CHECK_URL).catch(() => false)) break;
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  const response = await fetch(process.env.CHECK_URL + "api/ask", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ q: "how many projects did we complete last week" }),
  });
  const a = await response.json();
  if (a.lookupVersion !== 4 || a.kind !== "unavailable") throw Error(a.text);
  const b = await chromium.launchPersistentContext(
    process.cwd() + "/tmp/seven/browser" + Date.now(),
    {
      channel: "chrome",
      headless: true,
      args: ["--disable-gpu", "--no-proxy-server"],
    },
  );
  try {
    const p = b.pages()[0];
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    p.setDefaultTimeout(12000);
    assert.equal(process.env.CHECK_URL, "http://127.0.0.1:8794/");
    await p.goto(process.env.CHECK_URL, { waitUntil: "domcontentloaded" });
    await p.getByText("Explore demo account", { exact: true }).click();
    for (const [q, pattern] of [
      [
        "who was the last client We sold a site to",
        /Kavya Gowda.*BDA-002.*24 December 2026.*13 sold/,
      ],
      ["when did we meet her", /Kavya Gowda/],
      ["show me that property", /BDA-002/],
      ["previous client", /Recorded/],
      ["who bought the first plot", /BDA-037/],
      [
        "what is the status of the client named Dhyan",
        /No clients found for Dhyan/,
      ],
      [
        "how many projects did we complete last week",
        /doesn't have any project records/,
      ],
      [
        "what is the status of the client named Sidharth Rao",
        /No clients found/,
      ],
      [
        "what is the status of the client named Karthik Iyer",
        /Karthik Iyer.*Confirmed/,
      ],
      ["how many meetings did we complete last week", /completed meeting/],
      ["list all clients", /52 clients/],
    ]) {
      await p.fill("#query", q);
      await p.press("#query", "Enter");
      const a = p.locator(".answerBox h3");
      await a.waitFor();
      const text = await a.innerText();
      console.log(q, text);
      assert.match(text, pattern);
      if (/No clients|doesn't have/.test(text))
        assert.equal(
          await p
            .locator("article .client,article .appt,article img,article .site")
            .count(),
          0,
        );
      await p.getByTitle("Close", { exact: true }).first().click();
      await p.locator("article").waitFor({ state: "hidden" });
    }
    await p.getByTitle("Profile", { exact: true }).click();
    await p.getByText("Projects (0)", { exact: true }).click();
    await p.getByLabel("Project name").fill("North Walk");
    await p.getByLabel(/Completion date/).fill("2026-12-01");
    await p.getByRole("button", { name: "Add project" }).click();
    await p
      .getByText("North Walk · 2026-12-01", { exact: true })
      .first()
      .waitFor();
    await p.getByText("Activity history", { exact: true }).click();
    await p.getByText("projects · Completed", { exact: true }).waitFor();
    await p.getByTitle("Close", { exact: true }).first().click();
    await p.locator("article").waitFor({ state: "hidden" });
    await p.fill("#query", "which projects did we complete");
    await p.press("#query", "Enter");
    await p.locator(".answerBox h3").waitFor();
    assert.match(
      await p.locator(".answerBox h3").innerText(),
      /1 completed project.*North Walk/,
    );
    assert.deepEqual(errors, []);
    console.log("PASS live UI");
  } finally {
    await b.close();
  }
} finally {
  server.kill();
}
