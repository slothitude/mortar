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
     missing node (near-miss coverage noted) demands that box. LIVE: the
     relationships tier feeds explain() results — every node on the chosen
     path is resolved the wall-less way. A node whose pair NO wall holds is
     completely wall-less and confirms on one hit (the ledger trigger's
     law); a node whose pair a wall holds but whose retrieval reply refuses
     is a near-miss hole and needs the same 3-hit window as refusals.
  4. MINER OPPORTUNITY: informational only — a new corpus means walls are
     offerable. LIVE as a status line from feed_miner; it never makes a
     work order on its own (opportunity without demand).

emit() applies the live triggers in priority order: refusal clusters
first, ledger events second, traversal pressure third. A work order is one
JSONL line in data/appetite_work_orders.jsonl:
  {"type": "refusal_cluster"|"ledger_event"|"traversal_pressure",
   "object_candidate": str, "needed_signposts": [words],
   "evidence": [ask texts or signals], "count": n}

WALL-LESS LAW (relationships.validate_against_fleet): a wall box is the
pair (object, action); it is wall-less when the pair is absent from EVERY
agent's pairs. Trigger 2 checks pairs, not bare objects — ("ladder",
"inspected") is wall-less even though ("ladder", "inspect") has a wall,
because no wall holds that pair.

THE TIME LAW holds here too: no clocks. The refusal window is POSITIONAL —
the last REFUSAL_WINDOW refusals in feed order — and emit order is
priority order, then candidate name. Deterministic, no RNG.

Run: python appetite.py   (drone refusal cluster + wall-less ladder signal,
    complete solar traversal, thin inverter node, 3-hit near-miss, miner status)
"""
import json
import os
from collections import Counter

import mortar
import relationships

REFUSAL_THRESHOLD = 3   # >=3 refusals on a shared content word confirm a box
REFUSAL_WINDOW = 12     # the window is positional: the last N refusal events

_HERE = os.path.dirname(os.path.abspath(__file__))
WORK_ORDER_PATH = os.path.join(_HERE, "data", "appetite_work_orders.jsonl")


# ---------------------------------------------------------------------------
# Traversal-pressure resolution (trigger 3). A graph node is (wall_object,
# wall_action) — an address into the fleet's phrase walls — so its wall
# patch resolves the wall-less way: pair absent from every agent's pairs is
# a missing box; pair held but retrieval refusing is a near-miss hole.
# ---------------------------------------------------------------------------
def _path_nodes(path):
    """relationships.nodes_of() for an explain result's path: the start
    node, then each edge's destination."""
    if not path:
        return []
    first = path[0]
    src = (first.src if hasattr(first, "src") else first[0])
    return [src] + [(e.dst if hasattr(e, "dst") else e[1]) for e in path]


def _path_label(path, nodes):
    """The composed chain of the chosen path — the 'path Y' of the evidence."""
    if not path:
        return ""
    names = [f"{o}.{a}" for o, a in nodes]
    rels = [(e.rel if hasattr(e, "rel") else e[2]) for e in path]
    return names[0] + "".join(f" -{r}-> {n}" for r, n in zip(rels, names[1:]))


def _node_state(node, fleet, pairs):
    """Resolve one node's wall patch: ('missing', None) when the pair is
    absent from every agent's pairs, ('refusal', reply) when the pair is
    held but the retrieval reply refuses, else ('complete', reply)."""
    obj, act = node
    if (obj, act) not in pairs:
        return "missing", None
    reply = fleet.ask_bm25(f"{obj} {act}")
    if reply.startswith("[no wall"):
        return "refusal", reply
    return "complete", reply


class Appetite:
    """The trigger daemon. Feeds record (refusals, ledger signals, thin
    traversals, miner offers); emit() applies the thresholds in priority
    order and appends work orders to the JSONL ledger. Confirmed events
    drain out of the pending pool — a built candidate is never re-emitted."""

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
        self.refusals = []    # (content words, source), feed order = the time
        self.signals = []     # every ledger event seen, wall or not
        self.traversals = []  # ([thin (obj, act, kind)], path label), in order
        self.miner_events = []   # (corpus, patches) — status only, never built
        self._wallless = {}   # obj -> [(domain, obj, act), ...] naming a box
        self._built = set()   # candidates already worked: never re-emitted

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

    def feed_traversal(self, explain_result, fleet):
        """Trigger 3: one composed traversal. Every node on the chosen path
        is resolved the wall-less way (_node_state): thin when its wall pair
        is missing from EVERY agent's pairs (completely wall-less — confirms
        on one hit, like a ledger event) or when the pair is held but the
        retrieval reply refuses (near-miss hole — same 3-hit window as
        refusals). Returns (thin nodes, path label). A feed with no thin
        node never enters the window: pressure only accumulates where a
        traversal actually rubbed against a gap."""
        path = explain_result.get("path") or []
        nodes = _path_nodes(path)
        label = _path_label(path, nodes)
        thin = []
        for obj, act in nodes:
            kind, _reply = _node_state((obj, act), fleet, self.pairs)
            if kind != "complete":
                thin.append((obj, act, kind))
        if thin:
            self.traversals.append((thin, label))
            del self.traversals[:-self.window]   # positional window, no clocks
        return thin, label

    def feed_miner(self, corpus_name, patch_count):
        """Trigger 4: a new corpus means walls are offerable. Informational
        only — records the status entry and returns the status line; emit()
        never turns it into a work order. Opportunity without demand: the
        miner offers boxes, the refusals and traversals must still ask."""
        self.miner_events.append((str(corpus_name), int(patch_count)))
        return (f"walls offerable from corpus {corpus_name} "
                f"({patch_count} patches) - status only, never a work order "
                f"on its own")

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
        # priority 3 — TRAVERSAL PRESSURE. A composed path that threads a
        # thin node demands that box: a pair no wall holds confirms on one
        # hit (the ledger trigger's law); a pair held but unreachable by
        # retrieval is a near-miss and needs the 3-hit window. Hits count
        # DISTINCT feeds, not repeats inside one feed — the refusal law.
        hits, kinds, words, evidence = self._thin_summary()
        for obj in sorted(hits):
            if obj in self._built:
                continue
            needed = 1 if "missing" in kinds[obj] else self.threshold
            if hits[obj] < needed:
                continue
            orders.append({
                "type": "traversal_pressure",
                "object_candidate": obj,
                "needed_signposts": sorted(words[obj]),
                "evidence": evidence[obj],
                "count": hits[obj],
            })
        self._built.update(o["object_candidate"] for o in orders)
        self._wallless.clear()   # demanded boxes are now worked
        # traversal feeds whose thin boxes are all built leave the window;
        # a feed mixing a built box with a still-pending one stays counted.
        self.traversals = [(thin, label) for thin, label in self.traversals
                           if not {t[0] for t in thin} <= self._built]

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

    # -- traversal pressure --------------------------------------------------
    def _thin_summary(self):
        """Roll the traversal window up: hits per thin object (distinct
        feeds), the thin kinds seen, the node words, the evidence lines."""
        hits, kinds, words, evidence = {}, {}, {}, {}
        for thin, label in self.traversals:
            for obj in {t[0] for t in thin}:
                hits[obj] = hits.get(obj, 0) + 1
            for obj_n, act_n, kind in thin:
                kinds.setdefault(obj_n, set()).add(kind)
                words.setdefault(obj_n, set()).update(
                    obj_n.split() + act_n.split())
                evidence.setdefault(obj_n, []).append(
                    f"traversal pressure: node {obj_n}.{act_n} on path {label}")
        return hits, kinds, words, evidence

    def thin_status(self):
        """Pending traversal-pressure candidates under their threshold —
        {object: (hits, needed)}, strongest first, then alphabetical."""
        hits, kinds, _words, _evidence = self._thin_summary()
        return {obj: (hits[obj],
                      1 if "missing" in kinds[obj] else self.threshold)
                for obj in sorted(
                    (o for o in hits
                     if o not in self._built
                     and hits[o] < (1 if "missing" in kinds[o]
                                    else self.threshold)),
                    key=lambda o: (-hits[o], o))}


# ---------------------------------------------------------------------------
def main():
    print("=== MORTAR appetite - the trigger daemon "
          "(triggers: refusals + ledger events + traversal pressure live; "
          "miner = status only) ===\n")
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

    # -- trigger 3: traversal pressure ---------------------------------------
    print("\n--- trigger 3: traversal pressure (the solar question, "
          "complete walls) ---")
    g = relationships.WorldGraph()
    ex = g.explain("why does my solar battery stop charging "
                   "when I connect another appliance?")
    thin, label = app.feed_traversal(ex, app.fleet)
    print(f"  [traversal] {label}")
    for obj, act in _path_nodes(ex["path"]):
        kind, _reply = _node_state((obj, act), app.fleet, app.pairs)
        print(f"    {obj}.{act}: "
              + ("complete" if kind == "complete" else f"THIN ({kind})"))
    print("  thin on path: "
          + (", ".join(f"{o}.{a} ({k})" for o, a, k in thin) or "NONE"))
    more = app.emit()
    orders += more
    print(f"  [emit] {len(more)} work order(s) - battery/circuits/solar hold "
          f"every pair on the path, so a complete traversal demands nothing")

    print("\n--- trigger 3 (synthetic thin node): a miner-proposed edge "
          "through a box no wall holds ---")
    print("  [seed read] the solar wall DOES hold ('solar', 'inverter loss'), "
          "so nothing is hidden there;")
    print("             the genuinely thin node is ('inverter', 'wiring'): "
          "no wall in the fleet holds")
    inv_obj = any(o == "inverter" for o, _a in app.pairs)
    print(f"             that pair, and no wall even holds the object "
          f"'inverter' ({'YES' if inv_obj else 'NO'}). The edge is real "
          f"world truth (charging")
    print("             through an inverter round trip loses the "
          "conversion); the box it threads")
    print("             through does not exist yet - so it is checked, "
          "not faked.")
    g2 = relationships.WorldGraph(edges=relationships.EDGES + [
        (("battery", "charging"), ("inverter", "wiring"), "wastes",
         "charging through an inverter round trip delivers less than it drew"),
    ])
    ex2 = g2.explain("why does charging through the inverter wiring "
                     "lose power?")
    thin2, label2 = app.feed_traversal(ex2, app.fleet)
    print(f"  [traversal] {label2}")
    for obj, act in _path_nodes(ex2["path"]):
        kind, _reply = _node_state((obj, act), app.fleet, app.pairs)
        print(f"    {obj}.{act}: "
              + ("complete" if kind == "complete" else f"THIN ({kind})"))
    more = app.emit()
    orders += more
    for o in more:
        print(f"  {o['type']}: {o['object_candidate']} "
              f"(x{o['count']}, signposts: "
              f"'{' '.join(o['needed_signposts'])}') "
              f"- completely wall-less: one hit, like the ledger trigger")

    print("\n--- trigger 3 (near-miss): the same 3-hit window as refusals ---")
    held = ("git", "fetch") in app.pairs
    ask = app.fleet.ask_bm25("git fetch")
    print(f"  [fleet probe] ('git','fetch') pair held by a wall: "
          f"{'YES' if held else 'NO'} | its own ask: {ask}")
    print("                a hole in a held wall, not a missing box - three "
          "traversals to confirm")
    g3 = relationships.WorldGraph(edges=[
        (("git", "clone"), ("git", "fetch"), "precedes",
         "the objects are cloned before new ones are fetched"),
    ])
    ex3 = g3.explain("does a clone precede a fetch?")
    for i in (1, 2, 3):
        t3, _label3 = app.feed_traversal(ex3, app.fleet)
        ts = app.thin_status().get("git")
        print(f"  feed {i}: thin "
              + ", ".join(f"{o}.{a} ({k})" for o, a, k in t3)
              + (f" -> git {ts[0]}/{ts[1]} hits, noted not built" if ts
                 else " -> git 3/3 hits, threshold met"))
    more = app.emit()
    orders += more
    for o in more:
        print(f"  {o['type']}: {o['object_candidate']} "
              f"(x{o['count']}, signposts: "
              f"'{' '.join(o['needed_signposts'])}') "
              f"- near-miss confirmed by the 3-hit window")

    # -- trigger 4: miner opportunity ----------------------------------------
    print("\n--- trigger 4: miner opportunity (status only, never a work "
          "order) ---")
    line = app.feed_miner("godot-docs-4.7", 42)
    print(f"  [miner] {line}")
    before = sum(1 for _ in open(WORK_ORDER_PATH, encoding="utf-8"))
    more = app.emit()
    orders += more
    after = sum(1 for _ in open(WORK_ORDER_PATH, encoding="utf-8"))
    print(f"  [emit] {len(more)} work order(s); the ledger gained "
          f"{after - before} line(s) - an offer is not a demand")

    pending = app.status()
    print("\n--- status: pending candidates under threshold "
          "(noted, not built) ---")
    for w, c in pending.items():
        print(f"  {w}: {c} refusal(s) - needs {app.threshold} to build")
    print(f"  (drone, ladder, inverter, git emitted; nothing else pending)")

    print(f"\n=== work orders ledger: {WORK_ORDER_PATH} ===")
    with open(WORK_ORDER_PATH, encoding="utf-8") as f:
        lines = f.read().splitlines()
    for i, line in enumerate(lines, 1):
        print(f"  #{i} {line}")
    print(f"\n[verify] {len(lines)} work order line(s); "
          f"emission order = priority order (refusals, then ledger events, "
          f"then traversal pressure); the miner status never became a line; "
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
    assert not thin, "the complete solar path registers no thin node"
    assert any(o["type"] == "traversal_pressure"
               and o["object_candidate"] == "inverter" and o["count"] == 1
               for o in orders), \
        "the completely wall-less inverter node confirms on one hit"
    assert any(o["type"] == "traversal_pressure"
               and o["object_candidate"] == "git" and o["count"] == 3
               for o in orders), \
        "the near-miss git node confirms after the 3-hit window"
    assert len(lines) == 4, \
        "drone + ladder + inverter + git work orders, and no miner line"


if __name__ == "__main__":
    main()
