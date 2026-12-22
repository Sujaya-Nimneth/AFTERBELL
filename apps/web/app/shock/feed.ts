import { useEffect, useState } from "react";
import type { Balance, Fill, Mode } from "../market";

export type Config = {
  preset: string;
  seed: number;
  mix: Record<string, number>;
  shock: number;
  quantity: number;
  threshold: number;
  events: unknown[];
  parameters: Record<string, unknown>;
};
type Envelope = {
  schemaVersion: number;
  sessionId: string;
  branchId: string;
  sequence: number;
  tick: number;
};
export type Row = Envelope & {
  kind: string;
  code?: string;
  commandId: string | null;
  order?: string;
  owner?: string;
  side?: string;
  qty?: number;
  limitCents?: number;
  cancelled?: number;
  reason?: string;
  news?: string;
  trade?: string;
  sideOfOrder?: string;
  fill?: Fill;
  postings?: (Balance & { owner: string; reason: string; order: string })[];
};
type Bar = {
  tick: number;
  open: number;
  close: number;
  low: number;
  high: number;
  volume: number;
};
type Rank = Balance & {
  name: string;
  realized: number;
  unrealized: number;
  value: number;
  drawdown: number;
  pnl: number;
};
export type Frame = Envelope & {
  mode: Mode;
  config: Config;
  running: boolean;
  speed: number;
  halted: boolean;
  haltUntil: number;
  complete: boolean;
  frozen: null | { field: string };
  events: Row[];
  last: number | null;
  volume: number;
  spread: number | null;
  bids: number[][];
  asks: number[][];
  bars: Bar[];
  volatility: number;
  drawdown: number;
  liquidity: number;
  activity: Record<string, number>;
  ranks: Rank[];
  visitorOrders: {
    id: string;
    remaining: number;
    side: string;
    price: number;
  }[];
};

export async function request(path = "", body?: unknown) {
  const res = await fetch("/api/market" + path, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  });
  const data = await res.json();
  if (!res.ok)
    throw new Error(
      [data.detail, data.trace?.field, data.trace?.reason]
        .filter(Boolean)
        .join(" · "),
    );
  return data;
}

export function useFeed() {
  const [state, setState] = useState<Frame>();
  const [online, setOnline] = useState(false);
  const [version, reset] = useState(0);
  useEffect(() => {
    let active = true,
      ws: WebSocket | undefined,
      timer: number;
    function retry() {
      if (!active) return;
      setOnline(false);
      timer = window.setTimeout(connect, 750);
    }
    async function connect() {
      try {
        let s: Frame = await request();
        if (!active) return;
        setState(s);
        const socket = new WebSocket(
          `ws://${location.host}/api/market/${s.sessionId}/stream?after=${s.sequence}`,
        );
        ws = socket;
        socket.onclose = retry;
        socket.onmessage = ({ data }) => {
          if (!active) return;
          let f: Frame;
          try {
            f = JSON.parse(data);
          } catch {
            socket.close();
            return;
          }
          const same = (r: Envelope) =>
            !!r &&
            r.sessionId === s.sessionId &&
            r.schemaVersion === 1 &&
            r.branchId === s.branchId;
          if (
            !same(f) ||
            !Array.isArray(f.events) ||
            !Number.isSafeInteger(f.tick) ||
            f.tick < s.tick ||
            !Array.isArray(f.ranks) ||
            !Array.isArray(f.bars) ||
            !Array.isArray(f.bids) ||
            !Array.isArray(f.asks) ||
            !Array.isArray(f.visitorOrders) ||
            f.sequence !== s.sequence + f.events.length ||
            f.events.some(
              (r, i) => !same(r) || r.sequence !== s.sequence + i + 1,
            )
          ) {
            socket.close();
            return;
          }
          s = {
            ...f,
            events: f.events.length ? s.events.concat(f.events) : s.events,
          };
          setOnline(true);
          setState(s);
        };
      } catch {
        retry();
      }
    }
    connect();
    return () => {
      active = false;
      window.clearTimeout(timer);
      ws?.close();
    };
  }, [version]);
  return {
    state,
    online,
    reload: () => {
      setOnline(false);
      reset((x) => x + 1);
    },
  };
}
