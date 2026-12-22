// Run against the production pair with an idle market.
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
const root = "http://127.0.0.1:3000";
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const button = (name) => page.getByRole("button", { name, exact: true });
const report = { browser: browser.version() };
try {
  const start = performance.now();
  await page.goto(root);
  await page.getByText("09:40:59", { exact: true }).waitFor();
  await page.getByText("Connected", { exact: true }).waitFor();
  await page.locator(".graph svg").waitFor();
  report.openMs = performance.now() - start;
  const client = await page.context().newCDPSession(page);
  await client.send("Performance.enable");
  const metrics = async () =>
    Object.fromEntries(
      (await client.send("Performance.getMetrics")).metrics.map((m) => [
        m.name,
        m.value,
      ]),
    );
  for (const mode of ["Candles", "Heatmap"]) {
    await button(mode).click();
    await page.waitForTimeout(300);
    const m = await metrics();
    const box = await page.locator(".graph").boundingBox();
    const begin = performance.now();
    await page.mouse.move(box.x + 20, box.y + 100);
    await page.mouse.move(box.x + box.width - 90, box.y + 100, { steps: 60 });
    const after = await metrics();
    report[mode] = {
      sweepMs: performance.now() - begin,
      taskMs: 1000 * (after.TaskDuration - m.TaskDuration),
      nodes: await page.locator(".graph *").count(),
    };
  }
  await button("Candles").click();
  await button("Play").click();
  report.playback = await page.evaluate(async () => {
    const frames = [],
      start = performance.now();
    let previous = start;
    while (previous - start < 6000) {
      const now = await new Promise(requestAnimationFrame);
      if (now > previous) {
        frames.push(now - previous);
        previous = now;
      }
    }
    const sorted = frames.slice().sort((a, b) => a - b),
      period = sorted[Math.floor(sorted.length / 2)];
    return {
      fps: (frames.length * 1000) / (previous - start),
      frames: frames.length,
      medianMs: period,
      p95Ms: sorted[Math.ceil(sorted.length * 0.95) - 1],
      missedIntervals: frames.reduce(
        (n, v) => n + Math.max(0, Math.round(v / period) - 1),
        0,
      ),
      clock: document.querySelector(".marketTime").innerText,
    };
  });
  await button("Pause").click();
  assert.match(report.playback.clock, /09:41:0/);
  report.heapMiB = (await metrics()).JSHeapUsedSize / 2 ** 20;
  report.stepToSocketMs = await page.evaluate(async () => {
    const { sessionId, sequence } = await (
      await fetch("/api/market", {
        method: "POST",
        body: "{}",
        headers: { "Content-Type": "application/json" },
      })
    ).json();
    const path = "/api/market/" + sessionId;
    const ws = new WebSocket(
      "ws://" + location.host + path + "/stream?after=" + sequence,
    );
    const next = () =>
      new Promise((resolve, reject) => {
        const t = setTimeout(() => reject(Error("stream timed out")), 3000);
        ws.onmessage = (e) => {
          clearTimeout(t);
          resolve(JSON.parse(e.data));
        };
      });
    await next();
    const times = [];
    for (let i = 1; i <= 20; i++) {
      const frame = next(),
        t = performance.now();
      const res = await fetch(path + "/control", {
        method: "POST",
        body: JSON.stringify({ action: "step" }),
        headers: { "Content-Type": "application/json" },
      });
      if (!res.ok || (await frame).tick !== i) throw Error("step mismatch");
      times.push(performance.now() - t);
    }
    ws.close();
    times.sort((a, b) => a - b);
    return { median: (times[9] + times[10]) / 2, p95: times[18] };
  });
  console.log(JSON.stringify(report, null, 2));
} finally {
  await browser.close();
}
