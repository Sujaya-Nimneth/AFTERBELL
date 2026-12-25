import { useState } from "react";
import { time, dollars } from "../market";
import type { Run, Entry, View } from "./recording";
const price = (v: number | null | undefined) => (v == null ? "—" : dollars(v));
const percent = (v: number) => (v * 100).toFixed(2) + "%";
export function describe(e: Entry) {
  if (e.fill)
    return (
      e.fill.id +
      " · " +
      e.fill.qty +
      " @ " +
      dollars(e.fill.priceCents) +
      " · " +
      e.fill.maker +
      " → " +
      e.fill.taker
    );
  if (e.kind === "news") return "News · " + e.news;
  if (e.kind === "halt")
    return "Halt · " + e.trade + " until " + time(e.until!);
  if (e.kind === "cancel")
    return (
      e.owner +
      " withdrew " +
      e.cancelled +
      " " +
      (e.sideOfOrder === "buy" ? "bid" : "ask") +
      " · " +
      e.order
    );
  if (e.kind === "release") return e.order + " release · " + e.reason;
  if (e.kind === "rejected") return e.order + " rejected · " + e.code;
  return e.limitCents
    ? e.owner +
        " · " +
        e.side +
        " " +
        e.qty +
        " @ " +
        dollars(e.limitCents) +
        " · " +
        e.order
    : e.kind;
}

export function Prints({
  runs,
  tick,
  go,
}: {
  runs: Run[];
  tick: number;
  go: (t: number) => void;
}) {
  const prints = runs.flatMap((r) => r.events.filter((e) => e.fill));
  const prices = prints.map((e) => e.fill!.priceCents);
  if (!prices.length) return <p>No executions in this recording</p>;
  const high = Math.max(...prices),
    low = Math.min(...prices);
  const end = Math.max(1, ...runs.map((r) => r.end));
  const y = (n: number) => 6 + (88 * (high - n)) / Math.max(1, high - low);
  return (
    <div className="prints">
      <div>
        <span>{dollars(high)}</span>
        <span>{dollars(low)}</span>
      </div>
      <svg
        role="img"
        aria-label="All HBR executions by time. Each mark is a fill. Use the time slider below to inspect."
        viewBox="0 0 1000 100"
        preserveAspectRatio="none"
        onClick={(e) => {
          const b = e.currentTarget.getBoundingClientRect();
          go(Math.round((end * (e.clientX - b.left)) / b.width));
        }}
      >
        {[6, 50, 94].map((n) => (
          <path key={n} d={"M0 " + n + "h1000"} stroke="var(--line)" />
        ))}
        {runs.map((r, i) => (
          <g
            key={r.id}
            stroke={i ? "var(--amber)" : "var(--teal)"}
            strokeWidth={i ? 2 : 3.5}
          >
            {r.events.map((e) =>
              e.fill ? (
                <path
                  key={e.sequence}
                  d={
                    "M" +
                    (1000 * e.tick) / end +
                    " " +
                    (y(e.fill.priceCents) - 2) +
                    "v4"
                  }
                >
                  <title>
                    {time(e.tick)} · {describe(e)}
                  </title>
                </path>
              ) : null,
            )}
          </g>
        ))}
        {runs[1]?.recipe.fork && (
          <path
            d={"M" + (1000 * runs[1].recipe.fork.tick) / end + " 0v100"}
            stroke="var(--amber)"
            strokeDasharray="4 3"
          />
        )}
        <path
          d={"M" + (1000 * tick) / end + " 0v100"}
          stroke="var(--paper)"
          strokeWidth="2"
        />
      </svg>
    </div>
  );
}

export function Comparison({ a, b }: { a: View; b?: View }) {
  const metrics: (readonly [string, (s: View) => string | number])[] = [
    ["Last trade", (s) => price(s.last)],
    ["Minimum", (s) => price(s.ohlc?.low)],
    ["Max drawdown", (s) => percent(s.drawdown)],
    ["Volatility", (s) => percent(s.volatility)],
    ["Volume", (s) => s.volume],
    ["Trades", (s) => s.trades],
    ["Spread", (s) => price(s.spread)],
    ["Near depth", (s) => s.liquidity],
    ["Rejections", (s) => s.rejected],
    ["Halts", (s) => s.halts],
    ["Halted", (s) => s.haltSeconds + "s"],
  ];
  return (
    <>
      <div className="overflow">
        <table aria-label="Comparison">
          <caption>HBR · {time(a.tick)}</caption>
          <thead>
            <tr>
              <th>HBR</th>
              {metrics.map(([name]) => (
                <th key={name}>{name}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {[a, b].map(
              (s, i) =>
                s && (
                  <tr key={i}>
                    <td className={i ? "alternate" : "trade-print"}>
                      {i ? "Alternative" : "Baseline"}
                    </td>
                    {metrics.map(([name, get]) => (
                      <td key={name} data-label={name}>
                        {get(s)}
                      </td>
                    ))}
                  </tr>
                ),
            )}
          </tbody>
        </table>
      </div>
      <details className="positions">
        <summary>
          Inventory & P&amp;L · {a.ranks.length} accounts · {time(a.tick)}
        </summary>
        <p>
          Shares include reserved inventory. P&amp;L is marked at the last
          execution or opening reference. Near depth counts shares within 1% of
          that mark.
        </p>
        <div className="overflow">
          <table>
            <thead>
              <tr>
                <th>Account</th>
                <th>Baseline shares</th>
                <th>P&amp;L</th>
                {b && (
                  <>
                    <th>Alternative shares</th>
                    <th>P&amp;L</th>
                  </>
                )}
              </tr>
            </thead>
            <tbody>
              {a.ranks.map((r) => {
                const other = b?.ranks.find((v) => v.name === r.name);
                return (
                  <tr key={r.name}>
                    <td>{r.name}</td>
                    <td>{r.freeShares + r.heldShares}</td>
                    <td>{dollars(r.pnl)}</td>
                    {other && (
                      <>
                        <td>{other.heldShares + other.freeShares}</td>
                        <td>{dollars(other.pnl)}</td>
                      </>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </details>
    </>
  );
}

export function Inspector({
  run,
  s,
  event,
  select,
}: {
  run: Run;
  s: View;
  event: number;
  select: (e: Entry) => void;
}) {
  const [owner, choose] = useState("visitor");
  const [fillsOnly, filter] = useState(false);
  const chosen = run.events[(event || s.sequence) - 1];
  const list = fillsOnly ? run.events.filter((e) => e.fill) : run.events;
  const cursor = list.findLastIndex((e) => e.sequence <= chosen.sequence);
  const start = Math.max(0, Math.min(cursor - 4, list.length - 10));
  const rank =
    s.ranks.find((r) => r.name === owner) ??
    s.ranks.find((r) => r.name === "visitor")!;
  const posts = chosen.commandId
    ? s.postings.filter((p) => p.command === chosen.commandId)
    : [];
  const rows = chosen.fill
    ? posts.filter((p) => p.trade === chosen.fill?.id)
    : posts;
  return (
    <div className="pair">
      <section>
        <h2>
          Event inspector
          <span className="spacer" />
          <small>
            #{chosen.sequence} / {run.events.length}
          </small>
          <button aria-pressed={fillsOnly} onClick={() => filter(!fillsOnly)}>
            Fills only
          </button>
        </h2>
        <div className="tape-list">
          {list.slice(start, start + 10).map((e) => (
            <button
              key={e.sequence}
              onClick={() => select(e)}
              aria-pressed={e.sequence === chosen.sequence}
            >
              <span>#{e.sequence}</span>
              <span>{time(e.tick)}</span>
              <span>{describe(e)}</span>
            </button>
          ))}
        </div>
        {!list.length && <small>No fills</small>}
        <h3>
          #{chosen.sequence} · {describe(chosen)}
        </h3>
        <p>
          {chosen.commandId && "Command " + chosen.commandId + " · "}Atomic
          state through #{s.sequence}. {chosen.detail}
          {chosen.news && "Public valuation signal " + chosen.valuation + "¢."}
          {chosen.fill && chosen.seller + " sold to " + chosen.buyer + "."}
        </p>
        {rows.length > 0 && (
          <div className="overflow">
            <table>
              <thead>
                <tr>
                  <th>Posting</th>
                  <th>Free cash</th>
                  <th>Held</th>
                  <th>Free qty</th>
                  <th>Held qty</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((p, i) => (
                  <tr key={i}>
                    <td>
                      {p.owner} · {p.reason}
                    </td>
                    <td>{dollars(p.freeCash)}</td>
                    <td>{dollars(p.heldCash)}</td>
                    <td>{p.freeShares}</td>
                    <td>{p.heldShares}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <details>
          <summary>Event record</summary>
          <pre>{JSON.stringify(chosen, null, 2)}</pre>
        </details>
      </section>
      <section>
        <h2>
          <span>Book at {time(s.tick)}</span>
          <span className="spacer" />
          <small>
            {s.halted
              ? "Halted until " + time(s.haltUntil)
              : s.complete
                ? "Closed"
                : "Continuous"}{" "}
            · {s.trades} trades
          </small>
        </h2>
        <div className="reading">
          <div>
            <small>Last trade</small>
            <strong>{price(s.last)}</strong>
          </div>
          <div>
            <small>Bid depth</small>
            <strong>{s.bids.reduce((v, r) => v + r[1], 0)}</strong>
          </div>
          <div>
            <small>Ask depth</small>
            <strong>{s.asks.reduce((v, r) => v + r[1], 0)}</strong>
          </div>
          <div>
            <small>Spread</small>
            <strong>{price(s.spread)}</strong>
          </div>
        </div>
        <div className="overflow resting">
          <table aria-label="Resting book">
            <thead>
              <tr>
                <th>Order</th>
                <th>Account</th>
                <th>Arrival</th>
                <th>Side</th>
                <th>Open</th>
                <th>Price</th>
              </tr>
            </thead>
            <tbody>
              {s.resting.map((o) => (
                <tr key={o.order}>
                  <td>{o.order}</td>
                  <td>
                    <button onClick={() => choose(o.owner)}>{o.owner}</button>
                  </td>
                  <td>{o.arrival}</td>
                  <td className={o.side === "buy" ? "trade-print" : "danger"}>
                    {o.side}
                  </td>
                  <td>{o.remaining}</td>
                  <td>{dollars(o.limitCents)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!s.resting.length && <p>No resting orders</p>}
        <div className="bar">
          <h3>Portfolio</h3>
          <select
            aria-label="Historical account"
            value={rank.name}
            onChange={(e) => choose(e.target.value)}
          >
            {s.ranks
              .map((r) => r.name)
              .sort()
              .map((n) => (
                <option key={n}>{n}</option>
              ))}
          </select>
          <span className="spacer" />
          <b>P&amp;L {dollars(rank.pnl)}</b>
        </div>
        <div className="overflow">
          <table>
            <thead>
              <tr>
                <th>Free cash</th>
                <th>Held cash</th>
                <th>Free shares</th>
                <th>Held shares</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>{dollars(rank.freeCash)}</td>
                <td>{dollars(rank.heldCash)}</td>
                <td>{rank.freeShares}</td>
                <td>{rank.heldShares}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <details>
          <summary>
            Integrity · {s.totals[1].toLocaleString("en-US")} shares ·{" "}
            {dollars(s.totals[0])}
          </summary>
          <p>SHA-256 · {s.sha}</p>
          <p>
            Reconciled by Python. Checkpoints every {run.recipe.interval}s. The
            log and checkpoint hashes are validated on import.
          </p>
        </details>
      </section>
    </div>
  );
}
