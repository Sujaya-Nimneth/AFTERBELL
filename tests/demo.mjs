// Record the production UI. No data injection, simulated network or synthetic frames.
import { createRequire } from "node:module";
import { existsSync } from "node:fs";
import assert from "node:assert/strict";
const { chromium } = createRequire(
  new URL("../apps/web/package.json", import.meta.url),
)("playwright");
const browser = await chromium.launch({
  channel: existsSync("/Applications/Google Chrome.app")
    ? "chrome"
    : "chromium",
});
const size = { width: 1440, height: 900 };
const dir = "test-results";
const context = await browser.newContext({
  viewport: size,
  recordVideo: { dir, size },
});
const page = await context.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
page.setDefaultTimeout(9000);
const click = (name) => page.getByRole("button", { name, exact: true }).click();
const see = (text) => page.getByText(text, { exact: true }).first().waitFor();
const start = performance.now();
const at = async (second) => {
  const left = 1000 * second - (performance.now() - start);
  if (left > 0) await page.waitForTimeout(left);
};
try {
  await page.goto("http://127.0.0.1:3000/");
  await see("09:40:59");
  await see("Connected");
  await at(2);
  await click("Shock");
  await see("News · shortage");
  for (let i = 0; i < 10; i++) {
    await at(3 + i * 0.78);
    await page.keyboard.press("ArrowRight");
  }
  await see("#753");
  await at(11.5);
  await page.keyboard.press("ArrowRight");
  await at(13);
  await click("First halt");
  await see("Selected #757 · Book #759");
  await at(15);
  await click("View ledger");
  assert.equal(await page.locator("tr[aria-selected=true]").count(), 2);
  await at(18);
  await click("Break the Exchange");
  await at(20);
  await page.getByRole("link", { name: /Compare the shock/ }).click();
  await see("Book at 09:40:59");
  await click("Compare without halt");
  await see("State hashes differ");
  await page
    .getByRole("table", { name: "Comparison" })
    .evaluate((e) => e.scrollIntoView({ block: "center", behavior: "smooth" }));
  await at(26);
  await click("First different event · #753");
  await page
    .locator("h3")
    .filter({ hasText: /#753 · institution-1/ })
    .waitFor();
  await at(29);
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" }));
  await at(30);
  await page
    .getByRole("link", { name: "Break the Exchange →", exact: true })
    .click();
  await see("c2 · A · buy 7 @ $101.00");
  await click("Reset lab");
  await at(33);
  await click("Step");
  await at(36);
  await click("Step");
  await at(39);
  await click("Step");
  await see("B.freeShares · 3 expected / 7 observed");
  await at(43);
  await click("Back");
  await at(45);
  await click("Jump to first divergence");
  assert.equal(await page.locator(".phantoms i").count(), 4);
  await at(54);
  await page.getByText("Why did this fail?").click();
  await page
    .getByText(/Requested-credit mutation · Counterexample/)
    .first()
    .click();
  await page
    .locator(".why")
    .evaluate((e) => e.scrollIntoView({ block: "start", behavior: "smooth" }));
  assert.match(
    await page.locator(".why pre").first().innerText(),
    /returns-clause-buyer_credit/,
  );
  await at(60);
  assert.deepEqual(errors, []);
  await context.close();
  const video = page.video();
  await video.saveAs(dir + "/afterbell-demo.webm");
  await video.delete();
  console.log("Saved " + dir + "/afterbell-demo.webm");
} finally {
  await browser.close();
}
