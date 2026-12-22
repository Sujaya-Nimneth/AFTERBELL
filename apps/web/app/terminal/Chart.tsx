import { useEffect, useRef, useState } from "react";
import { ChartCandlestick, Grid2x2 } from "lucide-react";
import { time, dollars } from "../market";
import { Entry } from "../replay/recording";
import { Desk, Screen } from "./session";

function candles(events: Entry[], interval: number) {
  const bars = new Map<
    number,
    {
      tick: number;
      open: number;
      high: number;
      low: number;
      close: number;
      qty: number;
      last: Entry;
    }
  >();
  for (const e of events) {
    if (!e.fill) continue;
    const tick = Math.floor(e.tick / interval) * interval,
      p = e.fill.priceCents;
    const b = bars.get(tick) ?? {
      tick,
      open: p,
      high: p,
      low: p,
      close: p,
      qty: 0,
      last: e,
    };
    b.high = Math.max(b.high, p);
    b.low = Math.min(b.low, p);
    b.close = p;
    b.qty += e.fill.qty;
    b.last = e;
    bars.set(tick, b);
  }
  return [...bars.values()];
}
const price = (p: number) => (p / 100).toFixed(2);
const up = "var(--bid)",
  down = "var(--ask)";
export function Chart({
  desk: d,
  s,
  choose,
}: {
  desk: Desk;
  s: Screen;
  choose: (e: Entry) => void;
}) {
  const [heat, mode] = useState(false),
    [interval, period] = useState(10);
  const [hover, point] = useState<{ x: number; y: number }>();
  const ref = useRef<HTMLDivElement>(null);
  const [{ width, height }, size] = useState({ width: 700, height: 340 });
  useEffect(() => {
    const observer = new ResizeObserver(([r]) =>
      size({ width: r.contentRect.width, height: r.contentRect.height }),
    );
    observer.observe(ref.current!);
    return () => observer.disconnect();
  }, []);
  const w = Math.max(100, width - 72),
    h = Math.max(100, height - 34);
  const prints = d.visible.filter((e) => e.fill);
  const bars = candles(prints, interval);
  const cols = [...d.columns.filter((c) => c.tick < s.tick), s];
  const end = Math.max(60, Math.ceil((s.tick + 1) / interval) * interval);
  const x = (tick: number) => 12 + (tick / end) * w;
  const span = (interval / end) * w;
  const pointer = hover
    ? Math.max(0, Math.min(s.tick, Math.floor(((hover.x - 12) / w) * end)))
    : s.tick;
  const bar = hover
    ? bars.find((b) => b.tick === Math.floor(pointer / interval) * interval)
    : bars.at(-1);
  const col = cols.findLast((c) => c.tick <= pointer && pointer - c.tick < 5);
  const levels = [
    ...new Set([
      ...cols.flatMap((c) => [...c.bids, ...c.asks].map(([p]) => p)),
      ...prints.map((e) => e.fill!.priceCents),
    ]),
  ].sort((a, b) => b - a);
  const stride = h / Math.max(levels.length, 1);
  const row = (p: number) => 10 + stride * (levels.indexOf(p) + 0.5);
  const level = hover ? levels[Math.floor((hover.y - 10) / stride)] : undefined;
  const bid = col?.bids.find(([p]) => p === level),
    ask = col?.asks.find(([p]) => p === level);
  const cell = bid ?? ask;
  const maxDepth = Math.max(
    1,
    ...cols.flatMap((c) => [...c.bids, ...c.asks].map(([, q]) => q)),
  );
  const hi = Math.max(...bars.map((b) => b.high)),
    lo = Math.min(...bars.map((b) => b.low));
  const delta = Math.max(1, Math.ceil((hi - lo) / 6));
  const top = bars.length ? hi + delta : 10004;
  const y = (p: number) => 10 + ((top - p) / (delta * 8)) * h * 0.75;
  const max = Math.max(1, ...bars.map((b) => b.qty));
  const active = d.event ? d.events[d.event - 1] : undefined;
  const cursorX = hover ? x(pointer) : active ? x(active.tick) : undefined;
  const text = heat
    ? col
      ? time(col.tick) +
        (level != null
          ? " · " +
            dollars(level) +
            " · " +
            (cell ? (bid ? "Bid " : "Ask ") + cell[1] + " shares" : "0 resting")
          : " · " + (col.asks.length + col.bids.length) + " resting levels")
      : "No book sample"
    : bar
      ? time(bar.tick) +
        " · Open " +
        price(bar.open) +
        " High " +
        price(bar.high) +
        " Low " +
        price(bar.low) +
        " Close " +
        price(bar.close) +
        " · Volume " +
        bar.qty
      : "No executions in this interval";
  const labels = Math.max(2, Math.floor(w / 54));
  const spacing = end <= 120 ? 30 : Math.ceil(end / labels / 60) * 60;
  const empty = heat ? !levels.length : !bars.length;
  return (
    <section className="chartPane">
      <div className="paneHead">
        <div className="toggle">
          {[false, true].map((flag) => (
            <button
              key={String(flag)}
              aria-pressed={heat === flag}
              onClick={() => {
                mode(flag);
                point(undefined);
              }}
            >
              {flag ? <Grid2x2 /> : <ChartCandlestick />}
              {flag ? "Heatmap" : "Candles"}
            </button>
          ))}
        </div>
        <div className="spacer" />
        {heat ? (
          <small>Depth by price · ● Trades</small>
        ) : (
          <div className="intervals">
            {[5, 10, 30, 60].map((n) => (
              <button
                aria-pressed={interval === n}
                key={n}
                onClick={() => period(n)}
              >
                {n === 60 ? "1m" : n + "s"}
              </button>
            ))}
          </div>
        )}
      </div>
      <div className="ohlc" role="status" aria-label={text}>
        {!heat && bar ? (
          <>
            <span>{time(bar.tick)}</span>
            {(["open", "high", "low", "close"] as const).map((key) => (
              <span key={key}>
                {key[0].toUpperCase()}{" "}
                <b style={{ color: bar.close >= bar.open ? up : down }}>
                  {price(bar[key])}
                </b>
              </span>
            ))}
            <span>
              Vol <b>{bar.qty}</b>
            </span>
          </>
        ) : (
          text
        )}
      </div>
      <div className="graph" ref={ref}>
        {empty ? (
          <div className="noData">
            {heat
              ? "Empty book · No resting liquidity"
              : "No trades yet · Play or place an order"}
          </div>
        ) : (
          <svg
            width={width}
            height={height}
            role="img"
            aria-label={
              text +
              ". Select a time below or inspect individual trades in Trade tape."
            }
            onPointerMove={(e) => {
              const rect = e.currentTarget.getBoundingClientRect();
              point({ x: e.clientX - rect.left, y: e.clientY - rect.top });
            }}
            onPointerLeave={() => point(undefined)}
            onClick={(e) => {
              const tick = Math.max(
                0,
                Math.min(
                  s.tick,
                  ((e.clientX -
                    e.currentTarget.getBoundingClientRect().left -
                    12) /
                    w) *
                    end,
                ),
              );
              if (heat) {
                const c = cols.findLast((c) => c.tick <= tick);
                if (c && tick - c.tick < 5) d.go(c.tick);
              } else {
                const b = bars.find(
                  (b) => b.tick === Math.floor(tick / interval) * interval,
                );
                if (b) choose(b.last);
                else d.go(Math.floor(tick));
              }
            }}
          >
            {Array.from(
              { length: Math.ceil(end / spacing) },
              (_, i) => i * spacing,
            ).map((t) => (
              <g key={t}>
                <path d={"M" + x(t) + " 8V" + (h + 10)} stroke="var(--grid)" />
                <text x={Math.max(6, x(t) - 17)} y={height - 5}>
                  {time(t).slice(0, spacing === 30 ? 8 : 5)}
                </text>
              </g>
            ))}
            {heat ? (
              <>
                {levels.map(
                  (p, i) =>
                    i % Math.ceil(18 / stride) === 0 && (
                      <text
                        key={p}
                        x={width - 6}
                        textAnchor="end"
                        y={row(p) + 3}
                      >
                        {price(p)}
                      </text>
                    ),
                )}
                {cols.map((c, i) => (
                  <g key={c.tick}>
                    {[c.bids, c.asks].map((side, k) =>
                      side.map(([p, q]) => (
                        <rect
                          key={p}
                          x={x(c.tick)}
                          y={row(p) - stride / 2}
                          width={Math.max(
                            1,
                            x(Math.min(cols[i + 1]?.tick ?? end, c.tick + 5)) -
                              x(c.tick),
                          )}
                          height={Math.max(0.7, stride - 0.4)}
                          fill={k ? down : up}
                          opacity={0.12 + 0.82 * Math.sqrt(q / maxDepth)}
                        />
                      )),
                    )}
                  </g>
                ))}
                {prints.map((e) => (
                  <circle
                    key={e.sequence}
                    cx={x(e.tick)}
                    cy={row(e.fill!.priceCents)}
                    r={2.7}
                    fill="white"
                    stroke="#12171a"
                    onClick={(ev) => {
                      ev.stopPropagation();
                      choose(e);
                    }}
                  />
                ))}
              </>
            ) : (
              <>
                {Array.from({ length: 9 }, (_, i) => top - i * delta).map(
                  (p) => (
                    <g key={p}>
                      <path d={"M12 " + y(p) + "h" + w} stroke="var(--grid)" />
                      {Math.abs(y(p) - y(s.last!)) > 16 && (
                        <text textAnchor="end" x={width - 7} y={y(p) + 4}>
                          {price(p)}
                        </text>
                      )}
                    </g>
                  ),
                )}
                {bars.map((b) => {
                  const color = b.close >= b.open ? up : down,
                    cx = x(b.tick) + span / 2,
                    bw = Math.min(22, Math.max(1.6, span * 0.67)),
                    vol = (h * 0.16 * b.qty) / max;
                  return (
                    <g key={b.tick} fill={color}>
                      <path
                        d={"M" + cx + " " + y(b.high) + "V" + y(b.low)}
                        stroke={color}
                        strokeWidth={1.25}
                      />
                      <rect
                        x={cx - bw / 2}
                        y={Math.min(y(b.open), y(b.close)) - 1}
                        width={bw}
                        height={Math.max(
                          2,
                          Math.abs(y(b.close) - y(b.open)) + 1,
                        )}
                        rx={0.65}
                      />
                      <rect
                        x={cx - bw / 2}
                        width={bw}
                        y={h + 10 - vol}
                        height={vol}
                        opacity={0.46}
                      />
                    </g>
                  );
                })}
                <text x="15" y={h * 0.82 + 10}>
                  Volume
                </text>
                <g
                  transform={"translate(0 " + y(s.last!) + ")"}
                  fill={s.last! >= 10000 ? up : down}
                >
                  <path
                    d={"M12 0h" + w}
                    stroke={s.last! >= 10000 ? up : down}
                    opacity=".6"
                    strokeDasharray="4 4"
                  />
                  <rect x={w + 12} y="-10" width="59" height="20" rx="3" />
                  <text
                    className="priceTag"
                    x={w + 41}
                    textAnchor="middle"
                    y="4"
                  >
                    {price(s.last!)}
                  </text>
                </g>
              </>
            )}
            {cursorX !== undefined && (
              <path
                stroke="var(--gold)"
                strokeDasharray="3 3"
                d={"M" + cursorX + " 5V" + (h + 10)}
              />
            )}
            {hover && (
              <path
                d={"M12 " + hover.y + "h" + w}
                stroke="#c4d1d8"
                opacity=".6"
                strokeDasharray="3 3"
              />
            )}
            {active?.fill && (
              <circle
                cx={x(active.tick)}
                cy={
                  heat ? row(active.fill.priceCents) : y(active.fill.priceCents)
                }
                r="5"
                fill="#10151b"
                stroke="var(--gold)"
                strokeWidth="2"
              />
            )}
          </svg>
        )}
      </div>
      <div className="chartFoot">
        <span>{heat ? "Resting shares" : "Harbour Works"}</span>
        <span>{heat ? "Bid / Ask" : "Vol " + s.volume}</span>
        <div className="spacer" />
        <select
          aria-label={heat ? "Inspect depth sample" : "Inspect candle"}
          value=""
          onChange={(e) => {
            const i = Number(e.target.value);
            if (heat) d.go(cols[i].tick);
            else choose(bars[i].last);
          }}
        >
          <option disabled value="">
            Inspect {heat ? "depth" : "candle"}
          </option>
          {heat
            ? cols.map((c, i) => (
                <option key={c.tick} value={i}>
                  {time(c.tick)} · {c.bids.length} bids / {c.asks.length} asks
                </option>
              ))
            : bars.map((b, i) => (
                <option key={b.tick} value={i}>
                  {time(b.tick)} · O {price(b.open)} H {price(b.high)} L{" "}
                  {price(b.low)} C {price(b.close)} Vol {b.qty}
                </option>
              ))}
        </select>
      </div>
    </section>
  );
}
