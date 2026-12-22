// Run against an otherwise idle local session. This test resets it.
import { createRequire } from "node:module";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";

const require = createRequire(
  new URL("../apps/web/package.json", import.meta.url),
);
const { chromium } = require("playwright");
const fixture = JSON.parse(
  readFileSync(new URL("../contracts/ten-shares.json", import.meta.url)),
);
const browser = await chromium.launch({
  channel: existsSync("/Applications/Google Chrome.app")
    ? "chrome"
    : "chromium",
});
try {
  const page = await browser.newPage({
    viewport: { width: 1280, height: 800 },
  });
  page.setDefaultTimeout(8000);
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const button = (name) => page.getByRole("button", { name, exact: true });
  const click = (name) => button(name).click();
  const see = (text) => page.getByText(text, { exact: true }).first().waitFor();
  const snapshot = async () =>
    (await page.request.get("http://127.0.0.1:8000/api/snapshot")).json();
  const reset = async () => {
    await Promise.all([
      page.waitForResponse((r) => r.url().endsWith("/api/reset") && r.ok()),
      click("Reset"),
    ]);
    await see("Step 0 of 4");
  };
  async function verify(expected) {
    const state = await snapshot();
    const rows = page
      .getByRole("table", { name: "Balances" })
      .locator("tbody tr");
    for (const [i, [owner, values]] of Object.entries(expected).entries()) {
      assert.deepEqual(
        fixture.accountFields.map((key) => state.accounts[owner][key]),
        values,
      );
      const display = values.map((v, k) =>
        k < 2
          ? (v / 100).toLocaleString("en-US", {
              style: "currency",
              currency: "USD",
            })
          : String(v),
      );
      assert.deepEqual(
        (await rows.nth(i).locator("td").allTextContents()).slice(1),
        display,
      );
    }
    assert.deepEqual([state.cash, state.shares], [200000, 10]);
    assert.equal(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      true,
    );
    console.log(await rows.allInnerTexts());
    return state;
  }
  await page.goto("http://127.0.0.1:3000/ten");
  const status = await (
    await page.request.get("http://127.0.0.1:8000/api/kernel")
  ).json();
  const label =
    "Python reference · Rattle " +
    status.rattle.targets.program.toLowerCase() +
    (status.rattle.origin === "Archived" ? " (archived)" : "");
  await click(label);
  await see("Kernel & evidence");
  const mode = page.getByLabel("Execution mode");
  assert.equal(await mode.inputValue(), "reference");
  for (const value of ["compare", "rattle"]) {
    assert.equal(
      await mode.locator('option[value="' + value + '"]').isDisabled(),
      !!status.unavailable,
    );
  }
  assert.deepEqual(await page.locator(".proofs dd").allTextContents(), [
    status.model.targets.laws,
    status.model.targets.mutation,
    status.rattle.targets.program,
    status.rattle.targets.mutation,
    status.rattle.targets.differential,
  ]);
  if (status.unavailable) await see(status.unavailable);
  const provenance = await page.locator(".provenance").allTextContents();
  for (const run of [status.model, status.rattle]) {
    if (run.at) {
      assert.ok(
        provenance.some(
          (text) =>
            text.includes(run.origin) &&
            text.includes(run.platform) &&
            text.includes(run.sourceDigest.slice(0, 12)),
        ),
      );
    }
  }
  await click("Close");
  await reset();
  await click("Step");
  await see("Step 1 of 4");
  await see("10 open");
  await click(label);
  await see("Reset the session to change modes.");
  assert.ok(await mode.isDisabled());
  await click("Close");
  await reset();
  await page.getByLabel("Quantity", { exact: true }).fill("11");
  await click("Buy HBR");
  await page.getByText(/Insufficient free cash/).waitFor();
  await verify(fixture.initial);

  // Correcting a rejection must submit a fresh ID, even at the same sequence.
  const input = (label) => page.getByLabel(label, { exact: true });
  for (const bad of ["1.5", "0", "-1", "1000001", "1e2"]) {
    await input("Quantity").fill(bad);
    await click("Buy HBR");
    await see("Enter 1 to 1,000,000 whole shares.");
  }
  await input("Quantity").fill("3");
  for (const bad of ["0.291", "0", "-0.01", "1000000.01", "1e2", " 1"]) {
    await input("Limit price").fill(bad);
    await click("Buy HBR");
    await see("Enter $0.01 to $1,000,000 with up to two decimals.");
  }
  assert.equal((await snapshot()).sequence, 0);
  await input("Limit price").fill("0.29");
  await click("Buy HBR");
  await see("Cancel 3");
  assert.equal((await snapshot()).accounts.A.heldCash, 87);
  await input("Order type").selectOption("market");
  await click("Sell");
  await input("Account").selectOption("S");
  await input("Quantity").fill("5");
  await input("Price floor").fill("0.30");
  await click("Sell HBR");
  await see("IOC remainder cancelled. Released 5 shares to Seller.");
  await input("Price floor").fill("0.29");
  await click("Sell HBR");
  await see("Market · IOC · 3 filled");
  await see("IOC remainder cancelled. Released 2 shares to Seller.");
  await see("1 fill · 3 shares");
  const protectedSell = await snapshot();
  assert.equal(protectedSell.orders.m3.remaining, 0);
  assert.equal(protectedSell.volume, 3);
  assert.equal(protectedSell.accounts.S.freeCash, 87);
  assert.equal(protectedSell.accounts.S.heldShares, 0);
  await reset();
  await click("Step");
  await see("Step 1 of 4");
  await input("Order type").selectOption("market");
  await input("Price cap").fill("99.99");
  await click("Buy HBR");
  await see("IOC remainder cancelled. Released $699.93 to Buyer A.");
  await input("Order type").selectOption("IOC");
  await input("Limit price").fill("100.0");
  await click("Buy HBR");
  await see("Limit · IOC · 7 filled");
  assert.equal((await snapshot()).orders.s1.remaining, 3);
  await input("Account").selectOption("B");
  await input("Order type").selectOption("market");
  await input("Price cap").fill("101.00");
  await click("Buy HBR");
  await see("IOC remainder cancelled. Released $404.00 to Buyer B.");
  await see("2 fills · 10 shares");
  const ledger = await page.locator(".balances").boundingBox();
  assert.ok(ledger && ledger.y + ledger.height <= 800);
  await verify(fixture.afterC4);
  await page.reload();
  await see("Market · IOC · 3 filled");
  await verify(fixture.afterC4);
  console.log("PASS protected buy/sell, IOC, exact cents and invalid inputs");
  await reset();
  await click("Sell");
  await page.getByLabel("Account", { exact: true }).selectOption("S");
  await page.getByLabel("Limit price", { exact: true }).fill("99.95");
  await click("Sell HBR");
  await see("Cancel 7");
  await click("Cancel 7");
  await see("Released 7 shares to Seller.");
  await verify(fixture.initial);
  await reset();
  await click("Run example");
  await see("Step 3 of 4");
  await see("4 open");
  assert.match(
    await page
      .locator(".levels .depth")
      .filter({ hasText: "$101.00" })
      .innerText(),
    /^4\s+\$101\.00/,
  );
  const c3 = await verify(fixture.afterC3);
  assert.deepEqual(c3.commands, fixture.commands.slice(0, 3));
  await page.reload();
  await see("Step 3 of 4");
  assert.deepEqual(await verify(fixture.afterC3), c3);
  for (const [index, fill] of fixture.expectedFills.entries()) {
    await click("09:30:0" + (index + 2) + " $100.00 " + fill.qty);
    assert.deepEqual(
      await page.locator(".event.highlight code").allTextContents(),
      [fill.maker, fill.taker],
    );
    const postings = page.locator(".posting.highlight");
    assert.equal(await postings.count(), 2);
    const deltas = await postings.allInnerTexts();
    assert.ok(
      deltas[0].includes("+$" + fill.qty + "00.00") &&
        deltas[0].endsWith("-" + fill.qty),
    );
    assert.ok(
      deltas[1].includes("-$" + fill.qty * 101 + ".00") &&
        deltas[1].includes("+" + fill.qty + "\t"),
    );
    console.log(deltas);
  }
  await click("Cancel remainder");
  await see("Released $404.00 to Buyer B.");
  const c4 = await verify(fixture.afterC4);
  await page.reload();
  await see("Step 4 of 4");
  assert.deepEqual(await verify(fixture.afterC4), c4);
  assert.deepEqual(errors, []);
  await reset();
  console.log("PASS at 1280x800, reset to opening state.");
} finally {
  await browser.close();
}
