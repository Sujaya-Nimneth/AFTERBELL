import { useState, useEffect, useMemo } from "react";
import {
  ArrowDownRight,
  ArrowUpRight,
  ArrowRight,
  Layers,
  GitFork,
  ReceiptText,
} from "lucide-react";
import {
  dollars,
  parsePrice,
  parseQuantity,
  time,
  KernelInfo,
  Balance,
} from "../market";
import { Entry, load } from "../replay/recording";
import { describe } from "../replay/Inspect";
import { Desk, Screen } from "./session";

const id = (s?: string) => (s && s.length > 14 ? s.slice(0, 8) + "…" : s);
const signed = (n: number, money = false) =>
  (n > 0 ? "+" : "") + (money ? dollars(n) : n);
const tone = (side?: string) => (side === "buy" ? "positive" : "negative");

export function Book({ s }: { s: Screen }) {
  const high = Math.max(1, ...s.asks.concat(s.bids).map((a) => a[1]));
  function side(bids: boolean) {
    let total = 0;
    const rows = (bids ? s.bids : s.asks).map(([p, q]) => {
      total += q;
      return (
        <div key={p} className="level">
          <span>{dollars(p)}</span>
          <span>{q}</span>
          <span>{total}</span>
          <div style={{ width: (100 * q) / high + "%" }} />
        </div>
      );
    });
    return (
      <div
        className={bids ? "bidRows" : "askRows"}
        aria-label={bids ? "Bids" : "Asks"}
        tabIndex={0}
      >
        {rows.length ? rows : <small>{bids ? "No bids" : "No asks"}</small>}
      </div>
    );
  }
  return (
    <section className="bookPane">
      <div className="paneHead">
        <Layers />
        <h2>Order book</h2>
        <span className="spacer" />
        <small className="monoMeta">
          {s.bids.length + s.asks.length} levels
        </small>
      </div>
      <div className="level headings">
        <span>Price USD</span>
        <span>Size</span>
        <span>Total</span>
      </div>
      {side(false)}
      <div className="mid">
        <b className="negative">Ask ↑</b>
        <span className="spreadVal">
          {s.spread == null
            ? s.bids.length + s.asks.length
              ? "No spread"
              : "Empty book"
            : "Spread " + dollars(s.spread)}
        </span>
        <b className="positive">Bid ↓</b>
      </div>
      {side(true)}
    </section>
  );
}

type Props = {
  d: Desk;
  s: Screen;
  selected?: Entry;
  choose: (e: Entry) => void;
};

export function Detail({
  s,
  d,
  selected: e,
  choose,
  ledger,
}: { ledger: () => void } & Props) {
  const [side, setSide] = useState("buy"),
    [error, fail] = useState("");
  const fork = d.run?.recipe.fork;
  const visitor = s.ranks.find((a) => a.name === "visitor")!;
  const trading = d.isLive || (!!fork && s.tick >= fork.tick && !d.event);
  const locked =
    d.busy ||
    !!d.pending ||
    !d.online ||
    s.complete ||
    !!s.frozen ||
    (!d.isLive && d.playing);
  const f = e?.fill;
  return (
    <section className="detailPane">
      <div className="paneHead">
        <ReceiptText />
        <h2>
          {trading ? "Order ticket" : f ? "Trade detail" : "Event detail"}
        </h2>
        <div className="spacer" />
        <small className="recordStamp">
          {trading ? "Visitor" : "#" + (e?.sequence ?? s.sequence)}
        </small>
      </div>
      {trading ? (
        <form
          className="manual"
          onSubmit={(ev) => {
            ev.preventDefault();
            if (locked || s.halted) return;
            const data = new FormData(ev.currentTarget),
              qty = parseQuantity(String(data.get("qty"))),
              limitCents = parsePrice(String(data.get("price")));
            if (!qty || !limitCents) {
              fail(
                !qty
                  ? "Enter 1 to 1,000,000 whole shares."
                  : "Enter $0.01 to $1,000,000 with up to two decimals.",
              );
              return;
            }
            fail("");
            const id = crypto.randomUUID();
            void d.trade({
              id,
              order: id,
              kind: "limit",
              owner: "visitor",
              side,
              qty,
              limitCents,
            });
          }}
        >
          <div className="toggle">
            {["buy", "sell"].map((k) => (
              <button
                key={k}
                type="button"
                aria-pressed={side === k}
                onClick={() => setSide(k)}
              >
                {k === "buy" ? "Buy" : "Sell"}
              </button>
            ))}
          </div>
          <label>
            Quantity
            <input inputMode="numeric" name="qty" defaultValue="1" />
          </label>
          <label>
            Limit price
            <input
              inputMode="decimal"
              name="price"
              defaultValue={((s.last ?? 10000) / 100).toFixed(2)}
            />
          </label>
          <small className="monoMeta">
            {dollars(visitor.freeCash)} · {visitor.freeShares} shares free
          </small>
          {error && <p role="alert">{error}</p>}
          <button
            className={side === "buy" ? "action" : "action sellAction"}
            disabled={locked || s.halted}
          >
            {s.halted
              ? "Trading halted"
              : s.complete
                ? "Session closed"
                : side === "buy"
                  ? "Buy HBR"
                  : "Sell HBR"}
          </button>
          {s.visitorOrders.map((o) => (
            <button
              className="outline"
              type="button"
              key={o.id}
              disabled={locked}
              onClick={() =>
                d.trade({
                  id: crypto.randomUUID(),
                  owner: "visitor",
                  kind: "cancel",
                  order: o.id,
                })
              }
            >
              Cancel {o.side} {o.remaining} @ {dollars(o.price)}
            </button>
          ))}
        </form>
      ) : (
        <div className="trace">
          {e && f ? (
            <>
              <div className="fillHero">
                <div>
                  <span className={tone(f.side)}>
                    {f.side === "buy" ? <ArrowUpRight /> : <ArrowDownRight />}
                    {f.side === "buy" ? "Buy" : "Sell"} · {f.id}
                  </span>
                  <small className="monoMeta">{time(e.tick)}</small>
                </div>
                <div className="fillPriceRow">
                  <strong>{dollars(f.priceCents)}</strong>
                  <small className="monoMeta"> × {f.qty} sh</small>
                </div>
              </div>
              <dl className="orderRefs">
                {[
                  ["Maker", f.maker],
                  ["Taker", f.taker],
                ].map(([name, key]) => (
                  <div key={name}>
                    <dt>{name}</dt>
                    <dd>
                      <button
                        className="idButton"
                        onClick={() => {
                          const order = d.visible.find(
                            (r) => r.order === key && r.side,
                          );
                          if (order) choose(order);
                        }}
                        title={key}
                      >
                        {id(key)} <ArrowRight />
                      </button>
                    </dd>
                  </div>
                ))}
              </dl>
              {e.postings && e.postings.length > 0 && (
                <div className="postingsBox">
                  {e.postings.map((p) => (
                    <div className="party" key={p.owner}>
                      <b>{p.owner}</b>
                      <div>
                        <span
                          className={
                            p.freeShares + p.heldShares > 0
                              ? "positive"
                              : "negative"
                          }
                        >
                          {signed(p.freeShares + p.heldShares)} sh
                        </span>
                        <span>{signed(p.freeCash + p.heldCash, true)}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
              <button className="outline" onClick={ledger}>
                View ledger <ArrowRight />
              </button>
            </>
          ) : (
            <div className="eventNote">
              <b className="monoMeta">{e ? time(e.tick) : time(s.tick)}</b>
              <p>{e ? describe(e) : "No executions yet"}</p>
              {e?.commandId &&
                d.visible
                  .filter((x) => x.commandId === e.commandId && x.fill)
                  .map((x) => (
                    <button
                      key={x.sequence}
                      className="outline"
                      onClick={() => choose(x)}
                    >
                      Inspect {x.fill!.id} · {dollars(x.fill!.priceCents)}
                    </button>
                  ))}
            </div>
          )}
          <div className="caseDossier">
            <div className="dossierTop">
              <span className="dossierTab">Case File</span>
              <span className="dossierRef">SEED {s.config.seed}</span>
            </div>
            <div className="dossierMeta">
              <span>AFTERBELL · Harbour Works</span>
              <span>
                {s.frozen ? "Frozen" : s.halted ? "Halt active" : "Reconciled"}
              </span>
            </div>
          </div>
          {fork ? (
            <button
              className="outline"
              disabled={d.busy || !d.online}
              onClick={() => d.go(Math.max(s.tick, fork.tick))}
            >
              Return to branch ticket
            </button>
          ) : (
            <button className="outline" disabled={locked} onClick={d.fork}>
              <GitFork />
              Fork here to trade
            </button>
          )}
        </div>
      )}
    </section>
  );
}

export function Proof({ info }: { info?: KernelInfo }) {
  if (!info) return <p>Evidence unavailable. Reconnect to check status.</p>;
  return (
    <div className="report">
      <p>
        Bounded fill size, settlement, two-order priority and cancellation.
        Replay and the full exchange are outside this proof.
      </p>
      {[info.rattle, info.model].map((r, i) => (
        <div key={i}>
          <b>
            {i ? "AnTT laws" : "Rattle kernel"} · {r.origin}
          </b>
          <dl>
            {Object.entries(r.targets).map(([name, result]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd className={result === "Passed" ? "positive" : "amber"}>
                  {result}
                </dd>
              </div>
            ))}
          </dl>
          <small>
            {r.platform} {r.at} · Source{" "}
            {r.sourceDigest?.slice(0, 12) ?? "unchecked"} · Revision{" "}
            {r.revision.slice(0, 12)}
          </small>
        </div>
      ))}
      {info.unavailable && <p>{info.unavailable}</p>}
      <a href="/ten">Execution settings in Ten shares</a>
    </div>
  );
}

const tabs = ["Trade tape", "Orders", "Accounts", "Ledger", "Verification"];
type Hold = Balance & { command: string; owner: string; reason: string };
function useHolds(s: Screen, enabled: boolean, runId?: string) {
  const live = "sessionId" in s;
  const key = enabled ? (live ? s.sessionId : runId) : undefined;
  const sequence = live ? s.sequence : 0;
  const [result, save] = useState<{
    key: string;
    holds: Map<string, Hold>;
    failed?: boolean;
  }>();
  useEffect(() => {
    if (!key) return;
    const controller = new AbortController();
    load<Hold[]>("/" + key + "/reservations?live=" + live, controller.signal)
      .then((rows) => {
        if (!controller.signal.aborted)
          save({ key, holds: new Map(rows.map((row) => [row.command, row])) });
      })
      .catch(() => {
        if (!controller.signal.aborted)
          save({ key, holds: new Map(), failed: true });
      });
    return () => controller.abort();
  }, [key, live, sequence]);
  return result?.key === key ? result : undefined;
}

export function Audit({
  d,
  s,
  selected,
  choose,
  tab,
  change,
}: { tab: string; change: (tab: string) => void } & Props) {
  const rows = useMemo(() => d.visible.slice().reverse(), [d.visible]);
  const [owner, filter] = useState("");
  const involved = (e: Entry, name: string) =>
    e.owner === name || e.buyer === name || e.seller === name;
  const include = (e: Entry) => !owner || involved(e, owner);
  const tape =
    tab === "Trade tape" ? rows.filter((e) => e.fill && include(e)) : [];
  const holds = useHolds(s, tab === "Ledger", d.run?.id);
  // Only attach a reservation to the originating command in the visible prefix.
  const ledger =
    tab !== "Ledger"
      ? []
      : rows.flatMap((e) => {
          const hold =
            e.commandId && (e.kind === "limit" || e.kind === "market")
              ? holds?.holds.get(e.commandId)
              : undefined;
          const posting = e.posting ?? hold;
          return (e.postings ?? (posting ? [posting] : []))
            .filter((p) => !owner || p.owner === owner)
            .map((p) => ({ p, e }));
        });
  const related = (e: Entry) =>
    !!selected?.fill &&
    (e.order === selected.fill.maker || e.order === selected.fill.taker);
  const orders =
    tab !== "Orders"
      ? []
      : rows.filter((e) => e.order && e.kind !== "release" && include(e));
  if (tab === "Orders" && selected?.fill)
    orders.sort((a, b) => Number(related(b)) - Number(related(a)));
  const session = "sessionId" in s ? s.sessionId : d.run?.id;
  useEffect(() => filter(""), [session, tab, d.event]);
  const account = tab === "Accounts";
  const headings =
    tab === "Ledger"
      ? [
          "Time",
          "Account",
          "Entry",
          "Free cash",
          "Held cash",
          "Free sh",
          "Held sh",
        ]
      : account
        ? ["Account", "Free cash", "Held cash", "Free sh", "Held sh", "P&L"]
        : tab === "Orders"
          ? [
              "Time",
              "Event",
              "Order",
              "Account",
              "Action",
              "Limit",
              "Size",
              "Open then",
            ]
          : [
              "Time",
              "Trade",
              "Side",
              "Price",
              "Shares",
              "Maker",
              "Taker",
              "Event",
            ];
  const [page, move] = useState(0);
  useEffect(() => move(0), [session, tab, owner, d.event]);
  const size = 64;
  const count = account
    ? s.ranks.length
    : ledger.length + tape.length + orders.length;
  const offset =
    Math.min(page, Math.max(0, Math.ceil(count / size) - 1)) * size;
  const data =
    tab === "Ledger"
      ? ledger.slice(offset, offset + size).map(({ p, e }) => ({
          e,
          cells: [
            time(e.tick),
            p.owner,
            p.reason,
            signed(p.freeCash, true),
            signed(p.heldCash, true),
            signed(p.freeShares),
            signed(p.heldShares),
          ],
        }))
      : account
        ? s.ranks.map((a) => ({
            e: rows.find((e) => involved(e, a.name)),
            cells: [
              a.name,
              dollars(a.freeCash),
              dollars(a.heldCash),
              a.freeShares,
              a.heldShares,
              signed(a.pnl, true),
            ],
          }))
        : tab === "Orders"
          ? orders.slice(offset, offset + size).map((e) => ({
              e,
              cells: [
                time(e.tick),
                "#" + e.sequence,
                <span key="order" className="idTag">
                  {id(e.order)}
                </span>,
                e.owner,
                e.kind === "limit" ? e.side : e.kind,
                e.limitCents ? dollars(e.limitCents) : "—",
                e.qty ?? e.cancelled,
                e.remaining ?? "—",
              ],
            }))
          : tape.slice(offset, offset + size).map((e) => {
              const f = e.fill!;
              return {
                e,
                cells: [
                  time(e.tick),
                  f.id,
                  <span key="side" className={tone(f.side)}>
                    {f.side === "buy" ? "↗ Buy" : "↘ Sell"}
                  </span>,
                  <span key="price" className={tone(f.side)}>
                    {dollars(f.priceCents)}
                  </span>,
                  f.qty,
                  <span key="maker" className="idTag">
                    {id(f.maker)}
                  </span>,
                  <span key="taker" className="idTag">
                    {id(f.taker)}
                  </span>,
                  "#" + e.sequence,
                ],
              };
            });
  return (
    <section className="auditPane">
      <div className="auditHead">
        <div className="tabList">
          {tabs.map((t) => (
            <button
              key={t}
              aria-pressed={tab === t}
              onClick={() => {
                filter("");
                change(t);
              }}
            >
              {t}
            </button>
          ))}
        </div>
        <div className="spacer" />
        {!account && tab !== "Verification" && (
          <select
            aria-label="Filter account"
            value={owner}
            onChange={(e) => filter(e.target.value)}
          >
            <option value="">All accounts</option>
            {s.ranks.map((a) => (
              <option key={a.name}>{a.name}</option>
            ))}
          </select>
        )}
        <small className="monoMeta">
          {d.event && d.event !== s.sequence
            ? "Selected #" + d.event + " · "
            : ""}
          Book #{s.sequence}
        </small>
      </div>
      <div
        className="scroll"
        key={[session, tab, d.event, owner, offset].join(":")}
      >
        {tab === "Ledger" && holds?.failed && (
          <p role="alert">
            Reservations unavailable. Showing fills and releases only.
          </p>
        )}
        {tab === "Verification" ? (
          <Proof info={d.proof} />
        ) : !data.length ? (
          <p>No matching entries at {time(s.tick)}.</p>
        ) : (
          <>
            <table aria-label={tab}>
              <thead>
                <tr>
                  {headings.map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.map(({ e, cells }, i) => {
                  const active = account
                    ? selected && involved(selected, String(cells[0]))
                    : e &&
                      (e.sequence === selected?.sequence ||
                        (tab === "Orders" &&
                          !!selected?.fill &&
                          (e.order === selected.fill.maker ||
                            e.order === selected.fill.taker)));
                  return (
                    <tr
                      key={i}
                      aria-selected={!!active}
                      onClick={() => {
                        if (e) {
                          filter("");
                          choose(e);
                        }
                      }}
                    >
                      {cells.map((c, j) => (
                        <td key={j} data-label={headings[j]}>
                          {!j && e ? (
                            <button
                              title={describe(e)}
                              aria-label={
                                account
                                  ? "Latest activity for " + c
                                  : "Inspect #" + e.sequence + " " + describe(e)
                              }
                            >
                              {c}
                            </button>
                          ) : (
                            c
                          )}
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {count > size && (
              <nav className="pages" aria-label={tab + " pages"}>
                <button
                  disabled={!offset}
                  onClick={() => move(offset / size - 1)}
                >
                  Newer
                </button>
                <span>
                  {offset + 1}–{offset + data.length} of {count}
                </span>
                <button
                  disabled={offset + size >= count}
                  onClick={() => move(offset / size + 1)}
                >
                  Older
                </button>
              </nav>
            )}
          </>
        )}
      </div>
    </section>
  );
}
