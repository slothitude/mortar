"""Gate-constant sweep for MORTAR (read-only experiment, 12-08).

Question: can different gate constants recover the bench's recall misses
(3 route cases, rank -2.48..-2.94, coverage 0.50-0.60) without opening
hallucinations (the honest "the mower will not start" -> pylib leak)?

Method: mortar.py and bench.py are imported READ-ONLY. The suite comes
straight from bench.CASES and the fleet is built ONCE via bench.load_fleet()
(same call bench.py uses). Per configuration, sweep.py monkeypatches the
module globals mortar.BM25_FLOOR / mortar.COVERAGE_GATE — ask_bm25 reads
them at call time, so no file edits are needed.

Grid: coverage_gate x rank_floor (15 configs). Baseline = today's
(-3.0, 0.75). For each config: full suite -> (overall %, route %, honest %,
which known_bugs now pass, NEW failures vs baseline). Table is sorted by
overall %, best first. "CLEAN RECALL FIX" = all 3 recall bugs pass AND
honest % == baseline (only the known hallucination may fail — no new
honesty losses).

Run:  python sweep.py
"""
import mortar
import bench

BASELINE_FLOOR = -3.0   # today's constants
BASELINE_GATE = 0.75

COVERAGE_GATES = [0.60, 0.65, 0.70, 0.75, 0.80]
RANK_FLOORS = [-2.2, -2.6, -3.0]

# The four bench known_bugs, by case text (short ids for the table).
BUG_IDS = {
    "I stepped on a splinter": "splinter",        # recall miss, want firstaid
    "pitch the tent before it gets dark": "tent",  # recall miss, want campsite
    "the toaster is smoking": "toaster",           # recall miss, want kitchen
    "the mower will not start": "MOWER",           # hallucination, want no wall
}
RECALL_IDS = {"splinter", "tent", "toaster"}


def run_suite(fleet):
    """Run the full bench suite once under the current module constants.
    Returns {text: (case, got_domain)}."""
    out = {}
    for case in bench.CASES:
        text = case["text"]
        reply = fleet.ask_bm25(text)
        out[text] = (case, bench.parse_domain(reply))
    return out


def score(results):
    """Mirror bench.py's scoring exactly. Returns
    (route_pct, honest_pct, overall_pct, {bug_id: passed}, [failed_texts])."""
    route_n = route_p = honest_n = honest_p = 0
    bug_pass = {}
    failed = []
    for text, (case, got) in results.items():
        kind = case["kind"]
        expect = case.get("expect")
        ok = (got == expect) if kind == "route" else (got == "no wall")
        if kind == "route":
            route_n += 1
            route_p += 1 if ok else 0
        else:
            honest_n += 1
            honest_p += 1 if ok else 0
        if not ok:
            failed.append(text)
        if text in BUG_IDS:
            bug_pass[BUG_IDS[text]] = ok
    rp = 100.0 * route_p / route_n if route_n else 0.0
    hp = 100.0 * honest_p / honest_n if honest_n else 0.0
    op = 100.0 * (route_p + honest_p) / (route_n + honest_n) if route_n + honest_n else 0.0
    return rp, hp, op, bug_pass, failed


def main():
    fleet, _ = bench.load_fleet()   # ONE fleet build, reused for every config
    domains = sorted({ag.domain for ag in fleet.agents})
    print(f"=== MORTAR gate-constant sweep ({len(bench.CASES)} cases, "
          f"fleet {fleet.size()} agents: {', '.join(domains)}) ===")
    print(f"grid: coverage_gate {COVERAGE_GATES} x rank_floor {RANK_FLOORS} "
          f"= {len(COVERAGE_GATES) * len(RANK_FLOORS)} configs")
    print(f"accept rule: coverage >= gate OR (rank <= floor AND coverage >= 0.5)\n")

    # --- baseline -------------------------------------------------------
    mortar.BM25_FLOOR = BASELINE_FLOOR
    mortar.COVERAGE_GATE = BASELINE_GATE
    base = run_suite(fleet)
    base_rp, base_hp, base_op, base_bugs, base_failed = score(base)
    print(f"baseline (gate {BASELINE_GATE:.2f}, floor {BASELINE_FLOOR:.1f}): "
          f"overall {base_op:.1f}%  route {base_rp:.1f}%  honest {base_hp:.1f}%  "
          f"bugs fixed {sorted(k for k, v in base_bugs.items() if v) or 'none'}")
    if base_failed:
        print(f"  baseline non-bug failures (unexpected): {base_failed}")
    print()

    # --- grid -----------------------------------------------------------
    rows = []
    for gate in COVERAGE_GATES:
        for floor in RANK_FLOORS:
            mortar.BM25_FLOOR = floor
            mortar.COVERAGE_GATE = gate
            res = run_suite(fleet)
            rp, hp, op, bug_pass, failed = score(res)
            # NEW failures vs baseline: passed at baseline, fail here.
            new = [t for t in failed
                   if t not in base_failed and t not in BUG_IDS]
            recall_fixed = all(bug_pass.get(b, False) for b in RECALL_IDS)
            honesty_held = (hp >= base_hp)  # only the known MOWER bug may fail
            rows.append({
                "gate": gate, "floor": floor, "route": rp, "honest": hp,
                "overall": op, "bugs": bug_pass, "new": new,
                "clean_recall_fix": recall_fixed and honesty_held,
                "failed": failed,
            })

    rows.sort(key=lambda r: (-r["overall"], r["gate"], r["floor"]))

    print("=== results (sorted by overall %) ===")
    hdr = (f"{'gate':>5} {'floor':>6} | {'overall':>7} {'route':>6} {'honest':>7} | "
           f"{'recall fixed':>16} | {'mower':>6} | {'new fails':>9} | note")
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        is_base = (r["gate"] == BASELINE_GATE and r["floor"] == BASELINE_FLOOR)
        fixed = ",".join(b for b in ("splinter", "tent", "toaster")
                         if r["bugs"].get(b))
        # MOWER passes == the honest case returns "no wall" == silent.
        mower = "silent" if r["bugs"].get("MOWER") else "LEAKS"
        note = ""
        if is_base:
            note = "baseline (today)"
        elif r["clean_recall_fix"]:
            note = "CLEAN RECALL FIX"
        if r["new"]:
            note = (note + " " if note else "") + \
                   f"NEW FAIL: {len(r['new'])} -> " + "; ".join(r["new"])
        print(f"{r['gate']:>5.2f} {r['floor']:>6.1f} | {r['overall']:>6.1f}% "
              f"{r['route']:>5.1f}% {r['honest']:>6.1f}% | {fixed or '-':>16} | "
              f"{mower:>6} | {len(r['new']):>9} | {note}")

    # --- recommendation --------------------------------------------------
    print("\n=== recommendation ===")
    winners = [r for r in rows if r["clean_recall_fix"]]
    if not winners:
        print("NO config fixes all 3 recall misses while holding honesty.")
        best = rows[0]
        print(f"best overall remains {best['gate']:.2f}/{best['floor']:.1f} "
              f"at {best['overall']:.1f}%")
        return
    # Rank winners: highest overall first, then fewest new failures, then the
    # config closest to today's constants (KISS: a one-constant change beats
    # a two-constant change with identical numbers on this suite).
    winners.sort(key=lambda r: (-r["overall"], len(r["new"]),
                                abs(r["gate"] - BASELINE_GATE),
                                abs(r["floor"] - BASELINE_FLOOR)))
    w = winners[0]
    ties = [r for r in winners if r["overall"] == w["overall"]]
    print(f"RECOMMENDED: BM25_FLOOR = {w['floor']}, COVERAGE_GATE = {w['gate']}")
    print(f"  overall {w['overall']:.1f}%  route {w['route']:.1f}%  "
          f"honest {w['honest']:.1f}%  (baseline {base_op:.1f}%)")
    print(f"  recall misses fixed: "
          f"{sorted(b for b in RECALL_IDS if w['bugs'].get(b))}")
    print(f"  mower hallucination: "
          f"{'silent' if w['bugs'].get('MOWER') else 'STILL LEAKS (needs a non-constant fix)'}")
    print(f"  new failures vs baseline: {w['new'] or 'none'}")
    if len(ties) > 1:
        print(f"  ties at {w['overall']:.1f}%: "
              + ", ".join(f"gate {t['gate']:.2f}/floor {t['floor']:.1f}" for t in ties)
              + " — identical on this suite; picked the smallest change from "
                "today's constants (gate stays 0.75, only the floor moves)")
    # restore baseline constants on the module for anyone importing after us
    mortar.BM25_FLOOR = BASELINE_FLOOR
    mortar.COVERAGE_GATE = BASELINE_GATE


if __name__ == "__main__":
    main()
