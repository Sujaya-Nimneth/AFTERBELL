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
try {
  const page = await browser.newPage({
    viewport: { width: 1280, height: 800 },
  });
  const errors = [];
  page.on("pageerror", (err) => {
    errors.push(err.message);
    console.error(err.message);
  });
  const button = (name) => page.getByRole("button", { name, exact: true });
  const see = (text, timeout = 8000) =>
    page.getByText(text, { exact: true }).first().waitFor({ timeout });
  const root = "http://127.0.0.1:3000";
  await page.request.post(root + "/api/market", { data: {} });
  // Send malformed JSON and a sequence gap, then forward the real stream untouched.
  let connections = 0;
  await page.routeWebSocket(/\/api\/market\/.*\/stream/, (socket) => {
    const server = socket.connectToServer();
    const attempt = ++connections;
    server.onMessage((message) => {
      if (attempt === 1) return socket.send("{");
      if (attempt > 2) return socket.send(message);
      const frame = JSON.parse(message);
      socket.send(JSON.stringify({ ...frame, sequence: frame.sequence + 1 }));
    });
  });
  await page.goto(root + "/ten");
  await page.getByRole("link", { name: /09:41 Shock/ }).click();
  await see("Connected");
  assert.ok(connections >= 3);
  await page.getByText("How the agents trade").click();
  await see("maker × 4");
  await page.getByText("How the agents trade").click();
  await page.getByLabel("Limit $").fill("1.001");
  await button("Place limit").click();
  await page
    .getByRole("alert")
    .filter({ hasText: /two decimals/ })
    .waitFor();
  await page.getByLabel("Limit $").fill("1.00");
  await button("Place limit").click();
  await button("Cancel buy 1 @ $1.00").click();
  await button("Cancel buy 1 @ $1.00").waitFor({ state: "detached" });
  await button("Step 1s").click();
  await see("09:30:01");
  await button("Play").click();
  await see("09:30:02");
  await button("Pause").click();
  await see("Paused");
  await button("New session").click();
  await see("09:30:00");
  await see("Connected");
  async function playAt20() {
    await page.getByLabel("Speed").selectOption("20");
    await page.waitForFunction(
      () => document.querySelector('[aria-label="Speed"]').value === "20",
    );
    await button("Play").click();
  }
  await playAt20();
  await see("Halted until 09:42:00", 45000);
  await button("Pause").click();
  await see("Play");
  await button("Candle 09:41:00").click();
  await button("Trigger · t181").click();
  await page
    .locator(".deal")
    .getByText(/institution-1/)
    .waitFor();
  assert.match(await page.locator(".deal").innerText(), /16 @ \$92.89/);
  assert.match(
    await page.locator(".flow").innerText(),
    /maker-1 withdrew 22 bid shares/,
  );
  await page.getByText("How the agents trade").click();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: "test-results/shock.png", fullPage: true });
  await page.reload();
  await see("Connected");
  await button("Trigger · t181").click();
  await button("Play").click();
  await see("Closed");
  const snapshot = await (await page.request.get(root + "/api/market")).json();
  assert.equal(snapshot.volume, 852);
  assert.equal(snapshot.events.filter((e) => e.kind === "halt").length, 1);
  assert.equal(snapshot.events.find((e) => e.kind === "reopen").tick, 720);
  for (const width of [1280, 390]) {
    await page.setViewportSize({ width, height: 800 });
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
  }
  await page.getByLabel("Preset").selectOption("Normal session");
  await button("New session").click();
  await see("09:30:00");
  await see("Connected");
  await playAt20();
  await see("Closed", 45000);
  const normal = await (await page.request.get(root + "/api/market")).json();
  assert.equal(normal.config.preset, "Normal session");
  assert.ok(!normal.events.some((e) => e.kind === "halt" || e.kind === "news"));
  assert.equal(normal.volume, 767);
  assert.equal(normal.last, 10002);
  const metrics = await page.locator(".metrics").innerText();
  assert.match(metrics, /\$100\.02/);
  assert.match(metrics, /767/);
  assert.equal(await page.locator(".plot button").count(), normal.bars.length);
  assert.deepEqual(errors, []);
  console.log(
    "PASS · visitor, controls, crash, ledger, reload, reopening and complete normal control",
  );
} finally {
  await browser.close();
}
