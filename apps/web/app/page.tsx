"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  BookOpen,
  ChevronRight,
  Clock3,
  FlaskConical,
  GitFork,
  Keyboard,
  Menu,
  Pause,
  Play,
  Radio,
  RotateCcw,
  ShieldCheck,
  StepBack,
  StepForward,
  X,
  Zap,
} from "lucide-react";
import { dollars, time, modes } from "./market";
import { Entry } from "./replay/recording";
import { Chart } from "./terminal/Chart";
import { Audit, Book, Detail, Proof } from "./terminal/Panels";
import { useSession } from "./terminal/session";
import "./terminal/terminal.css";

function FingerprintTrail({
  events,
  end,
  tick,
}: {
  events: Entry[];
  end: number;
  tick: number;
}) {
  const { passed, ahead } = useMemo(() => {
    const slots = 120;
    const buckets = new Uint16Array(slots);
    let peak = 1;
    for (const e of events) {
      const idx = Math.min(
        slots - 1,
        Math.max(0, Math.floor((e.tick / Math.max(1, end)) * slots)),
      );
      buckets[idx] += e.fill ? 2 : 1;
      if (buckets[idx] > peak) peak = buckets[idx];
    }
    const split = Math.round((tick / Math.max(1, end)) * slots);
    let p = "",
      a = "";
    for (let i = 0; i < slots; i++) {
      const count = buckets[i];
      if (!count) continue;
      const x = ((i + 0.5) / slots) * 1000;
      const len = 1.6 + 6.4 * Math.min(1, Math.sqrt(count / peak));
      const seg = `M${x.toFixed(1)} ${(9 - len).toFixed(1)}V9`;
      if (i <= split) p += seg;
      else a += seg;
    }
    return { passed: p, ahead: a };
  }, [events, end, tick]);
  return (
    <svg
      className="fingerprint"
      viewBox="0 0 1000 9"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      {ahead && <path d={ahead} className="fpAhead" />}
      {passed && <path d={passed} className="fpPassed" />}
    </svg>
  );
}

export default function Terminal() {
  const d = useSession(),
    s = d.s;
  const [mobile, panel] = useState("Chart"),
    [tab, audit] = useState("Trade tape");
  const [modal, content] = useState(""),
    dialog = useRef<HTMLDialogElement>(null);
  function show(title: string) {
    content(title);
    dialog.current?.showModal();
  }
  const close = () => dialog.current?.close();
  const choose = (e: Entry) => {
    d.select(e);
    panel("Trade");
  };
  const selected = d.event
    ? d.events[d.event - 1]
    : d.visible.findLast((e) => e.fill);
  const halt = d.events.find((e) => e.kind === "halt");
  const trigger = halt && d.events.find((e) => e.fill?.id === halt.trade);
  const reopen = d.events.find((e) => e.kind === "reopen");
  const shock = d.events.find(
    (e) => e.kind === "news" && e.tick === s?.config.shock,
  );
  const fork = d.run?.recipe.fork;
  const phase = s?.frozen
    ? "Frozen"
    : s?.complete
      ? "Closed"
      : s?.halted
        ? "Halted"
        : s && s.haltUntil
          ? "Reopened"
          : d.playing
            ? "Playing"
            : "Paused";
  const locked = d.busy || !d.online;
  useEffect(() => {
    function keys(e: KeyboardEvent) {
      if (
        e.defaultPrevented ||
        dialog.current?.open ||
        e.ctrlKey ||
        e.metaKey ||
        e.altKey ||
        !(e.target instanceof HTMLElement) ||
        e.target.closest("input,select,textarea,[contenteditable=true]")
      )
        return;
      if (e.key === "?") {
        show("Keyboard shortcuts");
        return;
      }
      if (locked) return;
      if (e.code === "Space" && !e.target.closest("button,a")) {
        e.preventDefault();
        d.toggle();
      }
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
        e.preventDefault();
        d.step(e.key === "ArrowLeft" ? -1 : 1);
      }
    }
    document.addEventListener("keydown", keys);
    return () => document.removeEventListener("keydown", keys);
  });
  if (!s)
    return (
      <main className="terminal loading">
        <h1>AFTERBELL</h1>
        <span className="sim">Simulation</span>
        {d.error ? (
          <>
            <p role="alert">{d.error}</p>
            <button className="outline" onClick={d.reset}>
              Retry
            </button>
          </>
        ) : (
          <small>Loading market…</small>
        )}
      </main>
    );
  const change = (s.last ?? 10000) - 10000;
  const next = s.frozen
    ? "Reset session"
    : s.complete
      ? "Reset to replay"
      : s.halted
        ? "Reopens " + time(s.haltUntil)
        : shock && s.tick < shock.tick
          ? "Shock in " + (shock.tick - s.tick) + "s"
          : d.events[d.cursor]
            ? "Next · " + d.events[d.cursor].kind
            : d.isLive
              ? "Live session"
              : "Session close";
  const end = d.run?.end ?? Math.max(1, s.tick);
  const tick = d.pending?.tick ?? s.tick;
  const progress = Math.min(100, Math.max(0, (tick / end) * 100));
  const common = { d, s, selected, choose };
  const reset = () => {
    panel("Chart");
    audit("Trade tape");
    void d.reset();
  };
  return (
    <main className="terminal" data-panel={mobile}>
      <div className="mast">
        <div className="wordmark">
          <svg viewBox="0 0 32 30" fill="currentColor" aria-hidden="true">
            <path d="M0 26 12 4h6L6 26zm10 0L20 8l3 5-7 13zm10 0 5-9 5 9z" />
          </svg>
          AFTERBELL
        </div>
        <span className="sim">Simulation</span>
        <div className="ticker">
          <b>HBR</b>
          <strong>{s.last ? dollars(s.last) : "—"}</strong>
          {s.last && (
            <span className={change >= 0 ? "positive" : "negative"}>
              {change >= 0 ? "+" : ""}
              {dollars(change)}{" "}
              <span>
                ({change >= 0 ? "+" : ""}
                {(change / 100).toFixed(2)}%)
              </span>
            </span>
          )}
        </div>
        <div className="spacer" />
        <div className="marketTime">
          <Clock3 />
          {time(s.tick)}
        </div>
        <span className="network" role="status">
          <i className={!d.online ? "offline" : ""} />
          <span className="netLabel">
            {d.online ? "Connected" : "Reconnecting"}
          </span>
        </span>
        <button
          className="proofButton"
          aria-label="Proof report"
          onClick={() => show("Proof report")}
        >
          <ShieldCheck />
          <span>{"mode" in s ? modes[s.mode] : "Python reference"}</span>
        </button>
        <button
          className="deskOnly"
          aria-label="Keyboard shortcuts"
          onClick={() => show("Keyboard shortcuts")}
        >
          <Keyboard />
        </button>
        <button aria-label="Workspaces" onClick={() => show("Workspaces")}>
          <Menu />
        </button>
      </div>
      <div className="contextBar">
        <span className="contextMode">
          {d.isLive ? <Radio /> : fork ? <GitFork /> : <Activity />}
          {d.isLive ? "Live" : fork ? "Fork" : "Replay"}
        </span>
        <h1 className="scenarioTitle">
          {s.config.preset === "Flash crash"
            ? "The " + time(s.config.shock).slice(0, 5) + " Shock"
            : s.config.preset}
        </h1>
        <span className="redactionBar deskOnly" aria-hidden="true" />
        <small className="seedStamp deskOnly">Seed {s.config.seed}</small>
        <span className="spacer" />
        <button onClick={() => show("Guided demo")}>
          <BookOpen />
          Guided demo
        </button>
        <button
          className="outline"
          disabled={locked}
          onClick={d.isLive ? reset : d.switchLive}
        >
          {d.isLive ? "Replay shock" : "Go live"}
          <ChevronRight />
        </button>
      </div>
      <nav className="mobileTabs" aria-label="Terminal panels">
        {["Chart", "Book", "Trade", "Audit"].map((label) => (
          <button
            key={label}
            aria-pressed={mobile === label}
            onClick={() => panel(label)}
          >
            {label}
          </button>
        ))}
      </nav>
      {!d.online || d.error || s.frozen ? (
        <div className="warning" role="alert">
          {!d.online
            ? "Reconnecting · Last snapshot shown"
            : s.frozen
              ? "Frozen · " + s.frozen.field
              : d.error}
          {d.error && (
            <button aria-label="Dismiss" onClick={d.resetErrors}>
              <X />
            </button>
          )}
        </div>
      ) : null}
      <div className="panes">
        <Chart desk={d} s={s} choose={choose} />
        <Book s={s} />
        <Detail
          key={"sessionId" in s ? s.sessionId : fork ? "branch" : "history"}
          {...common}
          ledger={() => {
            if (selected) d.select(selected);
            audit("Ledger");
            panel("Audit");
          }}
        />
      </div>
      <section className="transport">
        <div className="playback">
          <button
            title="Reset"
            aria-label="Reset"
            disabled={locked}
            onClick={() => (d.isLive ? show("Reset live market") : reset())}
          >
            <RotateCcw />
          </button>
          <button
            aria-label="Previous event"
            title="Previous event"
            disabled={locked || d.cursor <= 1}
            onClick={() => d.step(-1)}
          >
            <StepBack />
          </button>
          <button
            className="action"
            aria-label={d.playing ? "Pause" : s.complete ? "Rewind" : "Play"}
            disabled={
              locked || !!d.pending || !!s.frozen || (d.isLive && s.complete)
            }
            onClick={d.toggle}
          >
            {d.playing ? (
              <Pause fill="currentColor" />
            ) : s.complete ? (
              <RotateCcw />
            ) : (
              <Play fill="currentColor" />
            )}
          </button>
          <button
            aria-label="Next event"
            title="Next event"
            disabled={
              locked || (!d.events[d.cursor] && (!d.isLive || s.complete))
            }
            onClick={() => d.step(1)}
          >
            <StepForward />
          </button>
          <select
            aria-label="Speed"
            disabled={locked || (d.isLive && s.complete)}
            value={d.speed}
            onChange={(e) => d.rate(+e.target.value)}
          >
            {[1, 5, 20].map((n) => (
              <option key={n} value={n}>
                {n}×
              </option>
            ))}
          </select>
          <div
            className={"phase" + (s.halted || s.frozen ? " phaseAlert" : "")}
          >
            <b className={s.frozen ? "negative" : s.halted ? "amber" : ""}>
              {d.busy ? "Updating…" : d.pending ? "Seeking…" : phase}
            </b>
            <small>{next}</small>
          </div>
        </div>
        <div className="rail">
          <FingerprintTrail events={d.events} end={end} tick={tick} />
          <div className="railLine">
            <span className="railTrack" aria-hidden="true">
              <span className="railFill" style={{ width: progress + "%" }} />
            </span>
            {[shock, halt, reopen].map(
              (e, i) =>
                e && (
                  <i
                    key={i}
                    className={
                      e.kind === "halt"
                        ? "haltMark"
                        : e.kind === "reopen"
                          ? "reopenMark"
                          : ""
                    }
                    style={{ left: (e.tick / end) * 100 + "%" }}
                  />
                ),
            )}
            {s.frozen && (
              <i
                className="freezeMark"
                role="img"
                aria-label={
                  "Market frozen at " + time(s.tick) + " · " + s.frozen.field
                }
                style={{ left: (s.tick / end) * 100 + "%" }}
              />
            )}
            {fork && (
              <i
                className="branchMark"
                style={{ left: (fork.tick / end) * 100 + "%" }}
              />
            )}
            <input
              aria-label="Seek time"
              type="range"
              min={0}
              max={end}
              disabled={locked || !!s.frozen || (d.isLive && !s.tick)}
              value={tick}
              aria-valuetext={time(tick)}
              onChange={(e) => d.go(+e.target.value)}
            />
          </div>
          <div className="markers">
            <small>{time(0)}</small>
            <div className="spacer" />
            {fork && (
              <button disabled={locked} onClick={() => d.go(fork.tick)}>
                <GitFork />
                Fork
              </button>
            )}
            {shock && (
              <button
                disabled={locked}
                onClick={() => {
                  d.select(shock);
                  panel("Trade");
                }}
              >
                <Zap />
                Shock
              </button>
            )}
            {trigger && (
              <button disabled={locked} onClick={() => choose(trigger)}>
                <i className="offline" />
                First halt
              </button>
            )}
            {reopen && (
              <button disabled={locked} onClick={() => d.select(reopen)}>
                <i />
                Reopen
              </button>
            )}
            <div className="spacer" />
            <small>{time(end)}</small>
          </div>
        </div>
        <button
          className="breakButton"
          onClick={() => show("Break the Exchange")}
        >
          <FlaskConical />
          Break the Exchange
        </button>
      </section>
      <Audit {...common} tab={tab} change={audit} />
      <dialog ref={dialog} aria-label={modal}>
        <button className="close" aria-label="Close" onClick={close}>
          <X />
        </button>
        <h2>{modal}</h2>
        {modal === "Proof report" ? (
          <Proof info={d.proof} />
        ) : modal === "Keyboard shortcuts" ? (
          <>
            <p>
              Space plays or pauses. Left and right arrows move one event. Press
              ? for this panel and Escape to close.
            </p>
            <p>
              Text fields and selectors retain their native keys. Space
              activates a focused button.
            </p>
          </>
        ) : modal === "Workspaces" ? (
          <div className="destinations">
            <a href="/ten">Ten shares</a>
            <a href="/shock">Live market &amp; scenario editor</a>
            <a href="/replay">Replay library &amp; comparisons</a>
            <button onClick={() => show("Keyboard shortcuts")}>
              Keyboard shortcuts
            </button>
          </div>
        ) : modal === "Reset live market" ? (
          <>
            <p>
              This replaces the shared live market using the current scenario.
              Saved recordings stay intact.
            </p>
            <button
              className="action"
              onClick={() => {
                close();
                void d.resetLive();
              }}
            >
              Reset live market
            </button>
          </>
        ) : modal === "Break the Exchange" ? (
          <>
            <p>
              Fork Ten shares before the second buyer trades. A disposable
              Python candidate credits seven shares for a fill of three. The
              invariant checker rejects it before settlement. Your live ledger
              stays intact.
            </p>
            <div className="destinations">
              <a href="/lab">
                A · Four phantom shares <ChevronRight />
              </a>
              <a href="/replay">
                B · Compare the shock without a halt <ChevronRight />
              </a>
            </div>
          </>
        ) : (
          <>
            <p>
              Start one second before the shock. Step through the withdrawals,
              follow the sell program to the first halt, then inspect the buyer
              and seller in the ledger.
            </p>
            <div className="destinations">
              <button
                onClick={() => {
                  close();
                  reset();
                }}
              >
                Start at 09:40:59
              </button>
              {shock && (
                <button
                  onClick={() => {
                    close();
                    choose(shock);
                  }}
                >
                  Inspect the shock
                </button>
              )}
              {trigger && (
                <button
                  onClick={() => {
                    close();
                    d.select(trigger);
                    panel("Audit");
                    audit("Ledger");
                  }}
                >
                  Trace the halt to the ledger
                </button>
              )}
              <button onClick={() => show("Break the Exchange")}>
                Explore both experiments
              </button>
            </div>
          </>
        )}
      </dialog>
    </main>
  );
}
