"use client";
import { useState, useEffect } from "react";
import { StepForward, StepBack, GitFork, RotateCcw } from "lucide-react";
import Experiment from "../Experiment";
import {
  dollars,
  owners,
  names,
  Snapshot,
  KernelInfo,
  Owner,
  time,
} from "../market";

const faults = {
  shares: "Four phantom shares",
  cash: "Seller paid at bid",
  priority: "Jump the queue",
  partial: "Overcount a fill",
  release: "Stranded reservation",
  negative: "Negative inventory",
};
type LabState = Pick<
  Snapshot,
  | "commands"
  | "accounts"
  | "orders"
  | "ledger"
  | "cash"
  | "shares"
  | "fills"
  | "sequence"
>;
type Data = {
  frames: { left: LabState; right: LabState }[];
  first: number;
  errors: {
    field: string;
    expected: number | number[];
    actual: number | number[];
  }[];
  rule: string;
  target: string;
  function: string;
  equation: string;
  proof: KernelInfo["rattle"] & {
    assumptions: Record<string, string>;
    model: KernelInfo["model"];
    details: Record<
      string,
      { result: string; diagnostic: string; obligation?: string }
    >;
  };
};
const signed = (n: number) => (n > 0 ? "+" + n : String(n));
function Ledger({
  s,
  peer,
  opening,
  faulty,
  rejected,
}: {
  s: LabState;
  peer: LabState;
  opening: LabState;
  faulty?: boolean;
  rejected: boolean;
}) {
  const delta = s.shares - opening.shares;
  const fill = s.fills.at(-1);
  const credit = s.ledger.find(
    (p) => p.reason === "Buy" && p.trade === fill?.id,
  );
  const rows = s.ledger.filter((p) => p.command === s.commands.at(-1)?.id);
  const changed = (owner: Owner, k: keyof Snapshot["accounts"]["B"]) =>
    faulty && peer.accounts[owner][k] !== s.accounts[owner][k]
      ? "bad-cell"
      : "";
  return (
    <section className={faulty && rejected ? "broken" : ""}>
      <h2>
        {faulty
          ? rejected
            ? "Rejected candidate"
            : "Experimental branch"
          : "Correct branch"}
        <span className="spacer" />
        <small>
          {s.commands.at(-1)?.id ?? "Opening"} ·{" "}
          {faulty && rejected ? "Frozen" : "Reconciled"}
        </small>
      </h2>
      <div className="reading">
        <div>
          <small>Total shares</small>
          <strong>
            {s.shares}{" "}
            <em className={delta ? "danger" : ""}>{signed(delta)} excess</em>
          </strong>
        </div>
        <div>
          <small>Total cash</small>
          <strong>{dollars(s.cash)}</strong>
        </div>
        <div>
          <small>Last fill / credit</small>
          <strong>{fill ? fill.qty + " / " + credit?.freeShares : "—"}</strong>
        </div>
      </div>
      <div className="overflow">
        <table
          aria-label={faulty ? "Experimental balances" : "Correct balances"}
        >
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
            {owners.map((owner) => {
              const a = s.accounts[owner];
              return (
                <tr key={owner}>
                  <td>{names[owner]}</td>
                  <td className={changed(owner, "freeCash")}>
                    {dollars(a.freeCash)}
                  </td>
                  <td className={changed(owner, "heldCash")}>
                    {dollars(a.heldCash)}
                  </td>
                  <td className={changed(owner, "freeShares")}>
                    {a.freeShares}{" "}
                    {owner === "B" && faulty && delta > 0 && (
                      <span
                        className="phantoms"
                        aria-label={delta + " phantom shares"}
                      >
                        {Array.from({ length: delta }, (_, i) => (
                          <i
                            key={i}
                            style={{ animationDelay: i * 110 + "ms" }}
                          />
                        ))}
                      </span>
                    )}
                  </td>
                  <td className={changed(owner, "heldShares")}>
                    {a.heldShares}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <h3>Orders & executions</h3>
      <div className="orders-list">
        {Object.values(s.orders).map((o) => (
          <div key={o.id}>
            <b>{o.order}</b> {o.side} {o.qty} @ {dollars(o.limitCents)}{" "}
            <span>
              {o.filled} filled · {o.remaining} open
              {o.cancelled ? " · " + o.cancelled + " cancelled" : ""}
            </span>
          </div>
        ))}
        {!s.sequence && <small>Book empty</small>}
        {s.fills.map((f) => (
          <div className="trade-print" key={f.id}>
            {f.id} · {f.maker} → {f.taker}
            <span>
              {f.qty} @ {dollars(f.priceCents)}
            </span>
          </div>
        ))}
      </div>
      <h3>Postings · {s.commands.at(-1)?.id ?? "No trades"}</h3>
      <div className="overflow">
        <table>
          <thead>
            <tr>
              <th>Entry</th>
              <th>Free $</th>
              <th>Held $</th>
              <th>Free qty</th>
              <th>Held qty</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((p, i) => (
              <tr key={i}>
                <td>
                  {p.trade} {p.owner} · {p.reason}
                </td>
                {(
                  ["freeCash", "heldCash", "freeShares", "heldShares"] as const
                ).map((k) => (
                  <td
                    key={k}
                    className={
                      faulty &&
                      p[k] !==
                        peer.ledger.find(
                          (row) =>
                            row.command === p.command &&
                            row.reason === p.reason,
                        )?.[k]
                        ? "bad-cell"
                        : ""
                    }
                  >
                    {k.endsWith("Cash") ? dollars(p[k]) : signed(p[k])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
function Why({ data, fault }: { data: Data; fault: string }) {
  const { first, frames, rule, target, proof: p } = data;
  const { left, right } = frames[first];
  const cmd = left.commands.at(-1)!;
  const before = frames[first - 1].left;
  const [owner, field] = data.errors[0].field.split(".");
  const account = before.accounts[owner as Owner];
  const k = field as keyof typeof account;
  const mutation = p.details.mutation;
  return (
    <details className="why">
      <summary>Why did this fail?</summary>
      <div className="pair">
        <div>
          <h2>
            {cmd.id} · {cmd.order} · {rule}
          </h2>
          <p>
            {data.equation}.{" "}
            {account && (
              <>
                {owner}.{field} began at {account[k]}. The correct balance is{" "}
                {left.accounts[owner as Owner][k]}, the candidate has{" "}
                {right.accounts[owner as Owner][k]}.
              </>
            )}
            {fault === "shares" && cmd.kind !== "cancel" && (
              <>
                {" "}
                The candidate posted the request ({cmd.qty}) instead of the fill
                ({left.fills.at(-1)?.qty}). The seller delivered only{" "}
                {Math.abs(right.ledger.at(-1)!.heldShares)}. Cash moved for the
                actual fill.
              </>
            )}
            {fault === "priority" && (
              <>
                {" "}
                Both asks have the same price. The candidate skipped{" "}
                {left.fills.at(-1)?.maker} for {right.fills.at(-1)?.maker}.
                Conservation alone cannot detect a queue jump.
              </>
            )}
            {fault === "partial" && (
              <>
                {" "}
                The buyer still has a resting bid. Its open shares were counted
                again as filled.
              </>
            )}
            {fault === "release" && (
              <> The order closed but the funds stayed reserved.</>
            )}
            {fault === "cash" && (
              <>
                {" "}
                The seller was credited at the incoming limit instead of the
                maker price.
              </>
            )}
            {fault === "negative" && (
              <>
                {" "}
                The seller was debited for the full request after a partial
                fill.
              </>
            )}
          </p>
          <h3>Runtime checks · candidate rejected</h3>
          {data.errors.map((e, i) => (
            <p key={i}>
              <b>{e.field}</b> · expected {String(e.expected)} · observed{" "}
              {String(e.actual)}
              {e.field === "conservation" ? " (cents, shares)" : ""}
            </p>
          ))}
          <p>
            Supply {before.shares} → {right.shares} shares · cash difference{" "}
            {dollars(right.cash - left.cash)}. The live account never receives
            these postings.
          </p>
        </div>
        <div>
          <h2>
            {target} · {data.function}
          </h2>
          <p>
            Rattle contract · {p.targets.program} ({p.origin})<br />
            AnTT mathematics · {p.model.targets.laws} ({p.model.origin})
          </p>
          <p>
            {p.assumptions[target]} Formal coverage ends at the bounded kernel
            decision. Python ledger application and order flow use runtime
            checks and conventional tests.
          </p>
          <small>
            {p.platform} · {p.at}
            <br />
            Source {p.sourceDigest} · Revision {p.revision}
          </small>
          {fault === "shares" && mutation && (
            <details>
              <summary>Requested-credit mutation · {mutation.result}</summary>
              <p>
                Detection check · {p.targets.mutation} · {mutation.obligation}
              </p>
              {mutation.result === "Counterexample" && (
                <p>
                  The checker’s witness concerns unrestricted kernel inputs. The
                  funded c3 example above is a separate runtime observation.
                </p>
              )}
              <pre>{mutation.diagnostic}</pre>
            </details>
          )}
          {Object.entries(p.details)
            .filter(([k]) => p.targets[k] !== "Passed")
            .map(([k, v]) => (
              <details key={k}>
                <summary>
                  {k} · {v.result}
                </summary>
                <pre>{v.diagnostic}</pre>
              </details>
            ))}
          <p>An unfinished proof alone does not establish a defect.</p>
        </div>
      </div>
    </details>
  );
}
export default function Lab() {
  const [fault, setFault] = useState("shares"),
    [data, setData] = useState<Data>(),
    [n, step] = useState(0),
    [error, fail] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/lab/" + fault, { signal: controller.signal })
      .then(async (r) => {
        if (!r.ok) throw Error("Lab unavailable");
        const d: Data = await r.json();
        if (!controller.signal.aborted) {
          setData(d);
          step(d.first - 1);
        }
      })
      .catch((e) => {
        if (!controller.signal.aborted) fail(e.message);
      });
    return () => controller.abort();
  }, [fault]);
  const frame = data?.frames[n],
    rejected = !!data && n >= data.first;
  const first = data?.errors[0];
  const cmd = frame?.left.commands.at(-1);
  return (
    <Experiment>
      <div className="research-title">
        <div>
          <h1>Break the Exchange</h1>
          <small>
            Experiment A · Ten shares · Disposable Python settlement
          </small>
        </div>
        <label>
          Fault{" "}
          <select
            aria-label="Fault"
            value={fault}
            onChange={(e) => {
              setData(undefined);
              fail("");
              setFault(e.target.value);
            }}
          >
            {Object.entries(faults).map(([id, title]) => (
              <option key={id} value={id}>
                {title}
              </option>
            ))}
          </select>
        </label>
        <a href="/replay">B · Would a halt have helped? →</a>
      </div>
      {error && <p role="alert">{error}</p>}
      {data && frame && (
        <>
          <section className="lab-strip">
            <div className="bar">
              <button disabled={!n} onClick={() => step(n - 1)}>
                <StepBack />
                Back
              </button>
              <button
                disabled={n === data.frames.length - 1}
                onClick={() => step(n + 1)}
              >
                <StepForward />
                {rejected ? "Cancel on correct branch" : "Step"}
              </button>
              <button onClick={() => step(0)}>
                <RotateCcw />
                Reset lab
              </button>
              <span className="spacer" />
              <button className="primary" onClick={() => step(data.first)}>
                <GitFork />
                Jump to first divergence
              </button>
            </div>
            <div className="steps">
              {data.frames.map(({ left }, i) => (
                <button key={i} aria-pressed={i === n} onClick={() => step(i)}>
                  {i === 0
                    ? "Opening"
                    : left.commands.at(-1)?.id +
                      " · " +
                      left.commands.at(-1)?.order}
                  {i === data.first ? " · Failure" : ""}
                </button>
              ))}
            </div>
            <div className="bar">
              {cmd ? (
                <b>
                  {cmd.id} · {cmd.owner} ·{" "}
                  {cmd.kind === "cancel"
                    ? "cancel " + cmd.order
                    : cmd.side +
                      " " +
                      cmd.qty +
                      " @ " +
                      dollars(cmd.limitCents)}
                </b>
              ) : (
                <b>Opening balances</b>
              )}
              <small>
                Initial supply {data.frames[0].left.shares} shares ·{" "}
                {dollars(data.frames[0].left.cash)}
              </small>
              <span className="spacer" />
              <small>
                Fork immediately before{" "}
                {data.frames[data.first].left.commands.at(-1)?.id} · Live ledger
                isolated
              </small>
            </div>
          </section>
          {rejected && first && (
            <section className="breach">
              <div className="bar">
                <b className="danger">
                  {first.field} · {first.expected} expected / {first.actual}{" "}
                  observed
                </b>
                <b>{data.rule}</b>
                <span className="spacer" />
                <small>
                  Rejected at c{data.first} · {data.target}
                </small>
              </div>
              <Why data={data} fault={fault} />
            </section>
          )}
          {fault === "shares" && (
            <div className="sharedCursor">
              <b>
                Buyer B · {time(n)} · {cmd?.id ?? "Opening"}
              </b>
              {[frame.left, frame.right].map((state, index) => (
                <div
                  key={index}
                  className={index && rejected ? "danger" : "trade-print"}
                >
                  <span>
                    {index
                      ? rejected
                        ? "Rejected candidate"
                        : "Experimental"
                      : "Correct branch"}
                  </span>
                  <strong>{state.accounts.B.freeShares} sh</strong>
                  <span>{dollars(state.accounts.B.heldCash)} held</span>
                </div>
              ))}
              {frame.right.sequence < n && (
                <small>Candidate frozen at c{frame.right.sequence}</small>
              )}
            </div>
          )}
          <div className="pair">
            <Ledger
              s={frame.left}
              peer={frame.right}
              opening={data.frames[0].left}
              rejected={rejected}
            />
            <Ledger
              faulty
              s={frame.right}
              peer={data.frames[frame.right.sequence].left}
              opening={data.frames[0].left}
              rejected={rejected}
            />
          </div>
        </>
      )}
    </Experiment>
  );
}
