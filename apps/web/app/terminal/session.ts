import { useEffect, useMemo, useRef, useState } from "react";
import { kernelInfo, KernelInfo } from "../market";
import { Frame, request, useFeed } from "../shock/feed";
import { Entry, load, record, Run, View } from "../replay/recording";

export type Column = Pick<Frame, "tick" | "bids" | "asks">;
export type Screen = View | Frame;
export type Cursor = { tick: number; event: number };
type History = { run: Run; columns: Column[]; view: View; event: number };
const seek = (id: string, { tick, event }: Cursor, signal: AbortSignal) =>
  load<View>("/" + id + "/seek?tick=" + tick + "&event=" + event, signal);
const opening = { tick: 659, event: 0 };

export function useSession() {
  const { state: live, online, reload } = useFeed();
  const [history, setHistory] = useState<History>();
  const [isLive, setLive] = useState(false);
  const [playing, play] = useState(false);
  const [speed, rate] = useState(1);
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  const [proof, report] = useState<KernelInfo>();
  const [samples, sample] = useState<Column[]>([]);
  const job = useRef<AbortController | null>(null);
  const [pending, track] = useState<Cursor>();
  const run = isLive ? undefined : history?.run;
  const s = isLive ? live : history?.view;
  const events: Entry[] = run?.events ?? live?.events ?? [];
  const event = isLive ? 0 : (history?.event ?? 0);
  const cursor = event || s?.sequence || 0;
  const visible = useMemo(
    () => events.slice(0, s?.sequence ?? 0),
    [events, s?.sequence],
  );
  const playingNow = isLive ? !!live?.running : playing;
  const stop = () => {
    play(false);
    track(undefined);
  };
  const resetErrors = () => fail("");

  // Only publish a completed seek. Never mix a new clock with an old book.
  async function build(
    body: object,
    where: Cursor,
    command?: Record<string, unknown>,
  ) {
    stop();
    job.current?.abort();
    const controller = new AbortController();
    job.current = controller;
    const { signal } = controller;
    wait(true);
    resetErrors();
    try {
      const { id } = await record(body, signal, () => {});
      const [data, columns, view] = await Promise.all([
        load<Run>("/" + id, signal),
        load<Column[]>("/" + id + "/depth", signal),
        seek(id, where, signal),
      ]);
      if (signal.aborted) return;
      if (command) {
        const receipt = data.events.find((e) => e.commandId === command.id);
        if (receipt?.kind === "rejected")
          fail(receipt.detail ?? "Order rejected");
      }
      setHistory({ run: { ...data, id }, columns, view, event: where.event });
      setLive(false);
    } catch (e) {
      if (!signal.aborted) fail((e as Error).message);
    } finally {
      if (!signal.aborted) wait(false);
    }
  }
  function reset() {
    rate(1);
    return build({ source: "crash" }, opening);
  }
  useEffect(() => {
    const timer = window.setTimeout(reset, 0);
    return () => {
      clearTimeout(timer);
      job.current?.abort();
    };
  }, []);
  useEffect(() => {
    if (!online) {
      play(false);
      return;
    }
    let active = true;
    kernelInfo()
      .then((p) => {
        if (active) report(p);
      })
      .catch(() => {
        if (active) report(undefined);
      });
    return () => {
      active = false;
    };
  }, [online]);
  useEffect(() => {
    sample([]);
  }, [live?.sessionId]);
  useEffect(() => {
    if (!live) return;
    const { tick, bids, asks } = live;
    sample((prev) =>
      prev
        .concat({ tick, bids, asks })
        .filter(
          (c, i, a) =>
            i === a.length - 1 || Math.floor(c.tick / 5) < Math.floor(tick / 5),
        ),
    );
  }, [live]);
  useEffect(() => {
    if (!pending || !run) return;
    const controller = new AbortController();
    seek(run.id, pending, controller.signal)
      .then((view) => {
        if (controller.signal.aborted) return;
        setHistory((h) => h && { ...h, view, event: pending.event });
        if (view.complete) play(false);
        track(undefined);
      })
      .catch((e) => {
        if (!controller.signal.aborted) {
          stop();
          fail(e.message);
        }
      });
    return () => controller.abort();
  }, [pending, run]);
  useEffect(() => {
    if (!playing || !run || !s) return;
    const start = performance.now(),
      origin = s.tick;
    let last = origin;
    let inFlight = false;
    const step = () => {
      if (inFlight) return;
      const tick = Math.min(
        run.end,
        origin + Math.floor(((performance.now() - start) * speed) / 1000),
      );
      if (tick <= last) return;
      inFlight = true;
      seek(run.id, { tick, event: 0 }, controller.signal)
        .then((view) => {
          if (controller.signal.aborted) return;
          setHistory((h) => h && { ...h, view, event: 0 });
          last = tick;
          if (view.complete) play(false);
        })
        .catch((e) => {
          if (!controller.signal.aborted) {
            play(false);
            fail(e.message);
          }
        })
        .finally(() => {
          inFlight = false;
        });
    };
    const controller = new AbortController();
    const timer = setInterval(step, 50);
    return () => {
      clearInterval(timer);
      controller.abort();
    };
  }, [playing, speed, run]);
  async function send(path: string, body: object) {
    if (!live || !online || busy) return;
    wait(true);
    resetErrors();
    try {
      await request("/" + live.sessionId + path, body);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  function go(tick: number, seq = 0) {
    if (busy || !online || !s) return;
    const dest = { tick, event: seq };
    resetErrors();
    if (isLive) {
      if (live?.mode !== "reference" || live.frozen) {
        fail("Replay requires a healthy Python reference session.");
        return;
      }
      return build({ source: "live", sessionId: live.sessionId }, dest);
    }
    play(false);
    track(dest);
  }
  function select(e: Entry) {
    go(e.tick, e.sequence);
  }
  function step(dir: number) {
    const e = events[(pending?.event || cursor) - 1 + dir];
    if (e) select(e);
    else if (dir > 0 && isLive && !s?.complete && !s?.frozen)
      void send("/control", { action: "step" });
  }
  function toggle() {
    if (!s || !online || busy || pending || s.frozen || (isLive && s.complete))
      return;
    if (isLive) void send("/control", { action: s.running ? "pause" : "play" });
    else if (s.complete) {
      track({ tick: 0, event: 0 });
      play(false);
    } else play(!playing);
  }
  function switchLive() {
    stop();
    resetErrors();
    setLive(true);
  }
  function fork() {
    if (!run || !s) return;
    const point = {
      tick: s.tick,
      after: event,
      change: "unchanged",
      amount: 100,
    };
    return build(
      { source: "fork", baseline: run.id, fork: point },
      { tick: s.tick, event: 0 },
    );
  }
  function trade(command: Record<string, unknown>) {
    if (isLive) return send("/orders", command);
    if (!run?.parent || !s) return;
    const orders = run.recipe.orders.concat({ tick: s.tick, command });
    return build(
      { source: "fork", baseline: run.parent, fork: run.recipe.fork, orders },
      { tick: s.tick, event: 0 },
      command,
    );
  }
  return {
    s,
    run,
    online,
    proof,
    busy,
    error,
    resetErrors,
    isLive,
    switchLive,
    reset,
    select,
    step,
    toggle,
    go,
    fork,
    trade,
    playing: playingNow,
    speed: isLive ? live?.speed : speed,
    rate: (n: number) =>
      isLive ? send("/control", { action: "speed", speed: n }) : rate(n),
    pending,
    cursor,
    event,
    events,
    visible,
    columns: isLive ? samples : (history?.columns ?? []),
    reload,
    resetLive: async () => {
      if (!live) return;
      wait(true);
      try {
        await request("", live.config);
        reload();
        resetErrors();
      } catch (e) {
        fail((e as Error).message);
      } finally {
        wait(false);
      }
    },
  };
}
export type Desk = ReturnType<typeof useSession>;
