export type Owner = "A" | "B" | "S";
export type Side = "buy" | "sell";
type Base = { id: string; order: string; owner: Owner };
type Placement = Base & {
  side: Side;
  qty: number;
  limitCents: number;
} & ({ kind: "limit"; tif?: "GTC" | "IOC" } | { kind: "market"; tif?: "IOC" });
export type Command = Placement | (Base & { kind: "cancel" });
export type Balance = {
  freeCash: number;
  heldCash: number;
  freeShares: number;
  heldShares: number;
};
export type Fill = {
  id: string;
  tick: number;
  maker: string;
  taker: string;
  side: Side;
  qty: number;
  priceCents: number;
};
export type Posting = Balance & {
  command: string;
  order: string;
  trade: string | null;
  reason: string;
  owner: Owner;
};
export type Snapshot = {
  manual: boolean;
  sequence: number;
  volume: number;
  symbol: string;
  referenceCents: number;
  example: Command[];
  commands: Command[];
  accounts: Record<Owner, Balance>;
  orders: Record<
    string,
    Placement & {
      arrival: number;
      remaining: number;
      filled: number;
      cancelled: number;
      closeReason: "CANCEL" | "IOC" | "SELF_MATCH" | null;
    }
  >;
  fills: Fill[];
  ledger: Posting[];
  cash: number;
  shares: number;
};

export const owners: Owner[] = ["S", "A", "B"];
export const names = { S: "Seller", A: "Buyer A", B: "Buyer B" };
const usd = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});
export const dollars = (cents: number) => usd.format(cents / 100);
export const time = (tick: number) =>
  new Date((34200 + tick) * 1000).toISOString().slice(11, 19);
export function parsePrice(text: string) {
  if (!/^\d+(\.\d{1,2})?$/.test(text)) return 0;
  const [whole, fraction = ""] = text.split(".");
  const cents = Number(whole + fraction.padEnd(2, "0"));
  return cents <= 100_000_000 ? cents : 0;
}

export function parseQuantity(text: string) {
  const qty = /^\d+$/.test(text) ? Number(text) : 0;
  return qty <= 1_000_000 ? qty : 0;
}

export async function request(
  path: string,
  action?: Command,
): Promise<Snapshot> {
  const response = await fetch("/api/" + path, {
    method: path === "snapshot" ? "GET" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(action),
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  });
  if (!response.ok) {
    const { code, detail, trace } = await response.json();
    if (!code) throw Error("Exchange unavailable");
    throw new Rejection(
      [detail, code, trace?.field].filter(Boolean).join(" · "),
    );
  }
  // A retry can return an older receipt. Keep the display on the live book.
  if (action && response.headers.get("X-Command-Retry"))
    return request("snapshot");
  return response.json();
}
export class Rejection extends Error {}

export const modes = {
  reference: "Python reference",
  compare: "Compare",
  rattle: "Rattle kernel",
};
export type Mode = keyof typeof modes;
type Outcome = "Passed" | "Failed" | "Unchecked" | "Stale";
type Evidence = {
  origin: "Local" | "Archived" | "No run";
  platform?: string;
  revision: string;
  at?: string;
  sourceDigest?: string;
  targets: Record<string, Outcome>;
};
export type KernelInfo = {
  mode: Mode;
  locked: boolean;
  unavailable: string | null;
  frozen: {
    field: string;
    expected?: unknown;
    actual?: unknown;
    reason?: string;
  } | null;
  rattle: Evidence;
  model: Evidence;
};

export async function kernelInfo(mode?: Mode): Promise<KernelInfo> {
  const response = await fetch("/api/kernel", {
    method: mode ? "POST" : "GET",
    headers: { "Content-Type": "application/json" },
    body: mode ? JSON.stringify({ mode }) : undefined,
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  });
  const data = await response.json();
  if (!response.ok) throw new Rejection(data.detail);
  return data;
}
