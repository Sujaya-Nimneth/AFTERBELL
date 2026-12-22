import { createRequire } from "node:module";
import { existsSync } from "node:fs";
import assert from "node:assert/strict";
const require = createRequire(
  new URL("../apps/web/package.json", import.meta.url),
);
const { chromium } = require("playwright");
const browser = await chromium.launch({
  channel: existsSync("/Applications/Google Chrome.app")
    ? "chrome"
    : "chromium",
});
const root = "http://127.0.0.1:3000";
try {
  const page = await browser.newPage({
    viewport: { width: 1280, height: 800 },
  });
  page.setDefaultTimeout(7000);
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  page.on("console", (msg) => {
    if (msg.type() === "error")
      errors.push(msg.location().url + " " + msg.text());
  });
  const button = (name) => page.getByRole("button", { name, exact: true });
  const click = (name) => button(name).click();
  const visible = (text) =>
    page.getByText(text, { exact: true }).first().waitFor();
  const shot = async (name) => {
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({
      fullPage: true,
      path: "test-results/" + name + ".png",
      animations: "disabled",
    });
  };
  const snapshot = async () =>
    (await page.request.get(root + "/api/snapshot")).json();
  const checkWidth = async () => {
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
  };
  await page.goto(root + "/lab");
  const original = await snapshot();
  await visible("c2 · A · buy 7 @ $101.00");
  await click("Step");
  await visible("Buyer receives exactly the filled quantity");
  await visible("B.freeShares · 3 expected / 7 observed");
  assert.equal(await page.locator(".phantoms i").count(), 4);
  assert.match(await page.locator(".broken").innerText(), /14\s*\+4 excess/);
  await shot("phantoms");
  await page.getByText("Why did this fail?").click();
  await page
    .getByText(/Requested-credit mutation · Counterexample/)
    .first()
    .click();
  assert.match(
    await page.locator(".why pre").first().innerText(),
    /returns-clause-buyer_credit/,
  );
  await shot("evidence");
  await click("Cancel on correct branch");
  assert.match(
    await page.getByRole("table", { name: "Correct balances" }).innerText(),
    /\$700\.00/,
  );
  await click("Back");
  await click("Back");
  await click("Jump to first divergence");
  await visible("Buyer receives exactly the filled quantity");
  await page.setViewportSize({ width: 390, height: 844 });
  await checkWidth();
  await shot("phantoms-mobile");
  await page.setViewportSize({ width: 1280, height: 800 });
  await click("Reset lab");
  await visible("Opening balances");
  for (const id of ["cash", "partial", "priority", "negative", "release"]) {
    await page.getByLabel("Fault", { exact: true }).selectOption(id);
    await click("Jump to first divergence");
    await page.locator(".broken").waitFor();
  }
  assert.deepEqual(await snapshot(), original);
  await page.goto(root + "/replay");
  const metrics = page.getByRole("table", { name: "Comparison" });
  await visible("Book at 09:40:59");
  await click("Shock");
  await page.getByText(/Public valuation signal/).waitFor();
  await click("Next event");
  await page
    .locator("h3")
    .filter({ hasText: /maker-1 withdrew 22 bid/ })
    .waitFor();
  await click("Trigger · t181");
  await page
    .locator("h3")
    .filter({ hasText: /16 @ \$92.89/ })
    .waitFor();
  await visible("Halted until 09:42:00 · 181 trades");
  await page.getByLabel("Historical account").selectOption("institution-1");
  await shot("trigger");
  await click("Next event");
  await visible("#758 · Halt · t181 until 09:42:00");
  await click("Next event");
  await visible("#759 · bot444 release · HALT");
  await click("Previous event");
  await visible("#758 · Halt · t181 until 09:42:00");
  await click("− Command");
  await click("+ Command");
  await page
    .locator("h3")
    .filter({ hasText: /#753 · institution-1/ })
    .waitFor();
  assert.equal(
    await page.getByLabel("Historical account").inputValue(),
    "institution-1",
  );
  await click("Reopen");
  await visible("Book at 09:42:00");
  await page.getByLabel("Checkpoint", { exact: true }).selectOption("600");
  await visible("Book at 09:40:00");
  await page.getByLabel("Replay speed").selectOption("20");
  await click("Play");
  await page.waitForFunction(
    () => document.querySelector(".timecode").textContent > "09:40:00",
  );
  await click("Pause");
  await click("Before shock · 09:40:59");
  await visible("Book at 09:40:59");
  await click("Compare without halt");
  await visible("State hashes differ");
  assert.match(
    await metrics.innerText(),
    /\$96\.97[\s\S]*852\s+208[\s\S]*\$97\.81[\s\S]*857\s+215/,
  );
  await shot("halt-comparison");
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByText("Export alternative").click(),
  ]);
  await click("First different event · #753");
  await page
    .locator("h3")
    .filter({ hasText: /#753 · institution-1/ })
    .waitFor();
  await click("Before shock · 09:40:59");
  await page.getByLabel("Intervention").selectOption("unchanged");
  await click("Fork here");
  await visible("Identical event histories");
  await visible("State hashes match");
  await click("Alternative");
  await click("Before shock · 09:40:59");
  await page.getByText("Visitor orders · alternative only").click();
  await page.getByLabel("Limit $").fill("1");
  await click("Submit to alternative");
  await page
    .getByText(/Visitor · .*1 open/)
    .first()
    .waitFor();
  await page.getByText("Visitor orders · alternative only").click();
  await click("Cancel buy 1 @ $1.00");
  await page.getByText(/Visitor · Cancelled/).waitFor();
  await page
    .getByLabel("Import recording")
    .setInputFiles(await download.path());
  await visible("First different event · #753");
  await visible("State hashes differ");
  await page.setViewportSize({ width: 390, height: 844 });
  await checkWidth();
  await shot("replay-mobile");
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.getByLabel("Import recording").setInputFiles({
    name: "bad.json",
    mimeType: "application/json",
    buffer: Buffer.from("{}"),
  });
  await visible("Corrupt or incompatible recording");
  assert.match(await metrics.innerText(), /\$97\.81/);
  await click("Flash crash");
  await click("Cancel replay");
  await visible("First different event · #753");
  await click("Trigger · t181");
  await click("Close");
  await click("Before shock · 09:40:59");
  await visible("Book at 09:40:59");
  assert.deepEqual(errors, []);
  console.log(
    "PASS · Six isolated faults, mutation diagnostic, atomic rewind, transport, halt comparison, no-change fork, branch trading, reload, rejection, cancellation and rapid seek",
  );
} finally {
  await browser.close();
}
