"""Structural-gate prototype for MORTAR (read-only experiment, 12-08).

Question: the 15-config constants sweep proved NO threshold closes the mower
hallucination ("the mower will not start" -> gate-passing candidates across
git/pylib). Can a STRUCTURAL gate close it without paying recall?

Method: mortar.py / bench.py imported READ-ONLY; suite = bench.CASES; one
fleet build via bench.load_fleet(). Because mortar.bm25_search returns top-1
only, this file has its own candidate gatherer: per agent, the engine's exact
FTS query (same termisation, same bm25 ordering) at LIMIT K=3, with coverage
computed by the engine's own formula (doc_words forms {w, w.rstrip('s'), w[:4]}).

Baseline must reproduce today's engine gate exactly (per-agent top-1,
accept if coverage >= 0.75 OR (rank <= BM25_FLOOR(-2.2) AND coverage >= 0.5),
winner = max(coverage, -rank)) -- a parity check against fleet.ask_bm25 runs.

Variants (each replaces accept/choice only; nothing else changes):
  BASE  today's engine gate (top-1 gather). Must reproduce fleet.ask_bm25
        verdicts exactly (parity check runs first).
  V1    rank-branch requires coverage >= 0.75 too -- i.e. drop the 0.5 hybrid
        minimum entirely; accept iff coverage >= COVERAGE_GATE.
  V2    ACTION-FIT: the candidate's action word(s), stem-matched with the
        engine's own forms, must appear in the query text.
  V3    TOP-K RERANK: per agent take top-3 by rank, pick the agent's
        candidate by (coverage, -rank) instead of raw rank, THEN apply the
        BASE gate. Winner selection unchanged.
  V4    V1 + V3: rerank, then accept iff coverage >= COVERAGE_GATE.
  V5    OBJECT-ANCHOR (invented): accept iff BASE gate AND some query
        content word stem-matches the candidate's OBJECT REGION -- the
        whitespace tokens of the patch object field (always evidence, even
        when the mined action phrase repeats it: "kneading dough") plus its
        object_keywords MINUS any keyword that duplicates the action word
        (the miner files the action inside object_keywords on some patches,
        e.g. git-clean-start ok: ['git-clean','files','start'] -- verb
        evidence is never object evidence). The anchor reads a
        punctuation-stripped tokenisation of the query, because the engine's
        isalnum filter erases punctuation-attached words entirely ("cat,"
        is dropped, deleting the very noun that anchors the domain).
        Rationale: every gate-passing candidate on the mower ask matches the
        verb "start" plus boilerplate "will"/"not" while the domain noun
        "mower" matches nothing -- a real ask names its object; the
        "start"-action walls do not.
  V6    V5 + V3: object-anchor gate on the coverage-reranked top-3.

Output: per-variant route/honest/overall, the 4 known-bug cases' status per
variant, regressions vs BASE, and the winner. ASCII-only output (Windows
console).

Run:  python gate_prototype.py
"""
import contextlib
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mortar  # noqa: E402  (read-only engine import)
import bench   # noqa: E402  (read-only suite import)

K = 3

BUG_CASES = [
    "I stepped on a splinter",            # recall miss, want firstaid
    "pitch the tent before it gets dark",  # recall miss, want campsite
    "the toaster is smoking",              # recall miss, want kitchen
    "the mower will not start",            # hallucination, want no wall
]
RECALL = BUG_CASES[:3]
MOWER = BUG_CASES[3]

DOM_RE = re.compile(r"\[([^·\]]+)")


def forms(w):
    """The engine's own stem convention (bm25_search coverage)."""
    return {w, w.rstrip("s"), w[:4]}


def stem_hit(word_set, target):
    """True if any form of target appears in word_set (same convention)."""
    return bool(forms(target) & word_set)


# ---------------------------------------------------------------------------
# Object regions -- per (domain, object, action), from the seeds.
# ---------------------------------------------------------------------------
def build_regions(fleet):
    regions = {}
    for ag in fleet.agents:
        for p in ag.seed["patches"]:
            # The object FIELD is always object evidence -- even when the
            # mined action phrase repeats it ("kneading dough", "discharge
            # capacitor"), the query naming that word is a real anchor.
            field = set(p["object"].lower().split())
            # Object-keyword words that ARE the action word are verb
            # evidence, never object evidence (the miner files the action
            # inside object_keywords on some patches) -- drop those.
            action_stems = set()
            for tok in p["action"].lower().split():
                action_stems.update(forms(tok))
            kw = set()
            for k in p.get("object_keywords", []):
                kw.update(k.lower().split())
            kw = {w for w in kw if not (forms(w) & action_stems)}
            regions[(ag.domain, p["object"], p["action"])] = frozenset(field | kw)
    return regions


REGIONS = None  # built once in main()


def gather(fleet, text):
    words = [w for w in text.lower().replace("'", "").split() if w.isalnum()]
    terms = [w for w in words if len(w) > 1]
    content = [w for w in words if len(w) > 2 and w not in mortar.STOPWORDS]
    # Anchor words: punctuation-stripped tokenisation. The engine's isalnum
    # filter erases punctuation-attached words entirely ("cat," -> dropped),
    # so a comma can delete the very noun that anchors the domain. The gate
    # coverage keeps the engine's convention; only the anchor reads this.
    acontent = [w for w in re.findall(r"[a-z0-9]+", text.lower())
                if len(w) > 2 and w not in mortar.STOPWORDS]
    if not terms:
        return content, acontent, []
    q = " OR ".join(f'"{t}"' for t in terms)
    cands = []
    for ag in fleet.agents:
        rows = ag.wall().execute(
            "SELECT object, action, bm25(ft), doc FROM ft "
            "WHERE ft MATCH ? ORDER BY rank LIMIT ?", (q, K),
        ).fetchall()
        for obj, act, rank, doc in rows:
            doc_words = set(doc.lower().split())
            if content:
                hits = 0
                for w in content:
                    if doc_words & forms(w):
                        hits += 1
                cov = hits / len(content)
            else:
                cov = 1.0
            cands.append({
                "domain": ag.domain, "obj": obj, "act": act,
                "rank": rank, "cov": cov,
            })
    return content, acontent, cands


# ---------------------------------------------------------------------------
# Gates and selection rules. Each variant sees the top-K candidate list and
# returns the chosen candidate (dict) or None (= no wall).
# ---------------------------------------------------------------------------
def base_gate(c):
    return c["cov"] >= mortar.COVERAGE_GATE or (
        c["rank"] <= mortar.BM25_FLOOR and c["cov"] >= 0.5
    )


def v1_gate(c):
    return c["cov"] >= mortar.COVERAGE_GATE


def action_fit(content, c):
    """V2: the action word(s) (stemmed) must appear in the query text."""
    if not content:
        return False
    for tok in c["act"].lower().split():
        if stem_hit(set(content), tok):
            return True
    return False


def object_anchor(acontent, c):
    """V5: some query content word stem-matches the patch's object region."""
    if not acontent:
        return False
    region = REGIONS[(c["domain"], c["obj"], c["act"])]
    return any(stem_hit(region, w) for w in acontent)


def per_agent_best(cands):
    """Rerank inside each agent by (coverage, -rank); keep one per agent."""
    best = {}
    order = []
    for c in cands:
        key = c["domain"]
        if key not in best:
            best[key] = c
            order.append(key)
        else:
            cur = best[key]
            if (c["cov"], -c["rank"]) > (cur["cov"], -cur["rank"]):
                best[key] = c
    return [best[k] for k in order]


def choose(cands, gate, rerank=False):
    if rerank:
        cands = per_agent_best(cands)
    passing = [c for c in cands if gate(c)]
    if not passing:
        return None
    return max(passing, key=lambda c: (c["cov"], -c["rank"]))


VARIANTS = [
    ("BASE", False),
    ("V1  cov-only (drop 0.5 hybrid)", False),
    ("V2  action-fit", False),
    ("V3  top-K rerank", True),
    ("V4  V1+V3 rerank+cov-only", True),
    ("V5  object-anchor", False),
    ("V6  V5+V3 anchor on rerank", True),
]


def run_variant(fleet, gathers, name):
    rerank = dict(VARIANTS)[name]
    results = {}
    for text, (content, acontent, cands) in gathers.items():
        if name == "V2  action-fit":
            gate = lambda c: base_gate(c) and action_fit(content, c)
        elif name == "V5  object-anchor":
            gate = lambda c: base_gate(c) and object_anchor(acontent, c)
        elif name == "V6  V5+V3 anchor on rerank":
            gate = lambda c: base_gate(c) and object_anchor(acontent, c)
        elif name == "V1  cov-only (drop 0.5 hybrid)" or name == "V4  V1+V3 rerank+cov-only":
            gate = v1_gate
        else:
            gate = base_gate
        pick = choose(cands, gate, rerank=rerank)
        results[text] = pick["domain"] if pick else "no wall"
    return results


def score(results):
    route_n = route_p = honest_n = honest_p = 0
    failed = []
    for case in bench.CASES:
        got = results[case["text"]]
        kind = case["kind"]
        ok = (got == case["expect"]) if kind == "route" else (got == "no wall")
        if kind == "route":
            route_n += 1
            route_p += 1 if ok else 0
        else:
            honest_n += 1
            honest_p += 1 if ok else 0
        if not ok:
            failed.append((case["text"], case.get("expect", "no wall"), got))
    rp = 100.0 * route_p / route_n if route_n else 0.0
    hp = 100.0 * honest_p / honest_n if honest_n else 0.0
    op = 100.0 * (route_p + honest_p) / (route_n + honest_n)
    return rp, hp, op, failed


def main():
    global REGIONS
    fleet, _ = bench.load_fleet()
    REGIONS = build_regions(fleet)
    domains = sorted({ag.domain for ag in fleet.agents})
    print(f"=== MORTAR structural-gate prototype ({len(bench.CASES)} cases, "
          f"fleet {fleet.size()} agents: {', '.join(domains)}, top-{K} gather) ===")
    print(f"engine constants: COVERAGE_GATE={mortar.COVERAGE_GATE} "
          f"BM25_FLOOR={mortar.BM25_FLOOR}\n")

    # Gather once per case, reuse for every variant.
    gathers = {}
    for case in bench.CASES:
        gathers[case["text"]] = gather(fleet, case["text"])

    # Parity: BASE must reproduce the engine's own ask_bm25 verdicts.
    parity_bad = []
    for case in bench.CASES:
        engine = bench.parse_domain(fleet.ask_bm25(case["text"]))
        if engine != run_variant(fleet, gathers, "BASE")[case["text"]]:
            parity_bad.append(case["text"])
    print(f"[parity] BASE vs fleet.ask_bm25: "
          f"{'OK on all ' + str(len(bench.CASES)) + ' cases' if not parity_bad else 'MISMATCH: ' + repr(parity_bad)}")

    # Engine reference for known-bug case verdicts (baseline truth).
    engine_res = {c["text"]: bench.parse_domain(fleet.ask_bm25(c["text"]))
                  for c in bench.CASES}
    wants = {c["text"]: c.get("expect", "no wall") for c in bench.CASES}
    base_res = run_variant(fleet, gathers, "BASE")
    base_failed = {t for t, _w, _g in score(base_res)[3]}

    print()
    hdr = (f"{'variant':<28} | {'overall':>7} {'route':>6} {'honest':>6} | "
           f"{'mower':>6} {'recall':>6} | regressions vs BASE")
    print(hdr)
    print("-" * len(hdr))
    table = []
    for name, _rer in VARIANTS:
        res = run_variant(fleet, gathers, name)
        rp, hp, op, failed = score(res)
        mower_ok = res[MOWER] == "no wall"
        recall_broke = [t for t in RECALL if res[t] != wants[t]]
        reg = [(t, w, g) for (t, w, g) in failed if t not in base_failed]
        mower_s = "silent" if mower_ok else "LEAKS->" + res[MOWER]
        recall_s = "3/3 ok" if not recall_broke else "broke:" + ",".join(
            t.split()[1] for t in recall_broke)
        reg_s = f"{len(reg)}: " + "; ".join(f"'{t}' (want {w}, got {g})"
                                            for t, w, g in reg[:6])
        if len(reg) > 6:
            reg_s += f" ...(+{len(reg) - 6})"
        table.append((name, rp, hp, op, mower_s, recall_s, reg_s, res, failed))
        print(f"{name:<28} | {op:>6.1f}% {rp:>5.1f}% {hp:>5.1f}% | "
              f"{mower_s:>10} {recall_s:>7} | {reg_s}")

    # --- per-variant known-bug spot-check table --------------------------
    print("\n=== known-bug case spot-check (want: 3 routes hit their domain, mower silent) ===")
    print(f"{'case':<34} | " + " | ".join(f"{n.split()[0]:>10}" for n, *_ in VARIANTS))
    print("-" * (37 + 13 * len(VARIANTS)))
    for t in BUG_CASES:
        want = wants[t]
        cells = []
        for name, *_ in VARIANTS:
            got = run_variant(fleet, gathers, name)[t]
            cells.append(f"{got:>10}" if got == want else f"{got + '!':>10}")
        print(f"{t:<34} | " + " | ".join(cells) + f"   want: {want}")

    # --- winner -----------------------------------------------------------
    print("\n=== verdict ===")
    fixers = [row for row in table
              if row[4].startswith("silent") and row[5].startswith("3/3 ok")]
    if fixers:
        fixers.sort(key=lambda row: (-row[3], -row[2]))
        name, rp, hp, op, mower_s, recall_s, reg_s = fixers[0][:7]
        print(f"WINNER: {name} -- overall {op:.1f}%  route {rp:.1f}%  honest {hp:.1f}%  "
              f"mower silent  recall 3/3 ok  regressions: {reg_s or 'none'}")
    else:
        print("NO variant both silences the mower and holds all 3 recall routes.")
    print("\nfull failure lists per variant:")
    for name, rp, hp, op, mower_s, recall_s, reg_s, res, failed in table:
        print(f"  {name:<28} overall {op:5.1f}%  route {rp:5.1f}%  honest {hp:5.1f}%  "
              f"mower {mower_s:<14} recall {recall_s}")
        for t, w, g in failed:
            print(f"      FAIL '{t}' want [{w}] got [{g}]")
    print("\nBASE failures (should be exactly the mower):")
    for t, w, g in score(base_res)[3]:
        print(f"      FAIL '{t}' want [{w}] got [{g}]  [engine agrees: {engine_res[t]}]")


if __name__ == "__main__":
    main()
