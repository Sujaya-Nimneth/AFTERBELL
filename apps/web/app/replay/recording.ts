import type { Config, Frame, Row } from "../shock/feed";
import type { Posting } from "../market";

export type Intervention = {
  tick: number;
  after: number;
  change: string;
  amount: number;
};
export type Input = { tick: number; command: Record<string, unknown> };
export type Entry = Omit<Row, "sessionId" | "branchId" | "schemaVersion"> & {
  seller?: string;
  buyer?: string;
  code?: string;
  detail?: string;
  remaining?: number;
  until?: number;
  valuation?: number;
  magnitude?: number;
  posting?: Posting;
};
export type Run = {
  id: string;
  label: string;
  parent?: string;
  events: Entry[];
  end: number;
  checkpoints: Record<string, string>;
  recipe: {
    config: Config;
    fork: Intervention | null;
    orders: Input[];
    inputs: Input[];
    interval: number;
  };
};
export type View = Omit<
  Frame,
  "mode" | "sessionId" | "branchId" | "schemaVersion" | "events"
> & {
  sha: string;
  halts: number;
  haltSeconds: number;
  rejected: number;
  trades: number;
  armed: boolean;
  ohlc: { low: number } | null;
  totals: number[];
  resting: {
    arrival: number;
    order: string;
    owner: string;
    remaining: number;
    side: string;
    limitCents: number;
  }[];
  postings: Posting[];
};
export const api = "/api/replay";
export async function load<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(api + path, { signal, cache: "no-store" });
  const data = await response.json();
  if (!response.ok) throw Error(data.detail);
  return data;
}
export async function record(
  body: object | Blob,
  signal: AbortSignal,
  update: (n: number) => void,
) {
  const file = body instanceof Blob;
  if (file && body.size > 6 * 1024 * 1024)
    throw Error("Recording exceeds 6 MiB");
  const res = await fetch(api + (file ? "/import" : ""), {
    method: "POST",
    body: file ? body : JSON.stringify(body),
    headers: { "Content-Type": "application/json" },
    signal,
  });
  if (!res.ok) throw Error((await res.json()).detail);
  const reader = res.body!.pipeThrough(new TextDecoderStream()).getReader();
  let pending = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) throw Error("Incomplete recording");
    const lines = (pending + value).split("\n");
    pending = lines.pop()!;
    for (const line of lines) {
      const packet = JSON.parse(line);
      if (packet.error) throw Error(packet.error);
      if (packet.id) return packet as { id: string; parent?: string };
      update(Math.round((packet.tick / packet.end) * 100));
    }
  }
}

export function difference(base: Run, alt: Run) {
  // Key order can differ after a cold load of a canonical JSON archive.
  function equal(a: unknown, b: unknown): boolean {
    if (a === b) return true;
    if (!a || !b || typeof a !== "object" || typeof b !== "object")
      return false;
    return (
      Object.keys(a).length === Object.keys(b).length &&
      Object.entries(a).every(([k, v]) =>
        equal(v, (b as Record<string, unknown>)[k]),
      )
    );
  }
  for (let i = 0; i < Math.max(base.events.length, alt.events.length); i++)
    if (!equal(base.events[i], alt.events[i])) return i + 1;
  return 0;
}
