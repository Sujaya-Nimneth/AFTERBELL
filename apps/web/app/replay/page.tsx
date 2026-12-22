"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { GitFork, Pause, Play, SkipBack, SkipForward } from "lucide-react";
import Experiment from "../Experiment";
import { parsePrice, parseQuantity, time, dollars } from "../market";
import {
  api,
  record,
  load,
  difference,
  Run,
  Entry,
  View,
  Intervention,
  Input,
} from "./recording";
import { Comparison, Inspector, Prints } from "./Inspect";
import "./replay.css";

type Pair = { base: Run; alt?: Run };
const changes = {
  "halt off": "Disable circuit breaker",
  "halt on": "Enable circuit breaker",
  unchanged: "No intervention",
  "prevent sales": "Prevent institutional sales",
  "remove shock": "Remove news at shock tick",
  "maker size": "Maker quote size",
  risk: "Agent risk limit",
  "rates up": "Interest rate rise",
  "earnings beat": "Earnings beat",
  "earnings miss": "Earnings miss",
  "corporate news": "Corporate announcement",
};
function units(kind: string) {
  if (kind === "risk" || kind === "maker size") return "shares";
  if (
    ["rates up", "earnings miss", "earnings beat", "corporate news"].includes(
      kind,
    )
  )
    return "¢ next tick";
  return "";
}
function intervention(f: Intervention) {
  const u = units(f.change);
  return (
    changes[f.change as keyof typeof changes] +
    (u ? " · " + f.amount + " " + u : "")
  );
}

function describeOrder(run: Run, input: Input) {
  const e = run.events.find((e) => e.commandId === input.command.id);
  if (!e) return "No receipt";
  return (
    e.detail ??
    (e.kind === "cancel"
      ? "Cancelled " + e.order
      : e.order + " · " + e.remaining + " open")
  );
}

function Ticket({ s, submit }: { s: View; submit: (order: Input) => void }) {
  const [error, fail] = useState("");
  return (
    <details>
      <summary>Visitor orders · alternative only</summary>
      <form
        className="bar"
        onSubmit={(e) => {
          e.preventDefault();
          const data = new FormData(e.currentTarget);
          const qty = parseQuantity(String(data.get("qty"))),
            limitCents = parsePrice(String(data.get("price")));
          if (!qty || !limitCents) {
            fail(
              "Use whole shares and a positive price with at most two decimal places.",
            );
            return;
          }
          const id = crypto.randomUUID();
          fail("");
          submit({
            tick: s.tick,
            command: {
              kind: "limit",
              side: data.get("side"),
              owner: "visitor",
              id,
              order: id,
              qty,
              limitCents,
            },
          });
        }}
      >
        <select name="side" aria-label="Branch side">
          <option>buy</option>
          <option>sell</option>
        </select>
        <label>
          Shares
          <input name="qty" defaultValue="1" size={5} />
        </label>
        <label>
          Limit $<input name="price" defaultValue="100.00" size={8} />
        </label>
        <button>Submit to alternative</button>
      </form>
      {error && <p role="alert">{error}</p>}
      {s.visitorOrders.map((o) => (
        <button
          key={o.id}
          onClick={() =>
            submit({
              tick: s.tick,
              command: {
                kind: "cancel",
                owner: "visitor",
                order: o.id,
                id: crypto.randomUUID(),
              },
            })
          }
        >
          Cancel {o.side} {o.remaining} @ {dollars(o.price)}
        </button>
      ))}
    </details>
  );
}

function Timeline({
  pair,
  build,
}: {
  pair: Pair;
  build: (body: object) => void;
}) {
  const { base, alt } = pair;
  const cfg = base.recipe.config;
  const fork = alt?.recipe.fork;
  const lastOrder = alt?.recipe.orders.at(-1);
  const [right, side] = useState(!!lastOrder);
  const active = right && alt ? alt : base;
  const end = Math.min(base.end, alt?.end ?? base.end);
  const pre = Math.min(cfg.shock - 1, end);
  const [tick, setTick] = useState(lastOrder?.tick ?? (alt ? end : pre));
  const [event, focus] = useState(0);
  const [playing, play] = useState(false);
  const [speed, rate] = useState(5);
  const [change, pick] = useState(fork?.change ?? "halt off");
  const [amount, size] = useState(String(fork?.amount ?? 100));
  const [error, fail] = useState("");
  const [result, show] = useState<{
    key: string;
    active: Run;
    event: number;
    left: View;
    right?: View;
    selected: View;
  }>();
  const changePoint = useMemo(
    () => (alt ? difference(base, alt) : 0),
    [base, alt],
  );
  const key = [tick, event, active.id].join("/");
  const current = result?.key === key ? result : undefined;
  const seeking = useRef(false);
  const inspect = current?.selected;
  function go(t: number, seq = 0) {
    play(false);
    focus(seq);
    setTick(Math.max(0, Math.min(end, t)));
  }
  function select(e: Entry) {
    go(e.tick, e.sequence);
  }
  function switchTo(b: boolean) {
    side(b);
    go(tick);
  }
  useEffect(() => {
    const controller = new AbortController(),
      signal = controller.signal;
    seeking.current = true;
    const view = (r: Run, n = 0) =>
      load<View>("/" + r.id + "/seek?tick=" + tick + "&event=" + n, signal);
    fail("");
    Promise.all([
      view(base, !alt ? event : 0),
      alt ? view(alt) : undefined,
      event && alt ? view(active, event) : undefined,
    ])
      .then(([left, r, selection]) => {
        if (!signal.aborted)
          show({
            key,
            active,
            event,
            left,
            right: r,
            selected: selection ?? (active === alt ? r! : left),
          });
      })
      .catch((err) => {
        if (!signal.aborted) {
          play(false);
          fail(err.message);
        }
      })
      .finally(() => {
        if (!signal.aborted) seeking.current = false;
      });
    return () => controller.abort();
  }, [key, tick, event, base, alt, active]);
  useEffect(() => {
    if (!playing) return;
    const start = performance.now(),
      origin = tick;
    const timer = setInterval(
      () => {
        if (seeking.current) return;
        const next = Math.min(
          end,
          origin + Math.floor(((performance.now() - start) * speed) / 1000),
        );
        setTick(next);
        if (next >= end) play(false);
      },
      Math.max(100, 1000 / speed),
    );
    return () => clearInterval(timer);
    // Rebase only on transport changes. The timer itself advances tick.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [playing, speed, end]);
  const entries = active.events;
  const index = event || entries.findLast((e) => e.tick <= tick)?.sequence || 1;
  const prior = entries[index - 2];
  const next = entries[index];
  const priorCmd = entries.findLast(
    (e) =>
      e.sequence < index &&
      !!e.commandId &&
      e.commandId !== entries[index - 1].commandId,
  );
  const nextCmd = entries.find(
    (e) =>
      e.sequence > index &&
      !!e.commandId &&
      e.commandId !== entries[index - 1].commandId,
  );
  const halt = entries.find((e) => e.kind === "halt");
  const trigger = halt && entries.find((e) => e.fill?.id === halt.trade);
  const startFork = (f: Intervention, orders: Input[] = []) => {
    play(false);
    build({ source: "fork", baseline: base.id, fork: f, orders });
  };
  const beforeShock = () =>
    startFork({ tick: pre, after: 0, change: "halt off", amount: 100 });
  const diff = changePoint
    ? (base.events[changePoint - 1] ?? alt?.events[changePoint - 1])
    : undefined;
  const jumped = entries.find((e) => e.kind === "news" && e.tick === cfg.shock);
  const reopen = entries.find((e) => e.kind === "reopen");
  const target = inspect && !playing && !inspect.complete && !right;
  return (
    <>
      <div className="research-title">
        <div>
          <h1>{cfg.preset} · HBR</h1>
          <small>
            Seed {cfg.seed} ·{" "}
            {Object.values(cfg.mix).reduce((a, b) => a + b, 0)} agents ·{" "}
            {cfg.threshold / 100}% halt rule · {base.recipe.inputs.length}{" "}
            external commands
          </small>
        </div>
        <button onClick={beforeShock} disabled={cfg.shock > end}>
          <GitFork />
          Compare without halt
        </button>
        <a href="/lab">Break the Exchange →</a>
      </div>
      <section className="transport">
        <div className="bar">
          <strong className="timecode">{time(tick)}</strong>
          <button
            className="primary"
            onClick={() => {
              if (!playing && tick === end) setTick(0);
              focus(0);
              play(!playing);
            }}
          >
            {playing ? (
              <>
                <Pause />
                Pause
              </>
            ) : (
              <>
                <Play />
                Play
              </>
            )}
          </button>
          <select
            aria-label="Replay speed"
            value={speed}
            onChange={(e) => rate(+e.target.value)}
          >
            {[1, 5, 10, 20].map((n) => (
              <option key={n} value={n}>
                {n}×
              </option>
            ))}
          </select>
          <button disabled={!prior} onClick={() => select(prior)}>
            <SkipBack />
            Previous event
          </button>
          <button
            disabled={!next || next.tick > end}
            onClick={() => select(next)}
          >
            Next event
            <SkipForward />
          </button>
          <button
            disabled={!priorCmd}
            onClick={() =>
              priorCmd &&
              select(entries.find((e) => e.commandId === priorCmd.commandId)!)
            }
          >
            − Command
          </button>
          <button
            disabled={!nextCmd || nextCmd.tick > end}
            onClick={() => nextCmd && select(nextCmd)}
          >
            + Command
          </button>
          <span className="spacer" />
          <span className="trade-print">● Baseline</span>
          {alt && <span className="alternate">● Alternative</span>}
        </div>
        <Prints runs={alt ? [base, alt] : [base]} tick={tick} go={go} />
        <div className="bar">
          <small>{time(0)}</small>
          <input
            aria-label="Seek time"
            type="range"
            min={0}
            max={end}
            value={tick}
            onChange={(e) => go(+e.target.value)}
          />
          <small>{time(end)}</small>
        </div>
        <div className="bar landmarks">
          <button onClick={() => go(pre)}>Before shock · {time(pre)}</button>
          {jumped && <button onClick={() => select(jumped)}>Shock</button>}
          {trigger && (
            <button onClick={() => select(trigger)}>
              Trigger · {trigger.fill?.id}
            </button>
          )}
          {halt && <button onClick={() => select(halt)}>Halt</button>}
          {reopen && <button onClick={() => select(reopen)}>Reopen</button>}
          {event > 0 && <button onClick={() => go(tick)}>Tick end</button>}
          <button onClick={() => go(end)}>Close</button>
          <select
            aria-label="Checkpoint"
            value=""
            onChange={(e) => go(+e.target.value)}
          >
            <option disabled value="">
              Checkpoint
            </option>
            {Object.keys(active.checkpoints).map((t) => (
              <option key={t} value={t}>
                {time(+t)}
              </option>
            ))}
          </select>
          <span className="spacer" />
          <small>
            All executions · {event ? "Event #" + event : "Tick " + tick} ·{" "}
            {playing ? "Playing" : "Paused"}
          </small>
        </div>
      </section>
      <section>
        <div className="bar">
          <b>Fork baseline</b>
          <select
            aria-label="Intervention"
            value={change}
            onChange={(e) => pick(e.target.value)}
          >
            {Object.entries(changes).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
          {units(change) && (
            <label>
              <input
                aria-label="Magnitude"
                type="number"
                min="1"
                max="1000"
                value={amount}
                onChange={(e) => size(e.target.value)}
              />
              {units(change)}
            </label>
          )}
          <button
            className="primary"
            disabled={
              !target ||
              (!!units(change) &&
                (!Number.isInteger(+amount) || +amount < 1 || +amount > 1000))
            }
            onClick={() =>
              startFork({
                tick,
                after: event,
                change,
                amount: units(change) ? +amount : 100,
              })
            }
          >
            <GitFork />
            Fork here
          </button>
          <small>
            {right
              ? "Select Baseline to fork again."
              : event
                ? "After atomic group #" + (inspect?.sequence ?? "…")
                : "After tick " + tick}{" "}
            · Original preserved
          </small>
          {alt && (
            <>
              <span className="spacer" />
              <button aria-pressed={!right} onClick={() => switchTo(false)}>
                Baseline
              </button>
              <button aria-pressed={right} onClick={() => switchTo(true)}>
                Alternative
              </button>
            </>
          )}
        </div>
        {fork && alt && (
          <>
            <h3>
              Would a halt have helped? · {intervention(fork)} at{" "}
              {time(fork.tick)} {fork.after ? "after #" + fork.after : ""} ·{" "}
              {alt.recipe.orders.length} extra visitor orders
            </h3>
            <p>
              Same seed, agent streams and scheduled external orders. Each
              market reacts independently. Session totals run from {time(0)}{" "}
              through {time(tick)} at tick end.
            </p>
            <div className="bar">
              {diff ? (
                <button
                  onClick={() => {
                    side(!base.events[changePoint - 1]);
                    select(diff);
                  }}
                >
                  First different event · #{changePoint}
                </button>
              ) : (
                <b>Identical event histories</b>
              )}
              {diff && (
                <small>
                  {time(diff.tick)} · {diff.commandId ?? diff.kind} ·{" "}
                  {base.events[changePoint - 1]?.reason ||
                    base.events[changePoint - 1]?.kind ||
                    "—"}{" "}
                  /{" "}
                  {alt.events[changePoint - 1]?.reason ||
                    alt.events[changePoint - 1]?.kind ||
                    "—"}
                </small>
              )}
              {current && (
                <small>
                  {current.left.sha === current.right?.sha
                    ? "State hashes match"
                    : "State hashes differ"}
                </small>
              )}
            </div>
          </>
        )}
        {result && (
          <div aria-busy={!current} className={current ? "" : "restoring"}>
            <Comparison a={result.left} b={result.right} />
          </div>
        )}
        {lastOrder && right && tick === lastOrder.tick && (
          <p role="status">Visitor · {describeOrder(active, lastOrder)}</p>
        )}
        {right &&
        fork &&
        alt &&
        inspect &&
        !playing &&
        tick >= fork.tick &&
        !event &&
        !inspect.complete ? (
          <Ticket
            s={inspect}
            submit={(input) => startFork(fork, [...alt.recipe.orders, input])}
          />
        ) : (
          <small>
            {right
              ? "Pause after the fork and select a tick before close to enter visitor orders."
              : "Read-only history. Fork here, then select Alternative to enter visitor orders."}
          </small>
        )}
      </section>
      {error && <p role="alert">{error}</p>}
      {result ? (
        <div
          aria-busy={!current}
          className={current ? "" : "restoring"}
          inert={!current}
        >
          <Inspector
            run={result.active}
            s={result.selected}
            event={result.event}
            select={select}
          />
        </div>
      ) : (
        <p role="status">Restoring {time(tick)}…</p>
      )}
      <p>
        A correctly operating exchange can still crash. Correct settlement
        cannot prevent losses or guarantee stable prices. This simulation allows
        one 60-second halt. A single run cannot establish whether a halt would
        help in a real market.
      </p>
      <details>
        <summary>Scenario, scheduled orders & state hashes</summary>
        <pre>
          {JSON.stringify(
            { recipe: active.recipe, hashes: active.checkpoints },
            null,
            2,
          )}
        </pre>
      </details>
    </>
  );
}

export default function Replay() {
  const [revision, refresh] = useState(0);
  const [pair, set] = useState<Pair>(),
    [error, fail] = useState(""),
    [progress, update] = useState<number>(),
    [interval, period] = useState(60),
    [saved, list] = useState<{ id: string; label: string }[]>([]);
  const job = useRef<AbortController | null>(null);
  async function open(source: string | object) {
    job.current?.abort();
    const controller = new AbortController(),
      signal = controller.signal;
    job.current = controller;
    update(0);
    fail("");
    try {
      const report = (n: number) => {
        if (!signal.aborted) update(n);
      };
      const result =
        typeof source === "string"
          ? { id: source, parent: undefined }
          : await record(source, signal, report);
      async function get(id: string) {
        return { ...(await load<Run>("/" + id, signal)), id };
      }
      const run = await get(result.id);
      let parent = result.parent ?? run.parent;
      if (run.recipe.fork && !parent) {
        // Early local archives did not store parent IDs. Revalidate and rebuild.
        const data = await fetch(api + "/" + run.id + "/export", { signal });
        parent = (await record(await data.blob(), signal, report)).parent;
      }
      const base = parent ? await get(parent) : run;
      const recent = await load<{ id: string; label: string }[]>("", signal);
      if (signal.aborted) return;
      list(recent);
      set({ base, alt: parent ? run : undefined });
      refresh((n) => n + 1);
    } catch (e) {
      if (!signal.aborted) fail((e as Error).message);
    } finally {
      if (!signal.aborted) update(undefined);
    }
  }
  useEffect(() => {
    const start = window.setTimeout(() => void open({ source: "crash" }), 0);
    return () => {
      window.clearTimeout(start);
      job.current?.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return (
    <Experiment>
      <div className="bar library">
        <b>Replay</b>
        <label>
          Checkpoint interval
          <select value={interval} onChange={(e) => period(+e.target.value)}>
            {[30, 60, 120, 180].map((n) => (
              <option key={n} value={n}>
                {n}s
              </option>
            ))}
          </select>
        </label>
        <button onClick={() => open({ source: "crash", interval })}>
          Flash crash
        </button>
        <button
          onClick={() => open({ source: "live", interval })}
          title="Copy the live market and simulate to close without further visitor input"
        >
          Capture live market
        </button>
        <select
          aria-label="Saved recordings"
          value=""
          onChange={(e) => open(e.target.value)}
        >
          <option disabled value="">
            Recent recordings
          </option>
          {saved.map(({ id, label }) => (
            <option key={id} value={id}>
              {label} · {id.slice(0, 6)}
            </option>
          ))}
        </select>
        <span className="spacer" />
        {pair && (
          <a href={api + "/" + pair.base.id + "/export"} download>
            Export baseline
          </a>
        )}
        {pair?.alt && (
          <a href={api + "/" + pair.alt.id + "/export"} download>
            Export alternative
          </a>
        )}
        <label className="import-file">
          Import
          <input
            aria-label="Import recording"
            type="file"
            accept=".json"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) open(file);
              e.target.value = "";
            }}
          />
        </label>
      </div>
      {error && <p role="alert">{error}</p>}
      {progress != null && (
        <section className="bar" role="status">
          Validating recording · {progress}%{" "}
          <progress value={progress} max="100" />
          <button
            onClick={() => {
              job.current?.abort();
              update(undefined);
            }}
          >
            Cancel replay
          </button>
        </section>
      )}
      {pair && <Timeline key={revision} pair={pair} build={open} />}
    </Experiment>
  );
}
