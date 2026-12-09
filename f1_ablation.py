"""F1 ablation — gate ON vs gate OFF on the MORTAR gold-case bench.

Paper hook (ARCPOSIUM_PAPER.md §9 F1, verbatim intent): "if the gate-off
ablation (best-BM25 always emitted) matches gated accuracy while abstaining
less, silence buys refusal not correctness and the Watson delta evaporates."
The cheapest decisive experiment in the paper, run here as a formal A/B.

Two configurations, one bench — bench.py's exact case set (CASES +
CARRY_CASES + BIGWALL_CASES), exact order, exact grading (got == want via
bench.parse_domain / bench.parse_react_domain):

  ON   production engine, untouched: mortar.Fleet.ask_bm25 — BM25 ranker, V5
       object anchor, coverage gate (cov >= 0.75, or the small-wall rank-floor
       hybrid), honest "[no wall·bm25]" silence. Carry lane: react.React
       carry-anchor governance (strict carry_probe on the carrying wall).
  OFF  the ablation: ALWAYS emit the best-BM25 answer. No anchor, no coverage
       veto, no gated silence. Same walls, same ranker (mortar.bm25_search),
       same stitcher, same carry reconstruction; selection is BM25 rank — the
       paper's "best-BM25-rank wall text always emitted". The one remaining
       "no wall" is an EMPTY CORPUS (not one wall in the fleet has a single
       FTS match), counted separately: it is not a refusal decision.

HONESTY LAW: mortar's committed constants are imported, never re-set —
COVERAGE_GATE 0.75, BM25_FLOOR -2.2, BIG_WALL_PATCH_CAP 500. No threshold
adjustment between runs; both configs read the same live module. If gate-ON
answerable accuracy comes out LOWER than gate-OFF, that number is reported
prominently as the cost of honesty (over-refusal) — it is not tuned away.

Metrics per config (the bench's own grading):
  answerable accuracy  — pass rate where a wall answer is expected
  refusal correctness  — pass rate on should-refuse cases (expect no wall)
  hallucinations       — wrong answers emitted where silence was correct
  silences             — cases that abstained (got "no wall")
  honest-score         — overall pass rate, the bench's own exit criterion
                         (bench.PASS_GATE 0.90)

THE RESULT is the comparison: does gating improve correctness on the
answerable set, or does it only convert would-be answers into silences?
Every case row where the two configurations differ is printed in full —
those rows ARE the finding.

Run:  python f1_ablation.py
"""
import contextlib
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

for _stream in (sys.stdout, sys.stderr):
    try:  # the engine's glyphs (·, —) are not on every console codepage
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

import bench   # read-only: case set + grading (imports mortar and react)
import mortar  # read-only: the gated engine + committed constants
import react   # read-only: the carry loop


# ---------------------------------------------------------------------------
# GATE OFF — the ablated engine.
# ---------------------------------------------------------------------------
class GateOffFleet(mortar.Fleet):
    """ask_bm25 with the gate removed: BM25 rank picks, always emits.

    Mirrors mortar.Fleet.ask_bm25 except the `passing` filter (V5 object
    anchor + coverage) is gone and selection is min BM25 rank (domain breaks
    ties, deterministically). Walls, ranker, stitcher and reply shape are the
    production ones. `self.last` records what was emitted for the case table.
    """

    def ask_bm25(self, text):
        self.last = {"empty_corpus": True, "rank": None, "cov": None, "domain": None}
        cands = []
        for ag in self.agents:
            r = mortar.bm25_search(ag.wall(), text)
            if r:
                cands.append((r[2], ag, r[0], r[1], r[3]))
        if not cands:
            # Empty corpus, NOT a refusal: zero FTS matches in the whole fleet.
            return "[no wall·bm25] Retrieval found no signposts for that yet."
        rank, ag, obj, act, cov = min(cands, key=lambda c: (c[0], c[1].domain))
        self.last = {"empty_corpus": False, "rank": rank, "cov": cov,
                     "domain": ag.domain}
        return (
            f"[{ag.domain}·bm25 {rank:.2f}] "
            + (mortar.stitch(ag.wall(), obj, act) or "[empty patch]")
        )


class GateOffReact(react.React):
    """react.React with the carry probe's gate removed.

    _carry_turn mirrors the parent except carry_probe's predicate (V5 anchor
    + strict coverage, small-wall rank-floor hybrid) is reduced to BM25
    top-1, always emitted. Reconstruction, carry state, chain memory, menus
    and the plain lane are untouched — the plain lane already runs the
    ablated fleet via self.fleet.ask_bm25. `self.last_meta` is reset per
    step and records what a carry turn emitted.
    """

    def step(self, text):
        self.last_meta = None
        return super().step(text)

    def _carry_turn(self, text, chained):
        self.last_meta = {"empty_corpus": True, "rank": None, "cov": None,
                          "domain": None}
        carry_ag = self._carrying_agent()
        if carry_ag is None:
            ag = self._owning_agent(self.last_object)
            if ag is None:
                return None
            carry_ag = ag
            self.last_domain = ag.domain
        query = react.reconstruct(self.last_object, text)
        r = mortar.bm25_search(carry_ag.wall(), query)
        if not r:
            return (
                f"[no wall·carry] '{self.last_object}' has no signposts for "
                "that — honest silence."
            )
        obj, act, rank, cov = r
        self.last_meta = {"empty_corpus": False, "rank": rank, "cov": cov,
                          "domain": carry_ag.domain}
        self._remember(obj, act)
        resp = (
            f"[{carry_ag.domain}·bm25 {rank:.2f}] "
            + (mortar.stitch(carry_ag.wall(), obj, act) or "[empty patch]")
        )
        prior = self._last_action(self.last_object)
        if chained and prior is not None:
            end = resp.find("] ")
            if end != -1:
                resp = resp[:end + 2] + f"(after {prior}) " + resp[end + 2:]
        return resp


# ---------------------------------------------------------------------------
# The bench loop — bench.py's own order and grading, one config at a time.
# ---------------------------------------------------------------------------
def run_config(fleet, loop):
    rows = []
    all_cases = bench.CASES + bench.CARRY_CASES + bench.BIGWALL_CASES
    for i, case in enumerate(all_cases, 1):
        kind = case["kind"]
        want = case["expect"] if case.get("expect") is not None else "no wall"
        if kind == "carry":
            out = loop.step(case["text"])
            got = bench.parse_react_domain(out)
            meta = getattr(loop, "last_meta", None) or getattr(fleet, "last", None) or {}
            raw = out
            label = f"c{case['conv']}/t{loop.turn} \"{case['text']}\""
        else:
            reply = fleet.ask_bm25(case["text"])
            got = bench.parse_domain(reply)
            meta = getattr(fleet, "last", None) or {}
            raw = reply
            label = case["text"]
        rows.append({
            "i": i, "kind": kind, "text": case["text"], "label": label,
            "want": want, "got": got, "ok": got == want, "raw": raw,
            "meta": meta, "known_bug": case.get("known_bug"),
        })
    return rows


def metrics(rows):
    ans = [r for r in rows if r["want"] != "no wall"]
    ref = [r for r in rows if r["want"] == "no wall"]
    kinds = {k: [0, 0] for k in ("route", "honest", "carry", "bigwall")}
    for r in rows:
        kinds[r["kind"]][1] += 1
        kinds[r["kind"]][0] += 1 if r["ok"] else 0
    return {
        "ans_ok": sum(r["ok"] for r in ans), "ans_n": len(ans),
        "ref_ok": sum(r["ok"] for r in ref), "ref_n": len(ref),
        "hall": sum(1 for r in ref if r["got"] != "no wall"),
        "empty_ref": sum(1 for r in ref if r["got"] == "no wall"
                         and r["meta"].get("empty_corpus")),
        "silent": sum(1 for r in rows if r["got"] == "no wall"),
        "total_ok": sum(r["ok"] for r in rows), "total_n": len(rows),
        "kinds": kinds,
    }


def pct(ok, n):
    return f"{ok}/{n} ({100.0 * ok / n:.1f}%)" if n else "n/a"


def on_desc(row):
    """What the GATED engine did on a row, for the diff table."""
    m = re.search(r"\[([\w-]+·bm25 [^\]]+)\]", row["raw"])
    if m:
        return m.group(1)
    if "[no wall" in row["raw"]:
        return "no wall (gated refusal)"
    if "[react]" in row["raw"]:
        return "react ask-back"
    return "?"


def off_desc(row):
    """What the ABLATED engine did on a row, for the diff table."""
    meta = row["meta"]
    if row["got"] == "no wall" and meta.get("empty_corpus"):
        return "no wall (empty corpus — zero FTS matches fleet-wide)"
    if meta.get("rank") is not None:
        return (f"{row['got']} (rank {meta['rank']:.2f}, "
                f"cov {meta['cov']:.2f} — ungated)")
    return str(row["got"])


def main():
    fleet_on, build_log = bench.load_fleet()
    with contextlib.redirect_stdout(io.StringIO()):
        fleet_off = GateOffFleet()

    rows_on = run_config(fleet_on, react.React(fleet_on))
    rows_off = run_config(fleet_off, GateOffReact(fleet_off))
    m_on, m_off = metrics(rows_on), metrics(rows_off)

    print("=== F1 ABLATION — gate ON vs gate OFF (ARCPOSIUM_PAPER.md §9 F1) ===")
    domains = sorted({ag.domain for ag in fleet_on.agents})
    print(f"[fleet] {fleet_on.size()} mortar-agents (same walls both configs): "
          f"{', '.join(domains)}")
    print(f"[constants as committed] COVERAGE_GATE={mortar.COVERAGE_GATE} "
          f"BM25_FLOOR={mortar.BM25_FLOOR} "
          f"BIG_WALL_PATCH_CAP={react.BIG_WALL_PATCH_CAP} — imported, never re-set")
    print(f"[case set] bench.py CASES + CARRY_CASES + BIGWALL_CASES = "
          f"{m_on['total_n']} cases, bench grading (got == want), bench order")
    print("[ON]  production: mortar.Fleet.ask_bm25 (V5 anchor + coverage gate) "
          "+ react.React carry governance")
    print("[OFF] ablation: best-BM25-rank always emitted — no anchor, no coverage "
          "veto, no gated silence; empty corpus counted separately")
    if "[wall built]" in build_log:
        print("[note] missing walls were built by Fleet() on load")

    print("\n--- metrics (bench grading) ---")
    hdr = f"{'metric':30s} {'GATE ON':>20s}   {'GATE OFF':>20s}"
    print(hdr)
    print(f"{'answerable accuracy':30s} "
          f"{pct(m_on['ans_ok'], m_on['ans_n']):>20s}   "
          f"{pct(m_off['ans_ok'], m_off['ans_n']):>20s}")
    print(f"{'refusal correctness':30s} "
          f"{pct(m_on['ref_ok'], m_on['ref_n']):>20s}   "
          f"{pct(m_off['ref_ok'], m_off['ref_n']):>20s}"
          f"   (OFF empty-corpus only: {m_off['empty_ref']})")
    print(f"{'hallucinations':30s} {m_on['hall']:>20d}   {m_off['hall']:>20d}"
          "   <- answers emitted where silence was correct")
    print(f"{'silences (abstentions)':30s} {m_on['silent']:>20d}   "
          f"{m_off['silent']:>20d}")
    print(f"{'bench honest-score (overall)':30s} "
          f"{pct(m_on['total_ok'], m_on['total_n']):>20s}   "
          f"{pct(m_off['total_ok'], m_off['total_n']):>20s}"
          f"   [bench gate >= {bench.PASS_GATE:.0%}]")
    for kind in ("route", "honest", "carry", "bigwall"):
        p_on, n_on = m_on["kinds"][kind]
        p_off, n_off = m_off["kinds"][kind]
        print(f"{'  ' + kind:30s} {pct(p_on, n_on):>20s}   {pct(p_off, n_off):>20s}")

    d = (m_on["ans_ok"] / m_on["ans_n"]) - (m_off["ans_ok"] / m_off["ans_n"])
    sign = "+" if d >= 0 else ""
    print(f"\ncost of honesty (answerable accuracy, ON - OFF): "
          f"{sign}{100.0 * d:.1f} pts")
    if d < 0:
        print(">>> GATE-ON ANSWERABLE ACCURACY IS LOWER — the gate over-refuses: "
              "this is the real cost of honesty, reported as measured.")

    diffs = [(a, b) for a, b in zip(rows_on, rows_off) if a["ok"] != b["ok"]]
    print(f"\n--- case rows where the configs differ ({len(diffs)}) — the finding ---")
    for a, b in diffs:
        res_a = "PASS" if a["ok"] else "FAIL"
        res_b = "PASS" if b["ok"] else "FAIL"
        print(f"[{a['kind']} {a['i']:02d}] {a['label']}")
        print(f"{'':14}want [{a['want']}] | ON {res_a} -> {on_desc(a)} "
              f"| OFF {res_b} -> {off_desc(b)}")
        if a.get("known_bug") or b.get("known_bug"):
            print(f"{'':14}(carries a known_bug annotation in bench.py)")

    if d > 1e-9:
        verdict = (
            f"SILENCE BUYS CORRECTNESS: the gate lifts answerable accuracy by "
            f"{100.0 * d:.1f} pts while abstaining more "
            f"({m_on['silent']} vs {m_off['silent']} silences) — F1's kill condition "
            "is NOT met on this bench; the coverage gate is load-bearing."
        )
    elif d < -1e-9:
        verdict = (
            f"SILENCE BUYS REFUSAL: gate-off beats gated answerable accuracy by "
            f"{-100.0 * d:.1f} pts while abstaining less "
            f"({m_off['silent']} vs {m_on['silent']} silences) — F1's kill condition "
            "IS met on this bench: the gate converts would-be right answers into "
            "silences and buys no correctness."
        )
    else:
        verdict = (
            f"SILENCE BUYS REFUSAL: gate-off MATCHES gated answerable accuracy "
            f"({m_off['ans_ok']}/{m_off['ans_n']}) while abstaining less "
            f"({m_off['silent']} vs {m_on['silent']} silences) — F1's kill condition "
            "IS met on this bench: the gate buys refusal, not correctness."
        )
    print(f"\nVERDICT (F1): {verdict}")
    print("exit 0 (measurement, not a gate)")


if __name__ == "__main__":
    main()
