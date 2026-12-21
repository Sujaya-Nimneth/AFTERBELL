export type Owner = "A" | "B" | "S";
export type Side = "buy" | "sell";
type Base = { id: string; order: string; owner: Owner };
export type Limit = Base & {
  kind: "limit";
  side: Side;
  qty: number;
  limitCents: number;
};
export type Command = Limit | (Base & { kind: "cancel" });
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
  symbol: string;
  referenceCents: number;
  example: Command[];
  commands: Command[];
  accounts: Record<Owner, Balance>;
  orders: Record<string, Limit & { remaining: number; cancelled: number }>;
  fills: Fill[];
  ledger: Posting[];
  cash: number;
  shares: number;
};

export const owners: Owner[] = ["S", "A", "B"];
export const names = { S: "Seller", A: "Buyer A", B: "Buyer B" };
export const dollars = (cents: number) =>
  (cents / 100).toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
  });
export const time = (tick: number) =>
  new Date((34200 + tick) * 1000).toISOString().slice(11, 19);
export function parsePrice(text: string) {
  const [whole, fraction = ""] = text.split(".");
  return /^\d+(\.\d{1,2})?$/.test(text)
    ? Number(whole) * 100 + Number(fraction.padEnd(2, "0"))
    : 0;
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
  if (response.status === 409)
    throw new Rejection((await response.json()).detail);
  if (!response.ok) throw Error("Exchange unavailable");
  return response.json();
}
export class Rejection extends Error {}
