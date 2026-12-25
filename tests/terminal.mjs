// Requires the idle local exchange. Replaces its live scenario.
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
const page = await browser.newPage({ reducedMotion: "reduce" });
page.setDefaultTimeout(8000);
const errors = [];
const external = [];
function checkDestination(url) {
  const { hostname, protocol } = new URL(url);
  if (
    ["http:", "https:", "ws:", "wss:"].includes(protocol) &&
    hostname !== "127.0.0.1"
  )
    external.push(hostname);
}
page.on("request", (request) => checkDestination(request.url()));
page.on("websocket", (socket) => checkDestination(socket.url()));
page.on("pageerror", (e) => errors.push(e.message));
page.on("console", (msg) => {
  if (msg.type() === "error") errors.push(msg.text());
});
const button = (name) => page.getByRole("button", { name, exact: true });
const click = (name) => button(name).click();
const see = (text) => page.getByText(text, { exact: true }).first().waitFor();
const shot = async (name) => {
  await page.mouse.move(0, 0);
  await page.evaluate(() => document.fonts.ready);
  assert.ok(
    await page.evaluate(
      () =>
        document.documentElement.scrollWidth <= innerWidth &&
        document.documentElement.scrollHeight <= innerHeight,
    ),
    name,
  );
  const filter = page.getByLabel("Filter account");
  if (await filter.isVisible()) {
    const control = await filter.boundingBox(),
      body = await page.locator(".auditPane .scroll").boundingBox();
    assert.ok(
      control.y + control.height <= body.y,
      name + " filter overlaps table",
    );
  }
  await page.screenshot({ path: "test-results/" + name + ".png" });
};
const reset = async () => {
  await click("Reset");
  await see("09:40:59");
  await see("Paused");
};
const snapshot = async () =>
  (await page.request.get(root + "/api/market")).json();
let socket,
  connections = 0;
await page.routeWebSocket(/\/api\/market\/.*\/stream/, (client) => {
  connections++;
  socket = client;
  client.connectToServer();
});
try {
  await page.request.post(root + "/api/market", { data: {} });
  await page.setViewportSize({ width: 1440, height: 900 });
  // Delay just the initial recording stream, then return the worker's busy response.
  // Retry must run the actual exchange and restore the interactive terminal.
  let unblock;
  const gate = new Promise((resolve) => {
    unblock = resolve;
  });
  await page.route(
    root + "/api/replay",
    async (route) => {
      await gate;
      await route.fulfill({
        contentType: "application/x-ndjson",
        body:
          JSON.stringify({ error: "Replay workers busy. Try again shortly." }) +
          "\n",
      });
    },
    { times: 1 },
  );
  await page.goto(root);
  await page.getByText(/Loading market/).waitFor();
  unblock();
  await page
    .getByRole("alert")
    .filter({ hasText: /Replay workers busy/ })
    .waitFor();
  await click("Retry");
  await see("Connected");
  await see("09:40:59");
  await page.getByRole("img", { name: /Open .* High .* Volume/ }).waitFor();
  await shot("terminal-1440");
  const tape = page
    .getByRole("table", { name: "Trade tape" })
    .locator("tbody tr");
  assert.equal(await tape.count(), 64);
  const top = await tape.first().innerText();
  await click("Older");
  assert.notEqual(await tape.first().innerText(), top);
  await click("Newer");
  assert.equal(await tape.first().innerText(), top);
  await page.mouse.click(3, 3);
  await page.keyboard.press("Space");
  await see("Halted");
  await page.keyboard.press("Space");
  await button("Play").waitFor();
  await click("First halt");
  await see("Selected #757 · Book #759");
  await click("View ledger");
  const ledger = page.getByRole("table", { name: "Ledger" });
  const pair = ledger.locator("tr[aria-selected=true]");
  assert.equal(await pair.count(), 2);
  assert.match((await pair.allInnerTexts()).join(" "), /1,486.24/);
  await shot("terminal-halt");
  await click("Accounts");
  assert.equal(await page.locator("tr[aria-selected=true]").count(), 2);
  await click("Orders");
  assert.equal(await page.locator("tr[aria-selected=true]").count(), 2);
  await click("Reopen");
  await see("09:42:00");
  await reset();
  await page.keyboard.press("ArrowRight");
  await see("News · shortage");
  await page.keyboard.press("ArrowRight");
  await page.getByText(/maker-1 withdrew 22/).waitFor();
  await page.keyboard.press("ArrowLeft");
  await see("News · shortage");
  await page.getByLabel("Seek time").press("Home");
  await see("09:30:00");
  await click("Heatmap");
  await click("Reset");
  await see("09:40:59");
  await page.setViewportSize({ width: 1280, height: 800 });
  const heat = page.locator(".graph svg rect").first();
  await heat.hover();
  assert.match(
    await page.locator(".ohlc").innerText(),
    /09:30:00 · \$[\d.]+ · (Bid|Ask) \d+ shares/,
  );
  await shot("terminal-heatmap");
  await click("Candles");
  await shot("terminal-1280");
  await page.getByLabel("Inspect candle").selectOption("0");
  await page.locator(".graph circle").waitFor();
  await click("View ledger");
  assert.equal(await pair.count(), 2);
  await reset();
  await click("Keyboard shortcuts");
  await see("Keyboard shortcuts");
  await page.keyboard.press("Escape");
  await click("Proof report");
  await page.locator("dialog .report").waitFor();
  const info = await (await page.request.get(root + "/api/kernel")).json();
  assert.match(
    await page.locator("dialog").innerText(),
    new RegExp(info.rattle.origin),
  );
  await click("Close");
  await click("Fork here to trade");
  await see("Order ticket");
  await page.getByLabel("Limit price").fill("1.00");
  await click("Buy HBR");
  await click("Cancel buy 1 @ $1.00");
  await button("Cancel buy 1 @ $1.00").waitFor({ state: "detached" });
  assert.equal((await snapshot()).visitorOrders.length, 0);
  await click("Go live");
  await see("09:30:00");
  const qty = page.getByLabel("Quantity");
  await qty.fill("1.5");
  await qty.press("ArrowRight");
  await click("Buy HBR");
  await see("Enter 1 to 1,000,000 whole shares.");
  assert.equal((await snapshot()).tick, 0);
  await qty.fill("1");
  await page.getByLabel("Limit price").fill("1.00");
  await click("Buy HBR");
  await button("Cancel buy 1 @ $1.00").waitFor();
  await click("Ledger");
  await page.getByLabel("Filter account").selectOption("visitor");
  await see("Reserve");
  const before = connections;
  await socket.close({ code: 1000 });
  await see("Reconnecting · Last snapshot shown");
  assert.ok(await button("Buy HBR").isDisabled());
  await see("Connected");
  assert.ok(connections > before);
  await click("Cancel buy 1 @ $1.00");
  await button("Cancel buy 1 @ $1.00").waitFor({ state: "detached" });
  assert.equal((await snapshot()).visitorOrders.length, 0);
  // Inject a failure notification into this tab only. The API has no fault switch.
  const healthy = await snapshot();
  const frozen = { field: "conservation" };
  socket.send(
    JSON.stringify({
      ...healthy,
      frozen,
      sequence: healthy.sequence + 1,
      events: [
        {
          kind: "frozen",
          tick: healthy.tick,
          trace: frozen,
          commandId: null,
          sessionId: healthy.sessionId,
          branchId: healthy.branchId,
          schemaVersion: healthy.schemaVersion,
          sequence: healthy.sequence + 1,
        },
      ],
    }),
  );
  await page
    .getByRole("img", { name: /Market frozen at .*conservation/ })
    .waitFor();
  assert.ok(await button("Buy HBR").isDisabled());
  assert.ok(await page.getByLabel("Seek time").isDisabled());
  assert.deepEqual(await snapshot(), healthy);
  await click("Reset");
  const prevSession = (await snapshot()).sessionId;
  const resetMarket = page.waitForResponse(
    (r) =>
      r.url().endsWith("/api/market") &&
      r.request().method() === "POST" &&
      r.ok(),
  );
  const resetHolds = page.waitForResponse(
    (r) =>
      r.url().includes("/reservations?live=true") &&
      !r.url().includes(prevSession) &&
      r.ok(),
  );
  const resetKernel = page.waitForResponse(
    (r) => r.url().endsWith("/api/kernel") && r.ok(),
  );
  await click("Reset live market");
  const { sessionId: resetSession } = await (await resetMarket).json();
  assert.ok((await resetHolds).url().includes(resetSession));
  await resetKernel;
  await page
    .getByRole("img", { name: /Market frozen/ })
    .waitFor({ state: "detached" });
  await see("Connected");
  await page.request.post(root + "/api/market", {
    data: { preset: "Normal session", mix: { noise: 1 } },
  });
  await see("Empty book");
  await click("Heatmap");
  await see("Empty book · No resting liquidity");
  await click("Candles");
  await click("Replay shock");
  await see("09:40:59");
  await page.setViewportSize({ width: 1470, height: 956 });
  await shot("terminal-1470");
  await page.setViewportSize({ width: 390, height: 844 });
  await shot("terminal-mobile");
  for (const tab of ["Book", "Trade", "Audit"]) {
    await click(tab);
    await shot("terminal-mobile-" + tab);
  }
  await click("Guided demo");
  await click("Trace the halt to the ledger");
  await see("Selected #757 · Book #759");
  await shot("terminal-mobile-ledger");
  await click("Break the Exchange");
  await page.getByRole("link", { name: /Four phantom shares/ }).click();
  await click("Step");
  await see("Buyer receives exactly the filled quantity");
  await page.getByRole("link", { name: /Would a halt/ }).click();
  await click("Compare without halt");
  await see("State hashes differ");
  assert.deepEqual(errors, []);
  assert.deepEqual(external, []);
  console.log(
    "PASS · Terminal views, heatmap, atomic inspection, keys, branch orders, live orders, reconnect, empty book, experiments and reduced motion",
  );
} catch (e) {
  console.error(errors);
  await page.screenshot({ path: "test-results/terminal-error.png" });
  throw e;
} finally {
  await page.request.post(root + "/api/market", { data: {} });
  await browser.close();
}
