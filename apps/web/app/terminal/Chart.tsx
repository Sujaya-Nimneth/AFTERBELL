import { useEffect, useMemo, useRef, useState } from "react";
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
  const w = Math.max(100, width - 74),
    h = Math.max(100, height - 36);
  const prints = useMemo(() => d.visible.filter((e) => e.fill), [d.visible]);
  const bars = useMemo(() => candles(prints, interval), [prints, interval]);
  const { cols, levels, positions, maxDepth } = useMemo(() => {
    const cols = heat ? [...d.columns.filter((c) => c.tick < s.tick), s] : [];
    const prices = new Set<number>();
    let maxDepth = 1;
    if (heat) {
      for (const c of cols) {
        for (const side of [c.bids, c.asks]) {
          for (const [p, q] of side) {
            prices.add(p);
            maxDepth = Math.max(maxDepth, q);
          }
        }
      }
      for (const e of prints) prices.add(e.fill!.priceCents);
    }
    const levels = [...prices].sort((a, b) => b - a);
    return {
      cols,
      levels,
      positions: new Map(levels.map((p, i) => [p, i])),
      maxDepth,
    };
  }, [d.columns, heat, s, prints]);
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
  const stride = h / Math.max(levels.length, 1);
  const row = (p: number) => 10 + stride * (positions.get(p)! + 0.5);
  const level = hover ? levels[Math.floor((hover.y - 10) / stride)] : undefined;
  const bid = col?.bids.find(([p]) => p === level),
    ask = col?.asks.find(([p]) => p === level);
  const cell = bid ?? ask;
  const hi = Math.max(...bars.map((b) => b.high)),
    lo = Math.min(...bars.map((b) => b.low));
  const delta = Math.max(1, Math.ceil((hi - lo) / 6));
  const top = bars.length ? hi + delta : 10004;
  const y = (p: number) => 12 + ((top - p) / (delta * 8)) * h * 0.74;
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
  const labels = Math.max(2, Math.floor(w / 58));
  const spacing = end <= 120 ? 30 : Math.ceil(end / labels / 60) * 60;
  const empty = heat ? !levels.length : !bars.length;

  // Calibrated ruler ticks & forensic callout annotations (memoized with plot)
  const shockEv = d.events.find(
    (e) => e.kind === "news" && e.tick === s.config.shock,
  );
  const haltEv = d.events.find((e) => e.kind === "halt");
  const reopenEv = d.events.find((e) => e.kind === "reopen");
  const forkTick = d.run?.recipe.fork?.tick;

  const plot = useMemo(() => {
    // Build bottom X-axis calibration ruler (major + minor vernier ticks)
    const tickCount = Math.ceil(end / spacing);
    let xMajor = "",
      xMinor = "";
    const axisY = h + 10;
    for (let i = 0; i <= tickCount; i++) {
      const t = i * spacing;
      if (t <= end) {
        const px = x(t);
        xMajor += `M${px.toFixed(1)} ${axisY}v6`;
      }
      if (i < tickCount) {
        for (let m = 1; m < 4; m++) {
          const mt = t + (spacing * m) / 4;
          if (mt < end) {
            const mpx = x(mt);
            xMinor += `M${mpx.toFixed(1)} ${axisY}v3`;
          }
        }
      }
    }

    // Build right Y-axis calibration ruler ticks for candle mode
    let yMajor = "",
      yMinor = "";
    const rightX = 12 + w;
    if (!heat) {
      for (let i = 0; i < 9; i++) {
        const py = y(top - i * delta);
        yMajor += `M${rightX.toFixed(1)} ${py.toFixed(1)}h5`;
        if (i < 8) {
          const midY = y(top - (i + 0.5) * delta);
          yMinor += `M${rightX.toFixed(1)} ${midY.toFixed(1)}h2.5`;
        }
      }
    }

    // Oscilloscope close trace path through visible bars
    const tracePath =
      !heat && bars.length > 1
        ? bars
            .map(
              (b, idx) =>
                (idx ? "L" : "M") +
                (x(b.tick) + span / 2).toFixed(1) +
                " " +
                y(b.close).toFixed(1),
            )
            .join("")
        : "";

    // Event callout markers visible in candle mode (rendered AFTER data bars)
    const annotations: {
      label: string;
      tick: number;
      tone: "paper" | "brick";
    }[] = [];
    if (!heat) {
      if (shockEv && shockEv.tick <= s.tick)
        annotations.push({
          label: "SHOCK",
          tick: shockEv.tick,
          tone: "paper",
        });
      if (haltEv && haltEv.tick <= s.tick && haltEv.tick !== shockEv?.tick)
        annotations.push({
          label: "HALT",
          tick: haltEv.tick,
          tone: "brick",
        });
      else if (haltEv && haltEv.tick <= s.tick && shockEv) {
        annotations[annotations.length - 1] = {
          label: "SHOCK · HALT",
          tick: haltEv.tick,
          tone: "paper",
        };
      }
      if (reopenEv && reopenEv.tick <= s.tick)
        annotations.push({
          label: "REOPEN",
          tick: reopenEv.tick,
          tone: "paper",
        });
      if (forkTick != null && forkTick <= s.tick)
        annotations.push({
          label: "FORK",
          tick: forkTick,
          tone: "paper",
        });
    }

    const refPriceY = !heat ? y(10000) : null;
    const showRefLine =
      refPriceY !== null && refPriceY >= 14 && refPriceY <= h * 0.78;
    const volBase = h * 0.79 + 10;

    return (
      <>
        {Array.from(
          { length: Math.ceil(end / spacing) },
          (_, i) => i * spacing,
        ).map((t) => (
          <g key={t}>
            <path d={"M" + x(t) + " 10V" + axisY} stroke="var(--grid)" />
            <text x={Math.max(12, x(t) - 17)} y={height - 3}>
              {time(t).slice(0, spacing === 30 ? 8 : 5)}
            </text>
          </g>
        ))}
        <path d={`M12 ${axisY}h${w}`} stroke="var(--edge)" strokeWidth="1" />
        {xMinor && (
          <path d={xMinor} stroke="var(--line-strong)" opacity="0.5" />
        )}
        {xMajor && <path d={xMajor} stroke="var(--muted)" opacity="0.65" />}
        {heat ? (
          <>
            {levels.map(
              (p, i) =>
                i % Math.ceil(18 / stride) === 0 && (
                  <text key={p} x={width - 4} textAnchor="end" y={row(p) + 4}>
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
                      opacity={0.14 + 0.76 * Math.sqrt(q / maxDepth)}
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
                r={2.5}
                fill="var(--paper)"
                stroke="#0c1116"
                onClick={(ev) => {
                  ev.stopPropagation();
                  choose(e);
                }}
              />
            ))}
          </>
        ) : (
          <>
            {Array.from({ length: 9 }, (_, i) => top - i * delta).map((p) => (
              <g key={p}>
                <path d={"M12 " + y(p) + "h" + w} stroke="var(--grid)" />
                {Math.abs(y(p) - y(s.last!)) > 17 && (
                  <text textAnchor="end" x={width - 4} y={y(p) + 4}>
                    {price(p)}
                  </text>
                )}
              </g>
            ))}
            <path
              d={`M${rightX} 10V${axisY}`}
              stroke="var(--edge)"
              strokeWidth="1"
            />
            {yMinor && (
              <path d={yMinor} stroke="var(--line-strong)" opacity="0.5" />
            )}
            {yMajor && <path d={yMajor} stroke="var(--muted)" opacity="0.65" />}
            {showRefLine && (
              <path
                d={`M12 ${refPriceY.toFixed(1)}h${w}`}
                stroke="var(--line-strong)"
                strokeDasharray="3 4"
                opacity="0.8"
              />
            )}
            <path
              d={`M12 ${volBase.toFixed(1)}h${w}`}
              stroke="var(--grid)"
              strokeDasharray="2 3"
            />
            {tracePath && (
              <path
                d={tracePath}
                fill="none"
                stroke={up}
                strokeWidth={1.05}
                opacity={0.34}
              />
            )}
            {bars.map((b) => {
              const bull = b.close >= b.open;
              const color = bull ? up : down;
              const cx = x(b.tick) + span / 2;
              const bw = Math.min(18, Math.max(2, span * 0.62));
              const vol = (h * 0.15 * b.qty) / max;
              const bodyTop = Math.min(y(b.open), y(b.close));
              const bodyBot = Math.max(y(b.open), y(b.close));
              const bodyH = Math.max(2, bodyBot - bodyTop);
              return (
                <g key={b.tick}>
                  <path
                    d={
                      `M${cx.toFixed(1)} ${y(b.high).toFixed(1)}V${bodyTop.toFixed(1)}` +
                      `M${cx.toFixed(1)} ${(bodyTop + bodyH).toFixed(1)}V${y(b.low).toFixed(1)}`
                    }
                    stroke={color}
                    strokeWidth={1.15}
                  />
                  <rect
                    x={cx - bw / 2}
                    y={bodyTop}
                    width={bw}
                    height={bodyH}
                    rx={0.5}
                    fill={bull ? "var(--surface)" : "rgba(207, 108, 112, 0.25)"}
                    stroke={color}
                    strokeWidth={1.25}
                  />
                  <rect
                    x={cx - bw / 2}
                    width={bw}
                    y={axisY - vol}
                    height={vol}
                    fill={color}
                    opacity={0.34}
                  />
                </g>
              );
            })}
            <text className="chartMicro" x="16" y={volBase + 13}>
              Volume
            </text>
            {w > 340 && (
              <g className="calStamp" opacity="0.72">
                <path
                  d={`M16 ${(volBase - 18).toFixed(1)}v12h96`}
                  fill="none"
                  stroke="var(--line-strong)"
                  strokeWidth="1"
                  strokeDasharray="2 2"
                />
                <text x="22" y={volBase - 9}>
                  CALIBRATION REF. {s.config.seed}
                </text>
              </g>
            )}
            {annotations.map((ann, idx) => {
              const ax = x(ann.tick);
              const tagW = ann.label.length * 6.8 + 14;
              const tagX = Math.min(
                rightX - tagW - 4,
                Math.max(16, ax - tagW / 2),
              );
              const tagY = 14 + (idx % 2) * 20;
              return (
                <g key={ann.label + ann.tick}>
                  <path
                    d={`M${ax.toFixed(1)} ${tagY + 16}V${axisY}`}
                    stroke={
                      ann.tone === "brick" ? "var(--ask)" : "var(--paper-edge)"
                    }
                    strokeDasharray="2 3"
                    opacity="0.55"
                  />
                  <rect
                    x={tagX}
                    y={tagY}
                    width={tagW}
                    height={16}
                    rx={2}
                    fill={
                      ann.tone === "brick" ? "var(--brick-bg)" : "var(--paper)"
                    }
                    stroke={
                      ann.tone === "brick"
                        ? "var(--brick-rule)"
                        : "var(--paper-edge)"
                    }
                  />
                  <text
                    className={
                      ann.tone === "brick" ? "annTagBrick" : "annTagPaper"
                    }
                    x={tagX + tagW / 2}
                    y={tagY + 11.5}
                    textAnchor="middle"
                  >
                    {ann.label}
                  </text>
                </g>
              );
            })}
            <g
              transform={"translate(0 " + y(s.last!) + ")"}
              fill={s.last! >= 10000 ? up : down}
            >
              <path
                d={"M12 0h" + w}
                stroke={s.last! >= 10000 ? up : down}
                opacity="0.55"
                strokeDasharray="3 4"
              />
              <rect x={w + 13} y="-9.5" width="60" height="19" rx="2" />
              <text className="priceTag" x={w + 43} textAnchor="middle" y="4">
                {price(s.last!)}
              </text>
            </g>
          </>
        )}
      </>
    );
  }, [
    bars,
    cols,
    prints,
    s,
    heat,
    interval,
    width,
    height,
    choose,
    shockEv,
    haltEv,
    reopenEv,
    forkTick,
  ]);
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
            {plot}
            {cursorX !== undefined && (
              <path
                stroke="var(--gold)"
                strokeDasharray="3 3"
                opacity="0.85"
                d={"M" + cursorX + " 10V" + (h + 10)}
              />
            )}
            {hover && (
              <path
                d={"M12 " + hover.y + "h" + w}
                stroke="var(--muted)"
                opacity="0.55"
                strokeDasharray="3 3"
              />
            )}
            {active?.fill && (
              <circle
                cx={x(active.tick)}
                cy={
                  heat ? row(active.fill.priceCents) : y(active.fill.priceCents)
                }
                r="4.5"
                fill="var(--surface)"
                stroke="var(--gold)"
                strokeWidth="2"
              />
            )}
          </svg>
        )}
      </div>
      <div className="chartFoot">
        <span className="chartSource">
          {heat ? "Resting shares" : "Harbour Works"}
        </span>
        <span className="chartMeta">
          {heat ? "Bid / Ask" : "Vol " + s.volume}
        </span>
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
