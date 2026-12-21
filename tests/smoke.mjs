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
    await click("Reset");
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
  await page.goto("http://127.0.0.1:3000");
  await see("Python reference · Rattle unchecked");
  await reset();
  await click("Step");
  await see("Step 1 of 4");
  await see("10 open");
  await reset();
  await page.getByLabel("Quantity", { exact: true }).fill("11");
  await click("Buy HBR");
  await page.getByText(/Insufficient free cash/).waitFor();
  await verify(fixture.initial);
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
