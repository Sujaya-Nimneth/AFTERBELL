"use client";
import { useEffect, useRef, useState } from "react";
import {
  ArrowDownRight,
  ArrowUpRight,
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  CircleCheck,
  Clock3,
  Layers3,
  ListOrdered,
  Minus,
  Play,
  Plus,
  RotateCcw,
  ShieldCheck,
  SkipForward,
  SlidersHorizontal,
  X,
  Activity,
  Waves,
  Info,
} from "lucide-react";
import {
  Balance,
  KernelInfo,
  kernelInfo,
  Mode,
  modes,
  Command,
  Fill,
  Owner,
  Posting,
  Side,
  Snapshot,
  dollars,
  names,
  owners,
  parsePrice,
  parseQuantity,
  Rejection,
  request,
  time,
} from "../market";

function Header({
  state,
  offline,
  info,
  busy,
  onSelect,
}: {
  state?: Snapshot;
  offline: boolean;
  info?: KernelInfo;
  busy: boolean;
  onSelect: (mode: Mode) => Promise<void>;
}) {
  const [warning, setWarning] = useState("");
  const label = info
    ? modes[info.mode] +
      " · Rattle " +
      info.rattle.targets.program.toLowerCase() +
      (info.rattle.origin === "Archived" ? " (archived)" : "")
    : "Kernel status";
  const results = info && [
    ["AnTT mathematical laws", info.model.targets.laws],
    ["AnTT mutation detected", info.model.targets.mutation],
    ["Rattle program", info.rattle.targets.program],
    ["Rattle mutation detected", info.rattle.targets.mutation],
    ["Trace comparison", info.rattle.targets.differential],
  ];
  const dialog = useRef<HTMLDialogElement>(null);
  return (
    <header>
      <div className="shell top">
        <a href="/" aria-label="AFTERBELL terminal" className="brand">
          <svg
            width="32"
            height="30"
            viewBox="0 0 32 30"
            fill="currentColor"
            aria-hidden="true"
          >
            <path d="M0 26 12 4h6L6 26zm10 0L20 8l3 5-7 13zm10 0 5-9 5 9z" />
          </svg>
          AFTERBELL
        </a>
        <span className="sim">Simulation</span>
        <a className="switch-scenario" href="/shock">
          The 09:41 Shock →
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
        <div className="spacer" />
        <span className={"connection " + (offline ? "down" : "")}>
          <i />
          {offline ? "Offline" : state ? "Connected" : "Connecting"}
        </span>
        <span className="clock">
          <Clock3 />
          {time(state?.commands.length ?? 0)}
        </span>
        <button className="engine" onClick={() => dialog.current?.showModal()}>
          <ShieldCheck />
          {label} <ChevronRight />
        </button>
        <dialog ref={dialog}>
          <button
            className="close"
            aria-label="Close"
            onClick={() => dialog.current?.close()}
          >
            <X />
          </button>
          <h2>Kernel &amp; evidence</h2>
          {info && (
            <>
              <label className="mode">
                Execution mode
                <select
                  value={info.mode}
                  disabled={busy || offline || info.locked}
                  onChange={async (e) => {
                    setWarning("");
                    try {
                      await onSelect(e.target.value as Mode);
                    } catch (err) {
                      setWarning(
                        err instanceof Error ? err.message : "Switch failed.",
                      );
                    }
                  }}
                >
                  {Object.entries(modes).map(([id, name]) => (
                    <option
                      key={id}
                      value={id}
                      disabled={id !== "reference" && !!info.unavailable}
                    >
                      {name}
                    </option>
                  ))}
                </select>
              </label>
              {warning && <p role="alert">{warning}</p>}
              {info.locked && <p>Reset the session to change modes.</p>}
              <p>
                Four decisions cover fill size, settlement, priority between two
                eligible orders and cancellation. Python manages the book,
                reservations and retries. Compare freezes on the first
                difference.
              </p>
              {info.unavailable && (
                <p className="blocked">{info.unavailable}</p>
              )}
              <dl className="proofs">
                {results?.map(([name, outcome]) => (
                  <div key={name}>
                    <dt>{name}</dt>
                    <dd data-outcome={outcome}>{outcome}</dd>
                  </div>
                ))}
              </dl>
              <p>
                Rattle revision <code>{info.rattle.revision.slice(0, 12)}</code>
              </p>
              {(
                [
                  ["AnTT", info.model],
                  ["Rattle", info.rattle],
                ] as const
              ).map(
                ([kind, run]) =>
                  run.at && (
                    <p className="provenance" key={kind}>
                      {kind} · {run.origin} · {run.platform}
                      <br />
                      {run.at} · Source {run.sourceDigest?.slice(0, 12)}
                    </p>
                  ),
              )}
              <p>
                Simulation only. The research compiler is unaudited. Neither a
                mathematical proof nor a trace test verifies the whole exchange.
              </p>
            </>
          )}
        </dialog>
      </div>
    </header>
  );
}

function Avatar({ owner }: { owner: Owner }) {
  return (
    <span className={"avatar " + owner} aria-hidden="true">
      {owner}
    </span>
  );
}

type Send = (command: Command) => void;
function Sequence({
  s,
  selected,
  manual,
  send,
  busy,
}: {
  s: Snapshot;
  selected?: Fill;
  manual: boolean;
  send: Send;
  busy: boolean;
}) {
  const commands = manual ? s.commands : s.example;
  const count = s.commands.length;
  const scroll = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (manual && scroll.current)
      scroll.current.scrollTop = scroll.current.scrollHeight;
  }, [manual, count]);
  return (
    <section className="sequence">
      <h2>
        <ListOrdered />
        {manual ? "Order sequence" : "Ten shares"}
        <span className="spacer" />
        <small>{manual ? count + " commands" : `Step ${count} of 4`}</small>
      </h2>
      {!manual && (
        <p className="intro">
          One seller offers 10 shares. Two buyers each want 7.
        </p>
      )}
      <div className="timeline" ref={scroll}>
        {commands.map((c, i) => {
          const done = i < count,
            next = i === count;
          const order = s.orders[c.order];
          const active =
            c.kind !== "cancel" &&
            [selected?.maker, selected?.taker].includes(c.order);
          const open = done && c.kind !== "cancel" && order?.remaining > 0;
          const release =
            c.kind === "cancel" && done
              ? s.ledger.find((row) => row.command === c.id)
              : undefined;
          const status = !done
            ? next
              ? "Next"
              : "Queued"
            : c.kind === "cancel"
              ? "Released"
              : order.cancelled
                ? order.closeReason === "SELF_MATCH"
                  ? "Self-match"
                  : order.cancelled + " cancelled"
                : open
                  ? `${order.remaining} open`
                  : "Filled";
          return (
            <div
              key={c.id}
              className={
                "event " +
                (next ? "next " : done ? "done " : "") +
                (active ? "highlight" : "")
              }
            >
              <span className="node">{done ? <Check /> : i + 1}</span>
              <div className="eventInner">
                <span className="participant">
                  <Avatar owner={c.owner} />
                  {names[c.owner]}
                </span>
                {c.kind !== "cancel" ? (
                  <span className="action">
                    <b className={c.side}>
                      {c.side === "buy" ? "Buy" : "Sell"} {c.qty}
                    </b>{" "}
                    <span>
                      {c.kind === "market"
                        ? c.side === "buy"
                          ? "≤"
                          : "≥"
                        : "@"}
                    </span>{" "}
                    {dollars(c.limitCents)}
                    {(c.kind === "market" || c.tif === "IOC") && (
                      <span className="execution">
                        {c.kind === "market" ? "Market" : "Limit"} · IOC ·{" "}
                        {order.filled} filled
                      </span>
                    )}
                  </span>
                ) : next ? (
                  <button
                    className="cancel"
                    disabled={busy}
                    onClick={() => send(c)}
                  >
                    Cancel remainder
                  </button>
                ) : (
                  <span>
                    {release
                      ? release.freeCash
                        ? dollars(release.freeCash)
                        : release.freeShares + " shares"
                      : "Cancel remainder"}
                  </span>
                )}
                <code>{c.order}</code>
                {manual && open ? (
                  <button
                    className="cancel"
                    disabled={busy}
                    onClick={() =>
                      send({
                        kind: "cancel",
                        owner: c.owner,
                        order: c.order,
                        id: crypto.randomUUID(),
                      })
                    }
                  >
                    Cancel {order.remaining}
                  </button>
                ) : (
                  <small>{status}</small>
                )}
              </div>
            </div>
          );
        })}
      </div>
      <div className="ownership">
        <div className="line">
          <strong>Share ownership</strong>
          <span className="spacer" />
          {s.shares} shares
        </div>
        <div className="units">
          {owners.map((o) =>
            Array.from(
              { length: s.accounts[o].freeShares + s.accounts[o].heldShares },
              (_, i) => <div key={o + i} className={o} title={names[o]} />,
            ),
          )}
        </div>
        <div className="legend">
          {owners.map((o) => (
            <span key={o}>
              <i className={o} />
              {names[o]}{" "}
              <b>{s.accounts[o].freeShares + s.accounts[o].heldShares}</b>
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}

function Market({
  s,
  selected,
  select,
}: {
  s: Snapshot;
  selected?: Fill;
  select: (f: Fill) => void;
}) {
  const levels = new Map<number, { buy: number; sell: number }>();
  for (const o of Object.values(s.orders)) {
    if (!o.remaining) continue;
    const level = levels.get(o.limitCents) ?? { buy: 0, sell: 0 };
    level[o.side] += o.remaining;
    levels.set(o.limitCents, level);
  }
  const prices = Array.from(
    new Set([
      ...levels.keys(),
      ...[-2, -1, 0, 1, 2].map((i) => s.referenceCents + i * 100),
    ]),
  ).sort((a, b) => b - a);
  return (
    <div className="market">
      <section className="book">
        <h2>
          <Layers3 />
          Order book
          <span className="spacer" />
          <small>
            {levels.size === 0
              ? "Empty"
              : levels.size === 1
                ? "1 level"
                : levels.size + " levels"}
          </small>
        </h2>
        <div className="depth labels">
          <span className="buy">Bid qty</span>
          <span>Price</span>
          <span className="sell">Ask qty</span>
        </div>
        <div className="levels">
          {prices.map((p) => {
            const l = levels.get(p);
            return (
              <div
                className={"depth " + (p === s.referenceCents ? "ref" : "")}
                key={p}
              >
                <span className={l?.buy ? "buy" : ""}>{l?.buy || "—"}</span>
                <strong>{dollars(p)}</strong>
                <span className={l?.sell ? "sell" : ""}>{l?.sell || "—"}</span>
              </div>
            );
          })}
        </div>
      </section>
      <section className="tape">
        <h2>
          <Activity />
          Time &amp; sales
          <span className="spacer" />
          <small>
            {s.fills.length} {s.fills.length === 1 ? "fill" : "fills"} ·{" "}
            {s.volume} {s.volume === 1 ? "share" : "shares"}
          </small>
        </h2>
        <div className="sale labels">
          <span>Time</span>
          <span>Price</span>
          <span>Qty</span>
        </div>
        <div className="sales">
          {s.fills.length ? (
            s.fills
              .slice()
              .reverse()
              .map((f) => (
                <button
                  key={f.id}
                  className="sale"
                  aria-pressed={selected?.id === f.id}
                  onClick={() => select(f)}
                >
                  <span>{time(f.tick)}</span>
                  <span className={f.side}>
                    {f.side === "buy" ? <ArrowUpRight /> : <ArrowDownRight />}
                    {dollars(f.priceCents)}
                  </span>
                  <b>{f.qty}</b>
                </button>
              ))
          ) : (
            <div className="empty">No trades yet</div>
          )}
        </div>
      </section>
    </div>
  );
}

function Ticket({ s, send, busy }: { s: Snapshot; send: Send; busy: boolean }) {
  const [owner, setOwner] = useState<Owner>("A");
  const [side, setSide] = useState<Side>("buy");
  type Mode = "GTC" | "IOC" | "market";
  const [mode, setMode] = useState<Mode>("GTC");
  const market = mode === "market";
  const priceLabel = market
    ? side === "buy"
      ? "Price cap"
      : "Price floor"
    : "Limit price";
  const [qty, setQty] = useState("7");
  const [price, setPrice] = useState("101.00");
  const [invalid, setInvalid] = useState("");
  const a = s.accounts[owner];
  const cents = parsePrice(price);
  const quantity = parseQuantity(qty);
  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!quantity) return setInvalid("Enter 1 to 1,000,000 whole shares.");
    if (!cents)
      return setInvalid("Enter $0.01 to $1,000,000 with up to two decimals.");
    let next = s.sequence + 1;
    while (Object.hasOwn(s.orders, "m" + next)) next++;
    send({
      ...(market
        ? { kind: "market" as const }
        : { kind: "limit" as const, tif: mode }),
      id: crypto.randomUUID(),
      order: "m" + next,
      side,
      owner,
      qty: quantity,
      limitCents: cents,
    });
  }
  return (
    <section className="ticket">
      <h2>
        <SlidersHorizontal />
        Order ticket
        <span className="spacer" />
        <select
          className="orderType"
          aria-label="Order type"
          value={mode}
          onChange={(e) => {
            setMode(e.target.value as Mode);
            setInvalid("");
          }}
        >
          <option value="GTC">Limit · GTC</option>
          <option value="IOC">Limit · IOC</option>
          <option value="market">Market · IOC</option>
        </select>
      </h2>
      <form onSubmit={submit} onChange={() => setInvalid("")}>
        <div className="switch">
          {(["buy", "sell"] as const).map((v) => (
            <button
              type="button"
              key={v}
              className={v}
              aria-pressed={side === v}
              onClick={() => setSide(v)}
            >
              {v === "buy" ? "Buy" : "Sell"}
            </button>
          ))}
        </div>
        <label>
          Account
          <div className="input account">
            <Avatar owner={owner} />
            <select
              aria-label="Account"
              value={owner}
              onChange={(e) => setOwner(e.target.value as Owner)}
            >
              {owners.map((o) => (
                <option key={o} value={o}>
                  {names[o]}
                </option>
              ))}
            </select>
            <ChevronDown />
          </div>
        </label>
        <div className="line available">
          Available
          <span className="spacer" />
          {dollars(a.freeCash)} · {a.freeShares} shares
        </div>
        <label>
          Quantity
          <div className="input quantity">
            <button
              type="button"
              aria-label="Decrease quantity"
              onClick={() => setQty(String(Math.max(1, +qty - 1 || 1)))}
            >
              <Minus />
            </button>
            <input
              aria-label="Quantity"
              inputMode="numeric"
              value={qty}
              onChange={(e) => setQty(e.target.value)}
            />
            <button
              type="button"
              aria-label="Increase quantity"
              onClick={() => setQty(String(Math.min(1000000, +qty + 1 || 1)))}
            >
              <Plus />
            </button>
          </div>
        </label>
        <label>
          {priceLabel}
          <div className="input price">
            $
            <input
              aria-label={priceLabel}
              inputMode="decimal"
              value={price}
              onChange={(e) => setPrice(e.target.value)}
            />
            USD
          </div>
        </label>
        <div className="line value">
          {market
            ? side === "buy"
              ? "Value at cap"
              : "Value at floor"
            : "Order value"}
          <span className="spacer" />
          <strong>{cents && quantity ? dollars(quantity * cents) : "—"}</strong>
        </div>
        {mode !== "GTC" && (
          <small className="expiry">
            Fill immediately and cancel any remainder.
          </small>
        )}
        {invalid && <div role="alert">{invalid}</div>}
        <button className={"submit " + side} disabled={busy}>
          {side === "buy" ? "Buy" : "Sell"} {s.symbol}
        </button>
      </form>
    </section>
  );
}

function Amounts({ row, delta = false }: { row: Balance; delta?: boolean }) {
  return (
    <>
      {(["freeCash", "heldCash", "freeShares", "heldShares"] as const).map(
        (key) => {
          const n = row[key];
          return (
            <td
              key={key}
              className={
                delta && n ? (n > 0 ? "buy" : "sell") : n ? "" : "zero"
              }
            >
              {delta && n > 0 ? "+" : ""}
              {key.endsWith("Cash") ? dollars(n) : n}
            </td>
          );
        },
      )}
    </>
  );
}

function Entry({ row, active }: { row: Posting; active: boolean }) {
  return (
    <tr className={active ? "posting highlight" : "posting"}>
      <td>
        <code title={row.command}>{row.trade ?? row.order}</code>{" "}
        {names[row.owner]} · {row.reason}
      </td>
      <Amounts row={row} delta />
    </tr>
  );
}

function Ledger({
  s,
  selected,
  select,
}: {
  s: Snapshot;
  selected?: Fill;
  select: (f?: Fill) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const entries = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (selected) entries.current?.scrollIntoView({ block: "nearest" });
  }, [selected]);
  const open = expanded || !!selected;
  return (
    <section className={selected ? "ledger inspecting" : "ledger"}>
      <h2>
        <BookOpen />
        Account ledger
        <span className="reconciled">
          <CircleCheck />
          Reconciled
        </span>
        <span className="spacer" />
        <button
          aria-expanded={open}
          onClick={() => {
            select();
            setExpanded(!open);
          }}
        >
          {open ? "Hide entries" : "Show entries"}
          <ChevronDown />
        </button>
      </h2>
      <div className="tablewrap balances">
        <table aria-label="Balances">
          <thead>
            <tr>
              <th>Account</th>
              <th>Free cash</th>
              <th>Held cash</th>
              <th>Free shares</th>
              <th>Held shares</th>
            </tr>
          </thead>
          <tbody>
            {owners.map((o) => (
              <tr key={o}>
                <td>
                  <Avatar owner={o} />
                  {names[o]}
                </td>
                <Amounts row={s.accounts[o]} />
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td>System total</td>
              <td colSpan={2}>
                {dollars(s.cash)} <span>cash</span>
              </td>
              <td colSpan={2}>
                {s.shares} <span>shares</span>
              </td>
            </tr>
          </tfoot>
        </table>
      </div>
      {open && (
        <>
          <div className="line subhead">
            {selected ? (
              <>
                Fill {selected.id} · {selected.maker} → {selected.taker} ·{" "}
                {selected.qty} @ {dollars(selected.priceCents)}
                <span className="spacer" />
                <button
                  onClick={() => {
                    select(undefined);
                    setExpanded(true);
                  }}
                >
                  All entries
                  <X />
                </button>
              </>
            ) : (
              "Ledger entries"
            )}
          </div>
          {!s.ledger.length ? (
            <div className="empty">No entries yet</div>
          ) : (
            <div className="tablewrap" ref={entries}>
              <table aria-label="Ledger entries">
                <thead>
                  <tr>
                    <th>Entry</th>
                    <th>Δ Free cash</th>
                    <th>Δ Held cash</th>
                    <th>Δ Free shares</th>
                    <th>Δ Held shares</th>
                  </tr>
                </thead>
                <tbody>
                  {s.ledger
                    .slice()
                    .reverse()
                    .filter((row) => !selected || selected.id === row.trade)
                    .map((row, i) => (
                      <Entry key={i} row={row} active={!!selected} />
                    ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}

export default function Home() {
  const [s, setSnapshot] = useState<Snapshot>();
  const [info, setInfo] = useState<KernelInfo>();
  const [selected, select] = useState<Fill>();
  const [busy, setBusy] = useState(false);
  const [offline, setOffline] = useState(false);
  const [error, setError] = useState("");
  const [generation, setGeneration] = useState(0);
  useEffect(() => {
    let live = true;
    Promise.all([request("snapshot"), kernelInfo()])
      .then(([state, status]) => {
        if (live) {
          setSnapshot(state);
          setInfo(status);
        }
      })
      .catch(() => {
        if (live) setOffline(true);
      });
    return () => {
      live = false;
    };
  }, []);
  async function execute(commands: Command[], reset = false) {
    setBusy(true);
    setError("");
    select(undefined);
    try {
      if (reset) {
        setSnapshot(await request("reset"));
        setGeneration((n) => n + 1);
      }
      for (const [i, command] of commands.entries()) {
        if (i) await new Promise((resolve) => setTimeout(resolve, 650));
        setSnapshot(await request("commands", command));
      }
    } catch (err) {
      if (err instanceof Rejection) {
        setError(err.message);
        try {
          setSnapshot(await request("snapshot"));
        } catch {
          setOffline(true);
        }
      } else setOffline(true);
    } finally {
      try {
        setInfo(await kernelInfo());
      } catch {
        setOffline(true);
      }
      setBusy(false);
    }
  }
  async function switchMode(mode: Mode) {
    setBusy(true);
    try {
      setInfo(await kernelInfo(mode));
      setError("");
    } finally {
      setBusy(false);
    }
  }
  const failure = info?.frozen;
  const disabled = busy || offline || !!failure;
  const manual = s?.manual ?? false;
  const count = s?.commands.length ?? 0;
  const last = s?.fills.at(-1);
  const latest = s?.ledger.at(-1);
  const released = latest && s?.orders[latest.order];
  const send: Send = (c) => execute([c]);
  return (
    <>
      <Header
        state={s}
        offline={offline}
        info={info}
        busy={busy}
        onSelect={switchMode}
      />
      <main className="shell">
        {offline && (
          <div role="alert">
            Exchange disconnected. Figures may be stale.
            <button onClick={() => location.reload()}>Reconnect</button>
          </div>
        )}
        {s && (
          <>
            <div className="toolbar">
              <div className="instrument">
                <div className="symbol">
                  <Waves />
                </div>
                <div>
                  <h1>{s.symbol}</h1>
                  <span>Harbour Works</span>
                </div>
                <div className="quote">
                  <b>{dollars(last?.priceCents ?? s.referenceCents)}</b>
                  <span>{last ? "Last trade" : "Reference price"}</span>
                </div>
              </div>
              <div className="controls">
                <button
                  className="reset"
                  disabled={busy || offline}
                  onClick={() => execute([], true)}
                >
                  <RotateCcw />
                  Reset
                </button>
                <button
                  disabled={disabled || manual || count >= 4}
                  onClick={() => send(s.example[count])}
                >
                  <SkipForward />
                  Step
                </button>
                <button
                  className="run"
                  disabled={disabled || manual || count >= 3}
                  onClick={() => execute(s.example.slice(count, 3))}
                >
                  <Play />
                  Run example
                </button>
              </div>
            </div>
            {failure && (
              <div role="alert">
                <Info />
                Kernel frozen · {failure.field} ·{" "}
                {failure.reason ??
                  "expected " +
                    String(failure.expected) +
                    ", got " +
                    String(failure.actual)}
                . Reset to retry.
              </div>
            )}
            {error && !failure && (
              <div role="alert">
                <Info />
                {error}
                <button aria-label="Dismiss" onClick={() => setError("")}>
                  <X />
                </button>
              </div>
            )}
            <div className="desk">
              <Sequence
                s={s}
                manual={manual}
                selected={selected}
                send={send}
                busy={disabled}
              />
              <Market
                s={s}
                selected={selected}
                select={(f) => select(f.id === selected?.id ? undefined : f)}
              />
              <Ticket s={s} send={send} busy={disabled} key={generation} />
            </div>
            <Ledger s={s} selected={selected} select={select} />
            <div className="note" role="status">
              <Info />
              {latest?.reason === "Release"
                ? (released?.closeReason === "SELF_MATCH"
                    ? "Self-match prevented. "
                    : released?.closeReason === "IOC"
                      ? "IOC remainder cancelled. "
                      : "") +
                  `Released ${latest.freeCash ? dollars(latest.freeCash) : latest.freeShares + " shares"} to ${names[latest.owner]}.`
                : manual
                  ? "Manual session. Reset to start the ten-share example."
                  : last
                    ? "Select a fill in Time & sales to inspect both sides of the trade."
                    : "Run example pauses before cancellation so you can inspect the remaining bid."}
            </div>
          </>
        )}
      </main>
    </>
  );
}
