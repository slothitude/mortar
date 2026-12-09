"""MORTAR — the wall engine. Domain-agnostic.

A mortar-agent = one wall (agents/<domain>.seed.json -> agents/<domain>.sqlite)
+ a data-driven decider + the shared stitcher. Asks route across the fleet:
full (object, action) hit wins; object-only hit answers closed-world.

Patch schema: {"object", "object_keywords", "action", "action_keywords",
"signposts", provenance?} — provenance is optional {"source", "confidence"}
(per patch, or seed-level and inherited); a patch without it loads as
{"source": "unknown", "confidence": "unknown"} (see provenance_for).

Run:
  python mortar.py                # build walls + fleet demo
  python mortar.py ask "text"     # one routed ask
  python mortar.py rebuild        # rebuild all walls from seeds
"""
import glob
import json
import os
import random
import sqlite3
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
AGENTS_DIR = os.path.join(HERE, "agents")

CONNECT_JOIN = " — "
CLAUSE_JOIN = "; "
FINAL = "."

# Empirical floor (12-08 scorecard + 15-config sweep): -2.2 recovers all 3
# recall misses with zero new failures (bench 98.5%); gate stays 0.75.
# The mower hallucination is constants-proof (hybrid rank branch) — M3 tier.
BM25_FLOOR = -2.2


# ---------------------------------------------------------------------------
# Signpost provenance — the roadmap item "every signpost carries its source
# and confidence, so 'stored' and 'true' stay distinct". A patch MAY carry
#   {"provenance": {"source": ..., "confidence": "teacher"|"mined"|"curated"}}
# Legacy shapes normalize into the same two fields: the teacher's
# "taught_by": "qwen4" -> teacher, miner seeds' "mined_by": "<miner>" -> mined.
# The fallback is unknown/unknown: a patch without provenance never crashes a
# load and never changes answer behavior.
PROVENANCE_UNKNOWN = {"source": "unknown", "confidence": "unknown"}


def normalize_provenance(prov):
    """Coerce a provenance-ish value into {"source", "confidence"}. Anything
    unreadable (None, wrong type, missing keys) degrades field-wise to
    "unknown" — loading stays total."""
    out = dict(PROVENANCE_UNKNOWN)
    if isinstance(prov, dict):
        src = prov.get("source")
        conf = prov.get("confidence")
        if isinstance(src, str) and src.strip():
            out["source"] = src.strip()
        if isinstance(conf, str) and conf.strip():
            out["confidence"] = conf.strip()
    return out


def provenance_for(patch, seed=None):
    """Resolve one patch's provenance. Explicit per-patch provenance wins;
    then seed-level provenance (inherited by every patch in that seed); then
    the legacy markers: taught_by -> teacher, mined_by -> mined. Everything
    else lands on unknown/unknown."""
    if isinstance(patch, dict) and patch.get("provenance") is not None:
        return normalize_provenance(patch["provenance"])
    if isinstance(seed, dict) and seed.get("provenance") is not None:
        return normalize_provenance(seed["provenance"])
    taught = patch.get("taught_by") if isinstance(patch, dict) else None
    if not taught and isinstance(seed, dict):
        taught = seed.get("taught_by")
    if taught:
        return {"source": str(taught), "confidence": "teacher"}
    if isinstance(seed, dict) and seed.get("mined_by"):
        return {"source": str(seed["mined_by"]), "confidence": "mined"}
    return dict(PROVENANCE_UNKNOWN)


# ---------------------------------------------------------------------------
# Wall build — seed JSON -> per-agent SQLite. Keyed reads only; mmap lets the
# OS page cache hold the hot signposts (the engram-on-SSD trick).
# ---------------------------------------------------------------------------
def build_agent_wall(seed_path):
    with open(seed_path, encoding="utf-8") as f:
        seed = json.load(f)
    wall_path = os.path.splitext(seed_path)[0] + ".sqlite"
    if os.path.exists(wall_path):
        os.remove(wall_path)
    con = sqlite3.connect(wall_path)
    con.execute("PRAGMA journal_mode=OFF")
    con.execute(
        "CREATE TABLE signposts (object TEXT, action TEXT, phrase TEXT, order_idx INT)"
    )
    con.executemany(
        "INSERT INTO signposts VALUES (?, ?, ?, ?)",
        (
            (p["object"], p["action"], phrase, i)
            for p in seed["patches"]
            for i, phrase in enumerate(p["signposts"])
        ),
    )
    # BM25 lane — one FTS doc per patch: object, action, keywords, signposts.
    con.execute("CREATE VIRTUAL TABLE ft USING fts5(doc, object UNINDEXED, action UNINDEXED)")
    con.executemany(
        "INSERT INTO ft (doc, object, action) VALUES (?, ?, ?)",
        (
            (
                " ".join(
                    [p["object"], p["action"]]
                    + p.get("object_keywords", [])
                    + p.get("action_keywords", [])
                    + p["signposts"]
                ),
                p["object"],
                p["action"],
            )
            for p in seed["patches"]
        ),
    )
    # image lane (owner: "mortar first aid with images") — optional per-patch
    # figure refs, keyed like the signposts so a winner can carry its pictures.
    con.execute(
        "CREATE TABLE patch_images (object TEXT, action TEXT, img TEXT, order_idx INT)"
    )
    con.executemany(
        "INSERT INTO patch_images VALUES (?, ?, ?, ?)",
        (
            (p["object"], p["action"], img, i)
            for p in seed["patches"]
            for i, img in enumerate(p.get("images", []))
        ),
    )
    con.commit()
    con.close()
    return wall_path, len(seed["patches"])


def open_wall(wall_path):
    con = sqlite3.connect(wall_path)
    con.execute("PRAGMA mmap_size=268435456")
    return con


STOPWORDS = {"the", "is", "are", "needs", "due", "some", "for", "with", "and",
             "soon", "my", "has", "been", "again", "all", "off", "out", "it",
             "on", "in", "of", "a", "an", "how", "do", "i", "what"}
COVERAGE_GATE = 0.75  # M2 upgrade 12-08: 96.7% balanced vs rank floor's 50%
                      # (true lookups 1.00/0.75, nonexistent 0.50)


def bm25_search(con, text):
    """Pure-retrieval decider: BM25 ranks, term coverage gates.

    Returns (object, action, rank, coverage) or None.
    """
    words = [w for w in text.lower().replace("'", "").split() if w.isalnum()]
    terms = [w for w in words if len(w) > 1]
    content = [w for w in words if len(w) > 2 and w not in STOPWORDS]
    if not terms:
        return None
    q = " OR ".join(f'"{t}"' for t in terms)
    row = con.execute(
        "SELECT object, action, bm25(ft), doc FROM ft WHERE ft MATCH ? ORDER BY rank LIMIT 1",
        (q,),
    ).fetchone()
    if not row:
        return None
    obj, act, rank, doc = row
    doc_words = set(doc.lower().split())
    if content:
        hits = 0
        for w in content:
            forms = {w, w.rstrip("s"), w[:4]}
            if doc_words & forms:
                hits += 1
        coverage = hits / len(content)
    else:
        coverage = 1.0
    return (obj, act, rank, coverage)


# ---------------------------------------------------------------------------
# MortarAgent — decider is DATA (keyword maps straight from the seed, the
# tev1-shaped seam: closed enums in, verified slots out, honest miss).
# ---------------------------------------------------------------------------
class MortarAgent:
    def __init__(self, seed_path):
        with open(seed_path, encoding="utf-8") as f:
            self.seed = json.load(f)
        self.domain = self.seed["domain"]
        self._local = threading.local()  # per-thread wall handles (M5 chains)
        self.object_keywords = {}
        self.action_keywords = {}
        self.pairs = set()
        for p in self.seed["patches"]:
            self.object_keywords.setdefault(p["object"], []).extend(p["object_keywords"])
            self.action_keywords.setdefault(p["action"], []).extend(p["action_keywords"])
            self.pairs.add((p["object"], p["action"]))
        self.wall_path = os.path.splitext(seed_path)[0] + ".sqlite"
        # Provenance per wall entry: every signpost knows where it came from.
        # First patch wins for a repeated (object, action) — stitch reads its
        # clauses first, so the provenance matches the first clause heard.
        self.prov = {}
        for p in self.seed["patches"]:
            key = (p["object"], p["action"])
            if key not in self.prov:
                self.prov[key] = provenance_for(p, self.seed)

    def provenance(self, obj, act):
        """{"source", "confidence"} for one wall entry; unknown/unknown when
        this (object, action) is not a seeded patch (or the wall predates the
        schema) — provenance is never invented."""
        return self.prov.get((obj, act), dict(PROVENANCE_UNKNOWN))

    def wall_images(self, obj, act):
        """The patch's figure files in seed order, [] when the patch has no
        images (or the wall predates the image lane) — logical names the
        caller maps to served assets; never invented, never crashes on an
        old wall (every wall built before 12-10 has no patch_images table)."""
        con = self.wall()
        try:
            rows = con.execute(
                "SELECT img FROM patch_images WHERE object=? AND action=? ORDER BY order_idx",
                (obj, act),
            ).fetchall()
        except sqlite3.OperationalError:
            return []                    # wall predates the image lane
        return [f"{self.domain}/{r[0]}" for r in rows]

    def wall(self):
        con = getattr(self._local, "con", None)
        if con is None:
            con = open_wall(self.wall_path)
            self._local.con = con
        return con

    def best_object(self, t):
        obj, best = None, 0
        for o, kws in self.object_keywords.items():
            n = sum(1 for k in kws if k in t)
            if n > best:
                obj, best = o, n
        return obj, best

    def best_action(self, t):
        act, best = None, 0
        for a, kws in self.action_keywords.items():
            n = sum(1 for k in kws if k in t)
            if n > best:
                act, best = a, n
        return act, best

    def decide(self, text):
        """tev1-shaped seam: (object, action) | ('nowall', obj) | None."""
        t = text.lower()
        obj, oscore = self.best_object(t)
        if obj is None:
            return None
        act, _ = self.best_action(t)
        if act is None:
            return None  # no action signal — let another agent try
        if (obj, act) not in self.pairs:
            return ("nowall", obj)
        return (obj, act)


# ---------------------------------------------------------------------------
# Stitcher — shared by every agent: read signposts in wall order, join clauses.
# ---------------------------------------------------------------------------
def stitch(con, obj, act):
    rows = con.execute(
        "SELECT phrase FROM signposts WHERE object=? AND action=? ORDER BY order_idx",
        (obj, act),
    ).fetchall()
    if not rows:
        return None
    phrases = [r[0] for r in rows]
    sentence = phrases[0][0].upper() + phrases[0][1:]
    if len(phrases) > 2:
        sentence += CONNECT_JOIN + CLAUSE_JOIN.join(phrases[1:-1])
    if len(phrases) > 1:
        sentence += CLAUSE_JOIN + phrases[-1]
    return sentence + FINAL


# ---------------------------------------------------------------------------
# The fleet — one mortar-agent per seed file. Asks route: full hit wins
# (best-scoring agent takes it); object-only hit = closed-world answer.
# ---------------------------------------------------------------------------
class Fleet:
    def __init__(self):
        self.agents = []
        for seed_path in sorted(glob.glob(os.path.join(AGENTS_DIR, "*.seed.json"))):
            if not os.path.exists(os.path.splitext(seed_path)[0] + ".sqlite"):
                wall, n = build_agent_wall(seed_path)
                print(f"[wall built] {os.path.basename(wall)} ({n} patches)")
            self.agents.append(MortarAgent(seed_path))

    def rebuild(self):
        for seed_path in glob.glob(os.path.join(AGENTS_DIR, "*.seed.json")):
            wall, n = build_agent_wall(seed_path)
            print(f"[wall built] {os.path.basename(wall)} ({n} patches)")
        self.agents = [MortarAgent(p) for p in sorted(glob.glob(os.path.join(AGENTS_DIR, "*.seed.json")))]

    def ask(self, text):
        t = text.lower()
        # Object-first routing: the agent whose wall knows the object owns the
        # ask, whatever its action vocabulary — no cross-domain theft.
        owners = []
        for ag in self.agents:
            obj, oscore = ag.best_object(t)
            if obj is not None:
                act, ascore = ag.best_action(t)
                owners.append((oscore, ascore, ag, obj, act))
        if not owners:
            return "[no wall] No mortar-agent holds signposts for that yet."
        owners.sort(key=lambda x: (x[0], x[1]), reverse=True)
        _, _, ag, obj, act = owners[0]
        if act and (obj, act) in ag.pairs:
            return f"[{ag.domain}] " + (stitch(ag.wall(), obj, act) or "[empty patch]")
        return (
            f"[{ag.domain}·closed world] The wall for '{obj}' has no "
            f"'{act}' signs." if act else
            f"[{ag.domain}·closed world] The wall for '{obj}' has no matching action signs."
        )

    def size(self):
        return len(self.agents)

    def ask_bm25(self, text, images_out=None):
        """Pure-retrieval route: BM25 ranks, coverage gates per agent, then the
        V5 object-anchor: a candidate is only trusted if a query content word
        anchors its OBJECT region. Kills cross-domain lookups whose rank and
        coverage pass but whose object the ask never mentions (the constants-
        proof mower hallucination — gate_prototype.py V5, bench 100%)."""
        import re
        words = re.findall(r"[a-z0-9]+", text.lower())
        content = [w for w in words if len(w) > 2 and w not in STOPWORDS]
        cands = []
        for ag in self.agents:
            r = bm25_search(ag.wall(), text)
            if r:
                cands.append((r[2], ag, r[0], r[1], r[3]))

        def anchored(c):
            _, ag, obj, act, _cov = c
            region = {k.lower() for k in ag.object_keywords.get(obj, []) if not (act and act in k.lower())}
            region.update(obj.lower().split())
            return any(
                {w, w.rstrip("s"), w[:4]} & region for w in content
            )

        passing = [
            c for c in cands
            if anchored(c)
            and (c[4] >= COVERAGE_GATE or (c[0] <= BM25_FLOOR and c[4] >= 0.5))
        ]
        if passing:
            # Coverage-first governance: query-relative coverage is comparable
            # across walls of different sizes; rank is not (big walls shadow
            # small ones). Coverage wins, rank breaks ties.
            rank, ag, obj, act, _cov = max(passing, key=lambda c: (c[4], -c[0]))
            if images_out is not None:
                # the winner's figures ride out-of-band (domain-prefixed
                # logical paths); the reply string keeps its wire shape
                images_out.extend(ag.wall_images(obj, act))
            return (
                f"[{ag.domain}·bm25 {rank:.2f}] "
                + (stitch(ag.wall(), obj, act) or "[empty patch]")
            )
        return "[no wall·bm25] Retrieval found no signposts for that yet."


def main():
    fleet = Fleet()
    if "rebuild" in sys.argv:
        fleet.rebuild()
        print(f"[fleet rebuilt] {fleet.size()} mortar-agents")
        return
    if "ask" in sys.argv:
        i = sys.argv.index("ask")
        print(fleet.ask(" ".join(sys.argv[i + 1:])))
        return
    if "bm25" in sys.argv:
        i = sys.argv.index("bm25")
        rest = sys.argv[i + 1:]
        if rest:
            print(fleet.ask_bm25(" ".join(rest)))
            return
        asks = [
            "the cat is hungry",
            "the pan is all burnt and sticky",
            "the tent pegs keep pulling out",
            "the mower won't start",
            "guitar is out of tune again",
            "the sleeping bag smells damp",
            "my drone needs a new battery",
            "tea tastes bad from the cuppa maker",
            "I think the wheels on my bike wobble",
        ]
        print("\n=== scorecard: keyword decider vs pure BM25 (untrained) ===\n")
        for a in asks:
            kw = fleet.ask(a)
            bm = fleet.ask_bm25(a)
            print(f"ask:     {a}")
            print(f"keyword: {kw}")
            print(f"bm25:    {bm}\n")
        return

    print(f"\n=== MORTAR fleet — {fleet.size()} mortar-agents ===\n")
    asks = [
        "the cat is hungry",
        "the pan is all burnt and sticky",
        "the tent pegs keep pulling out",
        "the mower won't start",
        "guitar is out of tune again",
        "the sleeping bag smells damp",
        "my drone needs a new battery",   # unknown to the whole fleet
    ]
    for a in asks:
        print(f"ask:    {a}")
        print(f"mortar: {fleet.ask(a)}\n")

    # Fleet bench — keyed reads with hot-set skew across every agent wall.
    all_pairs = []
    for ag in fleet.agents:
        all_pairs.extend((ag, p) for p in ag.pairs)
    hot = all_pairs[:3]
    t0 = time.perf_counter()
    n = 20000
    for _ in range(n):
        ag, (o, a) = random.choices(all_pairs, weights=[9 if p in hot else 1 for p in all_pairs])[0]
        ag.wall().execute("SELECT phrase FROM signposts WHERE object=? AND action=?", (o, a)).fetchall()
    dt = time.perf_counter() - t0
    print(f"[fleet bench] {n} keyed reads over {fleet.size()} walls in {dt*1000:.0f} ms -> {dt/n*1e6:.1f} us/read")


if __name__ == "__main__":
    main()
