"""MORTAR ledger — M5 v0. Sequence queries over the signal bus.

THE TIME LAW: wall-clock is irrelevant; signal ORDER is the logic.
Before/after = position in bus.log. The log IS the history — positions
prove the answers, timestamps prove nothing.

Run: python ledger.py   (runs the bus demo chains, then asks causal questions)
"""
from bus import Bus, GateChain, Signal

# Known object sequences (demo table). Keyed by object; tuple of acts in order.
SEQUENCES = {
    "tyre": ("removed", "seated", "tightened"),
}


def _pat(pattern):
    """Accept a Signal, a pattern dict, or None (wildcard)."""
    if pattern is None or isinstance(pattern, dict):
        return {"domain": None, "obj": None, "act": None, **(pattern or {})}
    return {"domain": pattern.domain, "obj": pattern.obj, "act": pattern.act}


class Ledger:
    def __init__(self, bus_or_log):
        self.log = bus_or_log.log if isinstance(bus_or_log, Bus) else bus_or_log

    # -- core: order = list position, nothing else --------------------------
    def _pos(self, a):
        """Log position of a Signal (identity) or a pattern dict (first match)."""
        if isinstance(a, Signal):
            for i, s in enumerate(self.log):
                if s is a:
                    return i
            raise ValueError("signal not in this log")
        p = _pat(a)
        for i, s in enumerate(self.log):
            if s.matches(p):
                return i
        raise ValueError(f"no signal matches {a}")

    def happens_before(self, a, b):
        """a happened before b  <=>  pos(a) < pos(b) in the log."""
        return self._pos(a) < self._pos(b)

    # -- queries -------------------------------------------------------------
    def history(self, pattern=None):
        """All matching signals in log order, as (position, signal) pairs."""
        p = _pat(pattern)
        return [(i, s) for i, s in enumerate(self.log) if s.matches(p)]

    def last(self, pattern=None):
        """Most recent matching signal (position, signal), or None."""
        h = self.history(pattern)
        return h[-1] if h else None

    def chain_of(self, obj):
        """The ordered event sequence for one object, across domains."""
        return self.history({"obj": obj})

    def resume(self, obj):
        """What this object's chain is 'waiting for', per the sequence table.

        Returns (done_acts, next_act_or_None). next is None => chain complete
        (or no known sequence for this object).
        """
        expected = SEQUENCES.get(obj)
        if expected is None:
            return [], None
        acts = [s.act for _, s in self.chain_of(obj)]
        done = []
        for want in expected:
            if done == acts[: len(done)] and len(acts) > len(done) and acts[len(done)] == want:
                done.append(want)
            else:
                break
        return done, (expected[len(done)] if len(done) < len(expected) else None)

    # -- formatting: positions, never clocks ---------------------------------
    def format(self, pattern=None):
        lines = []
        for i, s in self.history(pattern):
            lines.append(f"  #{i:<3} ({s.domain}, {s.obj}, {s.act})")
        return lines


# ---------------------------------------------------------------------------
def main():
    bus = Bus()

    def ladder_reflex(sig):
        print(f"  [reflex·firstaid] ladder inspected — checking the wall...")

    bus.connect({"domain": "garage", "act": "ladder_inspected"}, ladder_reflex)

    print("=== running the bus demo chains (3 parallel chains) ===")
    chain_a = GateChain(bus, "tyre", [
        {"ask": "the car tyre is worn and needs replacing", "emit": {"domain": "garage", "obj": "tyre", "act": "removed"}},
        {"ask": "how do I seat a new tyre on the rim",      "emit": {"domain": "garage", "obj": "tyre", "act": "seated"}},
        {"ask": "the wheel nuts after a tyre change",       "emit": {"domain": "garage", "obj": "tyre", "act": "tightened"}},
    ])
    chain_b = GateChain(bus, "pets", [
        {"ask": "the dog is pacing by the door", "emit": {"domain": "pets", "obj": "dog", "act": "walked"}},
        {"ask": "the cat is hungry",             "emit": {"domain": "pets", "obj": "cat", "act": "fed"}},
    ])
    chain_c = GateChain(bus, "garage", [
        {"ask": "the ladder is due its inspection", "emit": {"domain": "garage", "obj": "ladder", "act": "ladder_inspected"}},
    ])
    chain_a.start(); chain_b.start(); chain_c.start()
    chain_a.join(); chain_b.join(); chain_c.join()

    led = Ledger(bus)
    print(f"\n=== ledger: the log is the history ({len(bus.log)} signals, order = position) ===")
    print("\n".join(led.format()))

    removed = {"domain": "garage", "obj": "tyre", "act": "removed"}
    tightened = {"domain": "garage", "obj": "tyre", "act": "tightened"}
    fed = {"domain": "pets", "obj": "cat", "act": "fed"}

    print("\n=== causal questions ===")
    pa, pb = led._pos(removed), led._pos(tightened)
    print(f"Q: did the tyre get removed before it was tightened?")
    print(f"A: {'YES' if led.happens_before(removed, tightened) else 'NO'} - removed is at #{pa}, tightened at #{pb} (#{pa} < #{pb}).")

    print(f"\nQ: what has the dog done, in order?")
    dog = led.chain_of("dog")
    print("A: " + (" -> ".join(f"{s.act} (#{i})" for i, s in dog) or "nothing") + f" - {len(dog)} event(s).")

    done, nxt = led.resume("tyre")
    print(f"\nQ: what is the tyre chain waiting for?")
    if nxt is None:
        print(f"A: nothing - chain complete: {' -> '.join(done)} (all steps in log order).")
    else:
        print(f"A: done so far: {', '.join(done) or 'none'}; waiting for '{nxt}'.")

    pc = led._pos(fed)
    print(f"\nQ: what happened before the cat was fed?")
    before = [(i, s) for i, s in led.history() if i < pc]
    print(f"A: cat fed is at #{pc}; {len(before)} signal(s) precede it:")
    print("\n".join(f"  #{i:<3} ({s.domain}, {s.obj}, {s.act})" for i, s in before) or "  (none)")

    # resume() mid-chain proof: a fresh bus where the tyre chain stopped early.
    print("\n=== resume() mid-chain (fresh bus, tyre stopped after step 2) ===")
    part = Bus()
    for d, o, a in [("garage", "tyre", "removed"), ("garage", "tyre", "seated")]:
        part.emit(Signal(d, o, a))
    led2 = Ledger(part)
    done, nxt = led2.resume("tyre")
    print(f"Q: what is the tyre chain waiting for?")
    print(f"A: done so far: {', '.join(done)}; waiting for '{nxt}'.")
    assert done == ["removed", "seated"] and nxt == "tightened"


if __name__ == "__main__":
    main()
