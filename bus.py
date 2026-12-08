"""MORTAR signal layer — M5 v0. Godot semantics on the wall engine.

Signal  = typed event from a turn: (domain, object, action) + timestamp.
connect = agents/rules subscribe to emitter patterns (cross-domain reflexes).
Gate    = an ordered chain: step N+1 awaits signal N. Process = gate chain.
Parallel: chains sharing no signals run concurrently — the bus is the only
sync point, and per-agent walls already isolate state.

DESIGN LAW: the bus orchestrates, the walls still answer.

Run: python bus.py   (demo: one gated 3-step chain + two parallel chains,
                      cross-domain reflex, and the signal log with tense)
"""
import threading
import time

import mortar

fleet = mortar.Fleet()  # walls answer; the bus only sequences


# ---------------------------------------------------------------------------
class Signal:
    def __init__(self, domain, obj, act, payload=None):
        self.domain, self.obj, self.act = domain, obj, act
        self.payload = payload or {}
        self.ts = time.time()

    def matches(self, pattern):
        """pattern: dict with any of domain/object/act (None = wildcard)."""
        return all(
            v is None or getattr(self, k) == v
            for k, v in pattern.items()
        )

    def __repr__(self):
        t = time.strftime("%H:%M:%S", time.localtime(self.ts))
        return f"[{t}] ({self.domain}, {self.obj}, {self.act})"


class Bus:
    def __init__(self):
        self.log = []
        self.connections = []  # (pattern, handler)
        self.lock = threading.Lock()
        self.waiters = {}      # chain id -> threading.Event

    def connect(self, pattern, handler):
        self.connections.append((pattern, handler))

    def emit(self, sig):
        with self.lock:
            self.log.append(sig)
        for pattern, handler in self.connections:
            if sig.matches(pattern):
                handler(sig)
        for ev in list(self.waiters.values()):
            ev.set()

    def ask(self, text):
        """The walls answer — unchanged from the engine."""
        return fleet.ask_bm25(text)


# ---------------------------------------------------------------------------
class GateChain(threading.Thread):
    """A process = ordered steps. Step i runs, then emits done-signal i;
    step i+1 awaits it. Independent chains simply run on their own thread."""

    def __init__(self, bus, name, steps):
        super().__init__(name=name)
        self.bus, self.steps = bus, steps

    def run(self):
        prev_done = None
        for i, step in enumerate(self.steps):
            if prev_done is not None:            # GATE: await prior signal
                ev = threading.Event()
                self.bus.waiters[id(ev)] = ev
                triggered = [s for s in self.bus.log if s.matches(prev_done)]
                if not triggered:
                    ev.wait(timeout=10)
                self.bus.waiters.pop(id(ev), None)
            reply = self.bus.ask(step["ask"])
            print(f"  [{self.name}·step{i+1}] {step['ask']!r} -> {reply[:90]}")
            done = step.get("emit") or {
                "domain": None, "obj": None, "act": f"done{i+1}"
            }
            self.bus.emit(Signal(done.get("domain"), done.get("obj"), done.get("act")))
            time.sleep(0.05)  # let parallel chains interleave visibly


# ---------------------------------------------------------------------------
def main():
    bus = Bus()

    # Cross-domain reflex: garage inspects the ladder -> firstaid speaks up.
    def ladder_reflex(sig):
        print(f"  [reflex·firstaid] ladder inspected — checking the wall...")
        print(f"  [reflex·firstaid] {bus.ask('the ladder needs its yearly look-over')[:80]}")
    bus.connect({"domain": "garage", "act": "ladder_inspected"}, ladder_reflex)

    print("=== M5 v0 — signals, gates, parallel chains ===\n")

    # Chain A: gated 3-step tyre process (sequence matters — order enforced).
    chain_a = GateChain(bus, "tyre", [
        {"ask": "the car tyre is worn and needs replacing", "emit": {"domain": "garage", "obj": "tyre", "act": "removed"}},
        {"ask": "how do I seat a new tyre on the rim",      "emit": {"domain": "garage", "obj": "tyre", "act": "seated"}},
        {"ask": "the wheel nuts after a tyre change",       "emit": {"domain": "garage", "obj": "tyre", "act": "tightened"}},
    ])

    # Chain B: independent pets chain — no shared signals with A, so it runs
    # in parallel; its ordering is its own.
    chain_b = GateChain(bus, "pets", [
        {"ask": "the dog is pacing by the door", "emit": {"domain": "pets", "obj": "dog", "act": "walked"}},
        {"ask": "the cat is hungry",             "emit": {"domain": "pets", "obj": "cat", "act": "fed"}},
    ])

    # Chain C: a single reflex trigger — inspect the ladder, reflex fires.
    chain_c = GateChain(bus, "garage", [
        {"ask": "the ladder is due its inspection", "emit": {"domain": "garage", "obj": "ladder", "act": "ladder_inspected"}},
    ])

    t0 = time.perf_counter()
    chain_a.start(); chain_b.start(); chain_c.start()
    chain_a.join(); chain_b.join(); chain_c.join()
    dt = time.perf_counter() - t0

    print(f"\n=== signal log ({len(bus.log)} signals, all chains in {dt:.2f}s) ===")
    for s in bus.log:
        print(f"  {s}")


if __name__ == "__main__":
    main()
