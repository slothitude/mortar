"""MORTAR relationships tier — the world model's edges.

WORLD_MODEL.md, fundamental 3: relationships carry validity conditions —
"first-class edges = edge + direction + condition". This file is the EDGE
layer only: a declarative relationship table over the fleet's phrase walls,
a queryable WorldGraph (edges_from / edges_to / traverse), and explain() —
question nouns in, ordered traversal out, plus the honesty field
conditions_unverified (Mortar cannot check physical state; it states which
conditions WOULD need to hold). Fragment assembly stays with the walls and
the stitcher; here each traversed patch's wall reply is fetched read-only
via fleet.ask_bm25 as the evidence text for that step.

Run:  python relationships.py    # demo: solar battery stops charging
"""
import re
from collections import defaultdict

import mortar

# ---------------------------------------------------------------------------
# The declarative edge table. A node is (wall_object, wall_action) — an
# address into the fleet's phrase walls. An edge is (src, dst, relation,
# condition): direction runs src -> dst, and the relation holds ONLY while
# the condition string is true of the physical world. No condition here is
# checkable from inside Mortar — every consumer must treat it as unverified.
# ---------------------------------------------------------------------------
EDGES = [
    (("solar", "panel output"), ("solar", "charge controller"), "generates",
     "daylight is on the panels and their output clears the controller's minimum"),
    (("solar", "cloud cover"), ("solar", "panel output"), "weakens",
     "the sky is overcast enough to cut the light below full sun"),
    (("solar", "charge controller"), ("battery", "charging"), "feeds",
     "the controller is powered and no protection circuit has cut the charge path"),
    (("solar", "charge controller"), ("solar", "appliance priority"), "supplies",
     "the appliance is connected to the controller ahead of the battery"),
    (("solar", "appliance priority"), ("battery", "charging"), "competes-with",
     "the controller feeds whatever is switched on first and charges the battery with what is left"),
    (("solar", "appliance priority"), ("circuit", "load"), "adds-branch-to",
     "the appliance joins the controller output as another parallel branch"),
    (("battery", "charging"), ("circuit", "load"), "supplies",
     "the load is connected in parallel with the battery"),
    (("battery", "appliance load"), ("battery", "charging"), "thins",
     "the appliance draws from the same supply while the cells are filling"),
    (("circuit", "parallel"), ("circuit", "load"), "divides",
     "each device sits on its own branch of the same source"),
    (("circuit", "load"), ("circuit", "overload"), "raises",
     "the total draw of all branches exceeds the supply rating"),
    (("circuit", "overload"), ("battery", "charging"), "cuts",
     "the total draw is above the supply rating and protection opens first"),
    (("battery", "charging"), ("battery", "disconnecting"), "trips",
     "the protection circuit sees the fault before the cells are stressed"),
    (("battery", "disconnecting"), ("battery", "charging"), "resets",
     "the fault has cleared and the cutout resets"),
    (("circuit", "short"), ("circuit", "fuse"), "blows",
     "the fault path has less resistance than the fuse rating"),
    (("circuit", "fuse"), ("circuit", "overload"), "guards",
     "the fuse is rated below what the wiring survives"),
]

# The words that point at each object box (WORLD_MODEL.md, step 2: different
# words point to the same box). Declarative, embedded — no wall reads needed.
NODE_WORDS = {
    ("solar", "panel output"):       {"solar", "panel", "panels", "output", "watts", "sun", "light", "daylight"},
    ("solar", "cloud cover"):        {"solar", "cloud", "clouds", "overcast", "sky", "weather", "grey"},
    ("solar", "charge controller"):  {"solar", "charge", "controller", "charging", "regulate", "manage"},
    ("solar", "appliance priority"): {"solar", "appliance", "load", "priority", "connect", "switch", "first", "ahead"},
    ("battery", "charging"):         {"battery", "charging", "charge", "current", "fill", "recharge", "cells"},
    ("battery", "appliance load"):   {"battery", "appliance", "load", "draw", "compete", "share", "same"},
    ("battery", "disconnecting"):    {"battery", "protection", "cutout", "stop", "disconnect", "trip", "cut", "fault"},
    ("circuit", "load"):             {"circuit", "load", "device", "appliance", "share", "branch", "join", "connect", "supply", "split"},
    ("circuit", "overload"):         {"circuit", "overload", "trip", "rating", "breaker", "excess", "protection", "stop", "draw", "total"},
    ("circuit", "parallel"):         {"circuit", "parallel", "branch", "source", "side", "share"},
    ("circuit", "fuse"):             {"circuit", "fuse", "blow", "blown", "melt", "protection", "link"},
    ("circuit", "short"):            {"circuit", "short", "fault", "bare", "wire", "resistance"},
}

QUESTION_WORDS = {
    "why", "does", "did", "when", "where", "which", "who", "can", "will",
    "would", "should", "shall", "could", "may", "might", "must", "another",
    "other", "also", "then", "there", "that", "this", "these", "those",
    "because", "while", "just", "even", "still", "happens", "happen",
    "cause", "causes", "causing",
}
STOP = set(mortar.STOPWORDS) | QUESTION_WORDS


def _tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def _stem(w):
    return w.rstrip("s")


def _hit(word, vocab):
    """Loose word match: equal stems or shared 4-char head (charge/charging)."""
    w = _stem(word)
    for x in vocab:
        x = _stem(x)
        if w == x or (len(w) > 3 and len(x) > 3 and w[:4] == x[:4]):
            return True
    return False


def _n(node):
    return f"{node[0]}.{node[1]}"


def nodes_of(path):
    return [path[0].src] + [e.dst for e in path]


class Edge:
    __slots__ = ("src", "dst", "rel", "condition")

    def __init__(self, src, dst, rel, condition):
        self.src, self.dst, self.rel, self.condition = src, dst, rel, condition

    def __repr__(self):
        return f"{_n(self.src)} -{self.rel}-> {_n(self.dst)}"


class WorldGraph:
    """The glue between boxes: edges + direction + validity condition."""

    def __init__(self, edges=EDGES, node_words=NODE_WORDS):
        self.edges = [Edge(*e) for e in edges]
        self.node_words = {n: set(v) for n, v in node_words.items()}
        self._fwd = defaultdict(list)
        self._bwd = defaultdict(list)
        for e in self.edges:
            self._fwd[e.src].append(e)
            self._bwd[e.dst].append(e)

    def nodes(self):
        return sorted(set(self.node_words) | {e.src for e in self.edges} | {e.dst for e in self.edges}, key=_n)

    def _words(self, node):
        return self.node_words.get(node, set(_tokens(_n(node))))

    # -- object-level queries ------------------------------------------------
    def _pat_hit(self, node, pattern):
        p = pattern.lower()
        if p in _n(node).lower():
            return True
        if "." in p:  # dotted patterns match per token, no cross-box fuzz
            toks = p.replace(".", " ").split()
            return all(
                _hit(t, self._words(node)) or _hit(t, set(_tokens(_n(node))))
                for t in toks
            )
        return _hit(p, self._words(node))

    def edges_from(self, obj_pattern):
        return [e for e in self.edges if self._pat_hit(e.src, obj_pattern)]

    def edges_to(self, obj_pattern):
        return [e for e in self.edges if self._pat_hit(e.dst, obj_pattern)]

    # -- traversal -----------------------------------------------------------
    def traverse(self, start, goal, max_depth=3):
        """All simple forward paths start -> goal of at most max_depth edges.
        Each path carries its edges' validity conditions with it."""
        out = []

        def walk(node, path, seen):
            if path and node == goal:
                out.append(list(path))
                return
            if len(path) >= max_depth:
                return
            for e in self._fwd.get(node, ()):
                if e.dst in seen:
                    continue
                path.append(e)
                seen.add(e.dst)
                walk(e.dst, path, seen)
                path.pop()
                seen.discard(e.dst)

        if start == goal:
            return []
        walk(start, [], {start})
        return out

    # -- question -> traversal ----------------------------------------------
    def match_nodes(self, words):
        scored = [(self.node_matches(n, words), n) for n in self.nodes()]
        return sorted((x for x in scored if x[0] > 0), key=lambda t: (-t[0], _n(t[1])))

    def node_matches(self, node, words):
        vocab = self._words(node)
        return sum(1 for w in words if _hit(w, vocab))

    def explain(self, question, max_depth=5):
        """Find the connected edge-path whose objects match the question's
        nouns. Ranking: noun coverage first, then how many distinct walls the
        chain threads (the question spans boxes, so a multi-wall causal chain
        beats a shortcut inside one), then total noun hits."""
        nouns = [w for w in _tokens(question) if len(w) > 2 and w not in STOP]
        matched = self.match_nodes(nouns)
        out = {
            "question": question, "nouns": nouns, "matched": matched,
            "path": [], "runner_up": None, "steps": [], "conditions": [],
            "conditions_unverified": [], "walls": [], "note": "",
        }
        if not matched:
            out["note"] = ("honest silence: no wall patch matches those nouns; "
                           "no relationship is claimed.")
            return out
        cand = []
        nodes = {n for _, n in matched}
        for a in nodes:
            for b in nodes:
                if a != b:
                    cand.extend(self.traverse(a, b, max_depth))

        def score(path):
            covered, walls, total = set(), set(), 0
            for nd in nodes_of(path):
                walls.add(nd[0])
                covered |= {w for w in nouns if _hit(w, self._words(nd))}
                total += self.node_matches(nd, nouns)
            return (len(covered), len(walls), total)

        cand.sort(key=score, reverse=True)
        if not cand:
            out["note"] = ("honest silence: the matching boxes are not connected "
                           f"within {max_depth} edges yet.")
            return out
        best = cand[0]
        bnodes = nodes_of(best)
        out.update(
            path=best,
            runner_up=cand[1] if len(cand) > 1 else None,
            steps=[repr(e) for e in best],
            conditions=[e.condition for e in best],
            # honesty field: Mortar cannot check physical state, so every
            # condition on the path is listed as something that WOULD need
            # to hold. None of them is verified here.
            conditions_unverified=[e.condition for e in best],
            walls=sorted({nd[0] for nd in bnodes}),
            nouns_covered=sorted({w for nd in bnodes
                                  for w in nouns if _hit(w, self._words(nd))}),
        )
        return out

    def validate_against_fleet(self, fleet):
        known = set()
        for ag in fleet.agents:
            known |= ag.pairs
        return [n for n in self.nodes() if n not in known]


# ---------------------------------------------------------------------------
# Wall evidence per traversed object — read-only fleet use. The wall reply is
# the EVIDENCE text for a step; the edge structure itself is GRAPH, and the
# conditions are UNVERIFIED. The three never blur.
# ---------------------------------------------------------------------------
def wall_evidence(fleet, node):
    obj, act = node
    reply = fleet.ask_bm25(f"{obj} {act}")
    if reply.startswith("[no wall"):
        for ag in fleet.agents:
            if (obj, act) in ag.pairs:
                return "[wall direct] " + (mortar.stitch(ag.wall(), obj, act) or "[empty patch]")
    return reply


def _strip_tag(reply):
    return re.sub(r"^\[[^\]]*\]\s*", "", reply)


def main():
    fleet = mortar.Fleet()  # read-only: walls already live on disk
    g = WorldGraph()

    missing = g.validate_against_fleet(fleet)
    print("=== MORTAR relationships — the edge layer ===")
    print(f"[graph] {len(g.edges)} edges over {len(g.nodes())} wall patches"
          f" | edges_from('solar')={len(g.edges_from('solar'))}"
          f" | edges_to('battery.charging')={len(g.edges_to('battery.charging'))}"
          f" | wall resolution: {'OK' if not missing else 'MISSING ' + str(missing)}")

    ex = g.explain(mortar_question := "why does my solar battery stop charging "
                                      "when I connect another appliance?")
    print(f"\nquestion: {ex['question']}")
    print(f"[explain] content nouns: {' '.join(ex['nouns'])}")
    print("[explain] wall patches matched: "
          + ", ".join(f"{_n(n)}({s})" for s, n in ex["matched"]))
    if ex["note"]:
        print(f"[explain] {ex['note']}")
        return
    print(f"[explain] traversal chosen — covers walls: {', '.join(ex['walls'])}"
          f" | nouns covered: {' '.join(ex['nouns_covered'])}")

    print("\n--- traversal, step by step ---")
    ev = []
    src = ex["path"][0].src
    r = wall_evidence(fleet, src)
    ev.append((src, r))
    print(f"  start  [{_n(src)}]")
    print(f"    [wall] {r}")
    for e in ex["path"]:
        print(f"  [graph] {e.src[0]}.{e.src[1]} -{e.rel}-> {e.dst[0]}.{e.dst[1]}")
        print(f"          valid when: {e.condition}")
        r = wall_evidence(fleet, e.dst)
        ev.append((e.dst, r))
        print(f"    [wall] {r}")

    print("\n--- composed statement ---")
    chain = _n(ex["path"][0].src) + "".join(
        f" -{e.rel}-> {_n(e.dst)}" for e in ex["path"])
    print(f"  [graph]      {chain}")
    print("  [wall]       " + " ".join(_strip_tag(r) for _, r in ev))
    n = len(ex["conditions_unverified"])
    print(f"  [unverified] Mortar cannot check the physical state - the chain"
          f" holds only while all {n} of these are true (0 verified):")
    for i, c in enumerate(ex["conditions_unverified"], 1):
        print(f"    {i}. {c}")
    if ex["runner_up"]:
        print("  [graph.alt]  next-best ranked path also consistent: "
              + " ".join(repr(e) for e in ex["runner_up"]))

    ok_walls = {"solar", "circuit", "battery"} <= set(ex["walls"])
    ok_honest = bool(ex["conditions_unverified"]) and \
        len(ex["conditions_unverified"]) == len(ex["path"])
    print(f"\n[verify] traversal covers solar+circuits+battery: "
          f"{'OK' if ok_walls else 'FAIL'}")
    print(f"[verify] honesty lists {n} unverified conditions "
          f"(one per edge): {'OK' if ok_honest else 'FAIL'}")


if __name__ == "__main__":
    main()
