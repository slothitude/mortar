"""MORTAR appetite — M9 v0. The trigger daemon: it decides when Mortar
builds a wall around a NEW object.

THE APPETITE (owner canon, four triggers in priority order):
  1. REFUSAL PRESSURE (primary): honest silences are work orders. Cluster by
     content words — the same content word refused >=3 times within a window
     confirms an object candidate. One refusal = noted, not built.
  2. LEDGER EVENTS (world-first): a signal naming an object with NO wall
     proves the object exists in the world — build its box from observed
     history (the signals become its first signposts).
  3. TRAVERSAL PRESSURE: a composed traversal passing through a thin or
     missing node (near-miss coverage noted) demands that box. Declared
     lane — the relationships tier feeds it; no feed here yet.
  4. MINER OPPORTUNITY: informational only — a new corpus means walls are
     offerable. Declared lane; it never makes a work order on its own.

Triggers 1 and 2 are the live feeds, and emit() applies them in priority
order: refusal clusters first, ledger events second. A work order is one
JSONL line in data/appetite_work_orders.jsonl:
  {"type": "refusal_cluster"|"ledger_event", "object_candidate": str,
   "needed_signposts": [words], "evidence": [ask texts or signals],
   "count": n}

WALL-LESS LAW (relationships.validate_against_fleet): a wall box is the
pair (object, action); it is wall-less when the pair is absent from EVERY
agent's pairs. Trigger 2 checks pairs, not bare objects — ("ladder",
"inspected") is wall-less even though ("ladder", "inspect") has a wall,
because no wall holds that pair.

THE TIME LAW holds here too: no clocks. The refusal window is POSITIONAL —
the last REFUSAL_WINDOW refusals in feed order — and emit order is
priority order, then candidate name. Deterministic, no RNG.

Run: python appetite.py   (drone refusal cluster + wall-less ladder signal)
"""
import json
import os
from collections import Counter

import mortar

REFUSAL_THRESHOLD = 3   # >=3 refusals on a shared content word confirm a box
REFUSAL_WINDOW = 12     # the window is positional: the last N refusal events

_HERE = os.path.dirname(os.path.abspath(__file__))
WORK_ORDER_PATH = os.path.join(_HERE, "data", "appetite_work_orders.jsonl")


class Appetite:
    """The trigger daemon. Feeds record (refusals, ledger signals); emit()
    applies the thresholds in priority order and appends work orders to the
    JSONL ledger. Confirmed events drain out of the pending pool — a built
    candidate is never re-emitted."""

    def __init__(self, fleet=None, threshold=REFUSAL_THRESHOLD,
                 window=REFUSAL_WINDOW):
        self.fleet = fleet or mortar.Fleet()   # read-only: walls live on disk
        # the wall-less law: the fleet's pairs, exactly as
        # relationships.validate_against_fleet builds them.
        self.pairs = set()
        for ag in self.fleet.agents:
            self.pairs |= ag.pairs
        self.threshold = threshold
        self.window = window
        self.refusals = []   # (content words, source), feed order = the time
        self.signals = []    # every ledger event seen, wall or not
        self._wallless = {}  # obj -> [(domain, obj, act), ...] naming a box
        self._built = set()  # candidates already worked: never re-emitted

    # -- feeds ---------------------------------------------------------------
    def feed_refusal(self, content_words, source):
        """Trigger 1: one honest silence. Noted, not built. The ask travels
        as its content words (the refusal feed's shape); duplicates inside
        one ask count once — hits are asks containing a word, not repeats."""
        words = tuple(dict.fromkeys(str(w).lower() for w in content_words if w))
        if not words:
            return
        self.refusals.append((words, source))
        del self.refusals[:-self.window]   # positional window, no clocks

    def feed_signal(self, signal):
        """Trigger 2: a world event (domain, obj, act). Returns True when the
        signal names a (object, action) pair NO wall holds — the object
        exists in the world and its box is demanded."""
        domain, obj, act = signal
        self.signals.append((domain, obj, act))
        if (obj, act) not in self.pairs:
            self._wallless.setdefault(obj, []).append((domain, obj, act))
            return True
        return False

    # -- thresholds ----------------------------------------------------------
    def _refusal_counts(self):
        """Hits per content word: how many DISTINCT asks in the window
        contain it."""
        counts = Counter()
        for words, _src in self.refusals:
            for w in set(words):
                counts[w] += 1
        return counts

    def emit(self, path=WORK_ORDER_PATH):
        """Apply the thresholds in priority order; append the work orders to
        the JSONL ledger (pass path=None to compute without writing).
        Returns the orders in emission order."""
        orders = []

        # priority 1 — REFUSAL PRESSURE. Greedy dominant-word clustering:
        # qualifying words are taken strongest-first (hits, then name) and
        # each confirmed cluster claims its asks, so the same ask never
        # confirms two boxes.
        qualifying = sorted(
            ((w, c) for w, c in self._refusal_counts().items()
             if c >= self.threshold),
            key=lambda t: (-t[1], t[0]))
        claimed = set()
        for word, _hits in qualifying:
            cluster = [e for e in self.refusals
                       if word in e[0] and e not in claimed]
            if len(cluster) < self.threshold:
                continue
            claimed.update(cluster)
            orders.append({
                "type": "refusal_cluster",
                "object_candidate": word,
                "needed_signposts": sorted(
                    {w for words, _src in cluster for w in words}),
                "evidence": [f"[{src}] {' '.join(words)}"
                             for words, src in cluster],
                "count": len(cluster),
            })
        # confirmed asks are built: they leave the pending window.
        self.refusals = [e for e in self.refusals if e not in claimed]

        # priority 2 — LEDGER EVENTS, world-first. >=1 signal naming a
        # wall-less pair proves the object; the signals become its first
        # signposts (the object words + the observed acts).
        for obj in sorted(self._wallless):
            if obj in self._built:
                continue
            events = self._wallless[obj]
            orders.append({
                "type": "ledger_event",
                "object_candidate": obj,
                "needed_signposts": sorted(
                    {w for _d, o, a in events for w in o.split() + [a]}),
                "evidence": [f"({d}, {o}, {a})" for d, o, a in events],
                "count": len(events),
            })
        self._built.update(o["object_candidate"] for o in orders)
        self._wallless.clear()   # demanded boxes are now worked

        if path and orders:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                for o in orders:
                    f.write(json.dumps(o, ensure_ascii=False) + "\n")
        return orders

    def status(self):
        """Pending candidates under threshold — the noted-not-built list.
        Returns {content word: hits}, strongest first, then alphabetical."""
        counts = self._refusal_counts()
        return {w: counts[w] for w in sorted(
            (w for w, c in counts.items() if c < self.threshold),
            key=lambda w: (-counts[w], w))}


# ---------------------------------------------------------------------------
def main():
    print("=== MORTAR appetite - the trigger daemon "
          "(triggers: refusal pressure + ledger events live) ===\n")
    app = Appetite()
    print(f"[fleet] {app.fleet.size()} walls loaded; "
          f"{len(app.pairs)} wall pairs known")

    # a fresh ledger file per run — the demo run IS the deterministic history
    os.makedirs(os.path.dirname(WORK_ORDER_PATH), exist_ok=True)
    open(WORK_ORDER_PATH, "w", encoding="utf-8").close()

    print("\n--- trigger 1: refusal pressure (drone x5, kayak x2, moon x1) ---")
    REFUSALS = [
        (["drone", "battery", "pack", "wont", "charge"], "chat"),
        (["drone", "battery", "swollen"], "chat"),
        (["drone", "rotor", "arm", "cracked"], "field"),
        (["drone", "flight", "time", "short"], "field"),
        (["drone", "pack", "charger"], "workshop"),
        (["kayak", "hull", "scratch"], "chat"),
        (["kayak", "paddle", "lease"], "chat"),
        (["moon", "phase", "tonight"], "chat"),
    ]
    for words, src in REFUSALS:
        app.feed_refusal(words, src)
        print(f"  refusal[{src}] noted, not built: {' '.join(words)}")

    orders = app.emit()
    print(f"\n[emit] {len(orders)} work order(s) from refusal clusters:")
    for o in orders:
        print(f"  {o['type']}: {o['object_candidate']} "
              f"(x{o['count']}, signposts: {' '.join(o['needed_signposts'])})")

    print("\n--- trigger 2: ledger event, world-first ---")
    wallless = app.feed_signal(("garage", "ladder", "inspected"))
    print(f"  signal (garage, ladder, inspected): pair in fleet walls? "
          f"{'YES' if not wallless else 'NO - wall-less'}")
    more = app.emit()
    orders += more
    for o in more:
        print(f"  {o['type']}: {o['object_candidate']} "
              f"(x{o['count']}, signposts: {' '.join(o['needed_signposts'])}) "
              f"- box demanded by observed history")

    pending = app.status()
    print("\n--- status: pending candidates under threshold "
          "(noted, not built) ---")
    for w, c in pending.items():
        print(f"  {w}: {c} refusal(s) - needs {app.threshold} to build")
    print(f"  (drone/ladder emitted; nothing else pending)")

    print(f"\n=== work orders ledger: {WORK_ORDER_PATH} ===")
    with open(WORK_ORDER_PATH, encoding="utf-8") as f:
        lines = f.read().splitlines()
    for i, line in enumerate(lines, 1):
        print(f"  #{i} {line}")
    print(f"\n[verify] {len(lines)} work order line(s); "
          f"emission order = priority order (refusals, then ledger events); "
          f"deterministic feed order, no RNG")
    assert any(o["type"] == "refusal_cluster"
               and o["object_candidate"] == "drone" for o in orders), \
        "drone cluster must confirm an object candidate"
    assert pending.get("kayak") == 2, "kayak stays noted under threshold"
    assert pending.get("moon") == 1, "moon stays noted (one refusal)"
    assert wallless and any(o["type"] == "ledger_event"
                            and o["object_candidate"] == "ladder"
                            for o in orders), \
        "the wall-less ladder pair demands its box"
    assert len(lines) >= 2, "at least drone + ladder work orders"


if __name__ == "__main__":
    main()
