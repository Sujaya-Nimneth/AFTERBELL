"use client";
import { useState } from "react";
import { dollars, time, modes, parsePrice, parseQuantity } from "../market";
import { useFeed, request, Config, Frame, Row } from "./feed";
import "./shock.css";

const pct = (n: number) => (100 * n).toFixed(2) + "%";
const strategies: Record<string, string> = {
  maker: "Quotes both sides and adjusts prices for inventory.",
  value: "Bids below a private estimate of fair value.",
  momentum: "Trades in the direction of recent price changes.",
  noise: "Randomizes side and size, with a bias from news.",
  institution: "Splits a funded sale into scheduled orders.",
  seeker: "Trades against the larger best quote.",
  panic: "Sells on public stress or a sharp fall.",
  reversion: "Trades toward the recent mean price.",
};
const roles = Object.keys(strategies);
const minute = (t: number) => t - (t % 60);

function Editor({
  config,
  create,
  busy,
}: {
  config: Config;
  busy: boolean;
  create: (draft: Config) => void;
}) {
  const [draft, edit] = useState(config);
  const [extra, setExtra] = useState("");
  return (
    <form
      className="settings"
      onSubmit={(e) => {
        e.preventDefault();
        if (busy) return;
        create({
          ...draft,
          events: extra
            ? [...draft.events, { kind: extra, tick: draft.shock }]
            : draft.events,
        });
      }}
    >
      <label>
        Preset
        <select
          value={draft.preset}
          onChange={(e) => edit({ ...draft, preset: e.target.value })}
        >
          {[
            "Flash crash",
            "Normal session",
            "Liquidity withdrawal",
            "Institutional sell-off",
          ].map((p) => (
            <option key={p}>{p}</option>
          ))}
        </select>
      </label>
      {(["seed", "shock", "quantity", "threshold"] as const).map((key, i) => (
        <label key={key}>
          {["Seed", "Shock · seconds", "Sell shares", "Halt · bp"][i]}
          <input
            type="number"
            min={i ? 1 : 0}
            required
            max={[4294967295, 719, 10000, 5000][i]}
            value={Number.isNaN(draft[key]) ? "" : draft[key]}
            onChange={(e) => edit({ ...draft, [key]: e.target.valueAsNumber })}
          />
        </label>
      ))}
      <button className="primary" disabled={busy}>
        New session
      </button>
      <details>
        <summary>
          Agent mix · {Object.values(draft.mix).reduce((a, b) => a + b, 0)} / 63
          &nbsp; · &nbsp; Additional news
        </summary>
        <div className="mix">
          {roles.map((role) => (
            <label key={role}>
              {role}
              <input
                type="number"
                required
                min="0"
                max="63"
                value={
                  Number.isNaN(draft.mix[role]) ? "" : (draft.mix[role] ?? 0)
                }
                onChange={(e) =>
                  edit({
                    ...draft,
                    mix: { ...draft.mix, [role]: e.target.valueAsNumber },
                  })
                }
              />
            </label>
          ))}
          <label>
            Extra event at shock time
            <select value={extra} onChange={(e) => setExtra(e.target.value)}>
              <option value="">None</option>
              {[
                "rates up",
                "rates down",
                "earnings beat",
                "earnings miss",
                "corporate news",
                "recession",
                "bubble",
                "panic",
                "shortage",
                "sell-off",
              ].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
        </div>
        {draft.events.length > 0 && (
          <button type="button" onClick={() => edit({ ...draft, events: [] })}>
            Clear {draft.events.length} scheduled events
          </button>
        )}
        <small>
          Use 1–63 agents. Sell programs need an institution with sufficient
          inventory. New session replaces the shared market.
        </small>
      </details>
    </form>
  );
}

function describe(e: Row) {
  if (e.fill)
    return `${e.fill.id} · ${e.fill.qty} @ ${dollars(e.fill.priceCents)} · ${e.fill.maker} → ${e.fill.taker}`;
  if (e.kind === "halt") return "Halt triggered by " + e.trade;
  if (e.kind === "news") return "News · " + e.news;
  if (e.kind === "cancel")
    return `${e.owner} withdrew ${e.cancelled} ${e.sideOfOrder === "buy" ? "bid" : "ask"} shares · ${e.order}`;
  if (e.kind === "release") return `${e.order} released · ${e.reason}`;
  if (e.kind === "rejected")
    return (e.order ?? e.commandId) + " rejected · " + e.code;
  if (e.limitCents)
    return `${e.owner} · ${e.side} ${e.qty} @ ${dollars(e.limitCents)} · ${e.order}`;
  return e.kind;
}

function Inspect({ s }: { s: Frame }) {
  const [focus, select] = useState<number | "latest">();
  const [trade, open] = useState<string>();
  const halt = s.events.find((e) => e.kind === "halt");
  const tick =
    focus === "latest"
      ? minute(s.tick)
      : (focus ?? minute(halt?.tick ?? s.tick));
  const bar = s.bars.find((b) => b.tick === tick);
  const rows = s.events.filter((e) => minute(e.tick) === tick);
  const chosen = rows.find(
    (e) => e.fill && e.fill.id === (trade ?? halt?.trade),
  );
  const hi = Math.max(...s.bars.map((b) => b.high)),
    lo = Math.min(...s.bars.map((b) => b.low));
  const y = (p: number) => 6 + (88 * (hi - p)) / Math.max(1, hi - lo);
  const max = Math.max(...s.bars.map((b) => b.volume));
  return (
    <section>
      <h2>
        HBR · One minute <small>Executed trades</small>
        <span className="spacer" />
        <button
          onClick={() => {
            select("latest");
            open(undefined);
          }}
        >
          Latest minute
        </button>
      </h2>
      <div className="plot">
        {!s.bars.length ? (
          <p>Waiting for the first trade</p>
        ) : (
          <>
            <div className="scale">
              {dollars(hi)}
              <span>{dollars(lo)}</span>
            </div>
            {s.bars.map((b) => (
              <button
                key={b.tick}
                style={{ gridColumn: b.tick / 60 + 2 }}
                aria-label={"Candle " + time(b.tick)}
                aria-pressed={b.tick === tick}
                className={b.close >= b.open ? "up" : "downbar"}
                onClick={() => {
                  select(b.tick);
                  open(undefined);
                }}
              >
                <span
                  className="wick"
                  style={{
                    top: y(b.high) + "%",
                    height: Math.max(0.8, y(b.low) - y(b.high)) + "%",
                  }}
                />
                <span
                  className="body"
                  style={{
                    top: y(Math.max(b.open, b.close)) + "%",
                    height: Math.max(1, Math.abs(y(b.open) - y(b.close))) + "%",
                  }}
                />
                <span
                  className="vol"
                  style={{ height: (32 * b.volume) / max + "px" }}
                />
                <small>{time(b.tick).slice(3, 5)}</small>
              </button>
            ))}
          </>
        )}
      </div>
      <p className="ohlc">
        {time(tick)}{" "}
        {bar
          ? ` · O ${dollars(bar.open)}  H ${dollars(bar.high)}  L ${dollars(bar.low)}  C ${dollars(bar.close)} · ${bar.volume} sh`
          : " · No executions"}
      </p>
      <h2>
        Order flow <small>{rows.length} events</small>
        <span className="spacer" />
        {halt && (
          <button
            className="trigger"
            onClick={() => {
              select(minute(halt.tick));
              open(halt.trade);
            }}
          >
            Trigger · {halt.trade}
          </button>
        )}
      </h2>
      {chosen?.fill && (
        <div className="deal">
          <b>{describe(chosen)}</b>
          {chosen.postings?.map((p) => (
            <div key={p.owner}>
              {p.owner} · {p.order} · Free {dollars(p.freeCash)} /{" "}
              {p.freeShares} sh · Held {dollars(p.heldCash)} / {p.heldShares} sh
            </div>
          ))}
        </div>
      )}
      <div className="flow" key={tick}>
        {rows.map((e) => (
          <div key={e.sequence}>
            <small>
              {time(e.tick)} · #{e.sequence}
            </small>
            {e.fill ? (
              <button
                aria-pressed={chosen === e}
                onClick={() => open(e.fill?.id)}
              >
                {describe(e)}
              </button>
            ) : (
              <span>{describe(e)}</span>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}

function SessionView({
  s,
  online,
  reload,
}: {
  s: Frame;
  online: boolean;
  reload: () => void;
}) {
  const [error, warn] = useState("");
  const [busy, setBusy] = useState(false);
  const base = "/" + s.sessionId;
  async function send(route: string, body: unknown) {
    setBusy(true);
    warn("");
    try {
      await request(route ? base + route : "", body);
      if (!route) reload();
    } catch (e) {
      warn(e instanceof Error ? e.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }
  const stop = busy || !online || s.complete || !!s.frozen;
  const cfg = s.config;
  const visitor = s.ranks.find((a) => a.name === "visitor")!;
  return (
    <main className="shell shock">
      <div className="headline">
        <div>
          <h1>The 09:41 Shock</h1>
          <small>HBR · Harbour Works · {modes[s.mode]}</small>
        </div>
        <span className="spacer" />
        <strong>{time(s.tick)}</strong>
        <b className={s.halted ? "trigger" : ""}>
          {s.complete
            ? "Closed"
            : s.halted
              ? "Halted until " + time(s.haltUntil)
              : s.running
                ? "Trading"
                : "Paused"}
        </b>
        <select
          aria-label="Speed"
          value={s.speed}
          disabled={stop}
          onChange={(e) =>
            send("/control", { action: "speed", speed: Number(e.target.value) })
          }
        >
          {[1, 5, 20].map((n) => (
            <option key={n} value={n}>
              {n}×
            </option>
          ))}
        </select>
        <button
          disabled={stop}
          onClick={() => send("/control", { action: "step" })}
        >
          Step 1s
        </button>
        <button
          className="primary"
          disabled={stop}
          onClick={() =>
            send("/control", { action: s.running ? "pause" : "play" })
          }
        >
          {s.running ? "Pause" : "Play"}
        </button>
      </div>
      <Editor
        config={cfg}
        busy={busy || !online}
        create={(draft) => send("", draft)}
      />
      <p>
        Active · {cfg.preset} · Seed {cfg.seed} ·{" "}
        {cfg.preset !== "Normal session" && time(cfg.shock) + " · "}Fictional
        rule · First trade down {cfg.threshold / 100}% from $100 halts new
        orders for 60s. Rearms next session.
      </p>
      {(error || s.frozen) && (
        <div role="alert">
          {s.frozen ? "Frozen · " + s.frozen.field : error}
        </div>
      )}
      <div className="metrics">
        {Object.entries({
          "Last trade": s.last ? dollars(s.last) : "—",
          Volume: s.volume,
          Spread: s.spread === null ? "—" : s.spread + "¢",
          "Within 1%": s.liquidity + " sh",
          Drawdown: pct(s.drawdown),
          "Realized volatility": pct(s.volatility),
        }).map(([k, v]) => (
          <div key={k}>
            <small>{k}</small>
            {v}
          </div>
        ))}
      </div>
      <div className="panes">
        <Inspect s={s} />
        <div>
          <section>
            <h2>
              Live depth <small>Shares at price</small>
            </h2>
            <div className="levels4">
              {[s.bids, s.asks].map((side, i) => (
                <div key={i}>
                  <small>{i ? "Asks" : "Bids"}</small>
                  {!side.length
                    ? "Empty"
                    : side.slice(0, 7).map(([price, q]) => (
                        <div key={price}>
                          {q}
                          <b>{dollars(price)}</b>
                        </div>
                      ))}
                </div>
              ))}
            </div>
          </section>
          <section>
            <h2>
              Visitor{" "}
              <small>
                {dollars(visitor.freeCash)} · {visitor.freeShares} sh free
              </small>
            </h2>
            <form
              className="visitor"
              onSubmit={(e) => {
                e.preventDefault();
                const data = new FormData(e.currentTarget);
                if (stop || s.halted) return;
                const qty = parseQuantity(String(data.get("qty")));
                const limitCents = parsePrice(String(data.get("limit")));
                if (!qty) return warn("Enter 1 to 1,000,000 whole shares.");
                if (!limitCents)
                  return warn(
                    "Enter a limit from $0.01 to $1,000,000.00 with at most two decimals.",
                  );
                const id = crypto.randomUUID();
                send("/orders", {
                  kind: "limit",
                  id,
                  order: id,
                  owner: "visitor",
                  qty,
                  limitCents,
                  side: data.get("side"),
                });
              }}
            >
              <label>
                Side
                <select name="side">
                  <option>buy</option>
                  <option>sell</option>
                </select>
              </label>
              <label>
                Shares
                <input name="qty" defaultValue="1" />
              </label>
              <label>
                Limit $<input name="limit" defaultValue="100.00" />
              </label>
              <button disabled={stop || s.halted}>Place limit</button>
            </form>
            {s.visitorOrders.map((o) => (
              <button
                key={o.id}
                disabled={stop}
                onClick={() =>
                  send("/orders", {
                    kind: "cancel",
                    id: crypto.randomUUID(),
                    order: o.id,
                    owner: "visitor",
                  })
                }
              >
                Cancel {o.side} {o.remaining} @ {dollars(o.price)}
              </button>
            ))}
          </section>
          <section>
            <h2>
              Strategy activity <small>Both sides · shares</small>
            </h2>
            <div className="activity">
              {!Object.keys(s.activity).length && (
                <small>No executions yet</small>
              )}
              {Object.entries(s.activity).map(([name, q]) => (
                <span key={name}>
                  {name} <b>{q}</b>
                </span>
              ))}
            </div>
            <details className="strategies">
              <summary>How the agents trade</summary>
              {roles
                .filter((role) => cfg.mix[role] > 0)
                .map((role) => (
                  <p key={role}>
                    <b>
                      {role} × {cfg.mix[role]}
                    </b>{" "}
                    · {strategies[role]}
                  </p>
                ))}
            </details>
          </section>
        </div>
      </div>
      <section>
        <h2>
          Portfolio ranking{" "}
          <small>
            By total P&amp;L · marked to last trade or opening reference
          </small>
        </h2>
        <div className="tablewrap">
          <table>
            <thead>
              <tr>
                {[
                  "Account",
                  "Shares",
                  "Equity",
                  "Realized",
                  "Unrealized",
                  "P&L",
                  "Max drawdown",
                ].map((t) => (
                  <th key={t}>{t}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {s.ranks.map((a) => (
                <tr key={a.name}>
                  <td>{a.name}</td>
                  <td>{a.freeShares + a.heldShares}</td>
                  {[a.value, a.realized, a.unrealized, a.pnl].map((v, i) => (
                    <td key={i}>{dollars(v)}</td>
                  ))}
                  <td>{pct(a.drawdown)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}

export default function Shock() {
  const { state, online, reload } = useFeed();
  return (
    <>
      <header>
        <div className="shell top">
          <a className="brand" aria-label="AFTERBELL terminal" href="/">
            <svg viewBox="0 0 32 30" fill="currentColor" aria-hidden="true">
              <path d="M0 26 12 4h6L6 26zm10 0L20 8l3 5-7 13zm10 0 5-9 5 9z" />
            </svg>
            AFTERBELL
          </a>
          <span className="sim">Simulation</span>
          <a href="/ten" className="switch-scenario">
            ← Ten shares
          </a>
          <a className="switch-scenario" href="/replay">
            Replay
          </a>
          <a
            className="switch-scenario"
            href="/lab"
            title="Compare a disposable faulty settlement with Ten shares"
          >
            Break the Exchange
          </a>
          <span className="spacer" />
          <small>
            {online ? "Connected" : "Connecting · data may be stale"}
          </small>
        </div>
      </header>
      {state && (
        <SessionView
          s={state}
          key={state.sessionId}
          online={online}
          reload={reload}
        />
      )}
    </>
  );
}
