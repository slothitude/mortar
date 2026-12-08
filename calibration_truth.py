"""MORTAR external calibration - the projector graded against held-out reality.

calibration.py's Brier 0.0 proved the MACHINERY, but its truth set was
self-generated (the evaluator graded its own chains against its own
seed-signpost physics). This script builds an EXTERNAL truth set: predictions
graded against reality the projector never generated - live Lappy telemetry
(data/observations_live.jsonl, 225 samples at the harness's 30s cadence).

PROTOCOL (fixed before scoring - no threshold tuning against the truth):
  1. split the real stream: first 70% = history, last 30% = held-out truth.
  2. for each held-out position t, ask the projector a question of the form
     "given this prefix, what is the probability the cpu load exceeds X in
     the next K samples?" (same for memory and disk; 15 scenarios). The
     projector answers from the LEDGER of the history segment ONLY: a Neurion
     trained on the history segment's discretized tokens, whose exact-core
     conditional probabilities drive the Monte Carlo walk (mc.py's machinery:
     N counterfactual worlds, the fraction that fire the event). Conditioning
     rule (declared): the Neurion's own window-1 law - the prefix's LAST tick
     sets the walk's start state. Nothing after tick t is read by the
     prediction loop; the held-out windows are opened only in the scoring
     phase, after every prediction is fixed.
  3. score: Brier per scenario + pooled aggregate, against the null model -
     the history segment's own window base rate for the same event. The
     projector beats the baseline or it doesn't; reported honestly either way.
  4. evidence classes, never blended:
       OBSERVATION    the readings - (history segment) and (held-out segment,
                      sealed until scoring) are labeled separately
       PREDICTION     every projector probability, one per position/scenario
       DERIVED        protocol parameters, ledger probabilities, base rates,
                      Brier scores, verdicts
       RECORDED-FACT  the 30s sample cadence (sensors.py STREAM_INTERVAL)
       UNKNOWN        what this protocol cannot establish, listed at the end

Threshold rule (computed from the HISTORY segment only, then frozen):
  X1 = history median; X2 = history 90th percentile; where the two coincide
  (discrete metrics) X2 becomes the smallest history value strictly above the
  median; a metric constant across history (disk = 99) gets the single
  threshold X1 + 1 - a level it never reaches, kept as a degenerate control.

Run:  python calibration_truth.py
"""
import json
import os
import random

from neurion import Neurion

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "data", "observations_live.jsonl")
OUT = os.path.join(HERE, "data", "calibration_truth.jsonl")

# ---------------------------------------------------------------------------
# Protocol constants - declared, never tuned against the truth.
# ---------------------------------------------------------------------------
SPLIT = 0.70            # history fraction; the remainder is the held-out truth
HORIZONS = (4, 12, 24)  # samples = 2 / 6 / 12 minutes at the 30s cadence
MC_N = 2000             # counterfactual worlds per question (mc.py uses 10000
                        # for one question; 2000 across ~800 questions keeps
                        # Monte Carlo noise ~1.1% at p=0.5 - declared)
MC_SEED = 42            # mc.SEED; one run-level RNG over a fixed order
METRICS = ("cpu_load", "memory_pct", "disk_pct")
METRIC_LABEL = {"cpu_load": "cpu load", "memory_pct": "memory",
                "disk_pct": "disk"}


# ---------------------------------------------------------------------------
# Protocol parameters from the HISTORY segment only.
# ---------------------------------------------------------------------------
def qval(sorted_vals, q):
    """Empirical (nearest-rank) quantile value."""
    return sorted_vals[min(len(sorted_vals) - 1, int(q * len(sorted_vals)))]


def thresholds_for(history_vals):
    """The threshold rule, run once per metric on history values only."""
    s = sorted(history_vals)
    med, p90 = qval(s, 0.50), qval(s, 0.90)
    if p90 != med:
        return [med, p90]
    above = [x for x in sorted(set(s)) if x > med]
    return [med + 1] if not above else [med, above[0]]


# ---------------------------------------------------------------------------
# The projector's ledger: everything it knows comes from the history segment.
# ---------------------------------------------------------------------------
def build_ledger(history_vals, threshold):
    """Train one Neurion on the history segment's tokens for this metric and
    threshold, then read its exact core. Tokens: 'over' / 'under' around the
    threshold. The exact core's transition counts ARE the ledger's conditional
    frequencies; the plastic sheath's strengths ride along, labeled."""
    neu = Neurion()
    prev = None
    for v in history_vals:
        tok = "over" if v > threshold else "under"
        if prev is not None:
            neu.learn(prev, tok)   # plastic sheath, one bounded local update
        neu.observe(tok)           # exact core, bit-exact order counts
        prev = tok
    n = neu.n
    p_b = neu.occ["over"] / max(n, 1)

    def cond(a):
        st = neu.stats(a, "over")
        return st["p_b_given_a"] if neu.occ[a] > 0 else p_b

    return {
        "p_over": p_b,
        "p_over_given": {"over": cond("over"), "under": cond("under")},
        "support": {"over": neu.occ["over"], "under": neu.occ["under"],
                    "n": n, "trans_over_over": neu.trans[("over", "over")],
                    "trans_under_over": neu.trans[("under", "over")]},
        "sheath": {"over->over": neu.strength("over", "over"),
                   "under->over": neu.strength("under", "over")},
    }


def project(ledger, start_state, horizon, rng, n=MC_N):
    """The Monte Carlo walk (mc.py's machinery): each simulated world walks
    the ledger's next-tick transitions for `horizon` steps from the prefix's
    last tick; the world fires the event the moment a sampled tick lands
    'over'. P = fired fraction. Returns (probability, fired_count)."""
    p_over_given = ledger["p_over_given"]
    fired = 0
    for _ in range(n):
        cur = start_state
        for _step in range(horizon):
            cur = "over" if rng.random() < p_over_given[cur] else "under"
            if cur == "over":
                fired += 1
                break
    return fired / n, fired


def window_base_rate(history_vals, threshold, horizon):
    """The null model: the history segment's own base rate for the SAME event
    ('any of the next K samples exceeds X'), over consecutive history windows."""
    windows = fires = 0
    for t in range(len(history_vals) - horizon):
        windows += 1
        if any(v > threshold for v in history_vals[t + 1:t + horizon + 1]):
            fires += 1
    return fires / windows


# ---------------------------------------------------------------------------
# OBSERVATION - the full record, read once. The split carves the truth out.
# ---------------------------------------------------------------------------
def main():
    lines = [json.loads(l) for l in open(PATH, encoding="utf-8")]
    N = len(lines)
    assert all(r.get("provenance") == "observation" for r in lines), \
        "every record must be provenance 'observation'"
    H70 = int(N * SPLIT)
    history = lines[:H70]   # the projector's only knowledge; heldout stays sealed
    hist_vals = {m: [r["readings"][m] for r in history] for m in METRICS}

    print("=== MORTAR external calibration - projector vs held-out reality ===\n")
    print("[legend] OBSERVATION = the readings (history / held-out labeled "
          "separately) | PREDICTION = the projector | DERIVED = protocol,")
    print("         ledger probabilities, base rates, Brier | RECORDED-FACT =")
    print("         harness facts | UNKNOWN = stated gaps. Never blended.\n")

    print(f"[OBSERVATION] record: {N} samples (seq 1-{N}), every one "
          f"provenance 'observation'")
    print(f"[RECORDED-FACT] sample cadence 30s (sensors.py STREAM_INTERVAL) - "
          f"'next K samples' is a position claim")
    print(f"[OBSERVATION] split: history = seq 1-{H70} ({H70} samples), "
          f"held-out = seq {H70 + 1}-{N} ({N - H70} samples) - the truth set,")
    print("              sealed from the projector until the scoring phase\n")

    # -- protocol, frozen before any scoring --------------------------------
    scenarios = []          # (sid, metric, X, K)
    print("--- protocol (frozen; thresholds from the HISTORY segment only) ---")
    for m in METRICS:
        xs = thresholds_for(hist_vals[m])
        print(f"[DERIVED] thresholds for {METRIC_LABEL[m]}: "
              + ", ".join(f"{x:g}" for x in xs)
              + "  (history median / P90 rule, computed before scoring)")
        for i, x in enumerate(xs, 1):
            for k in HORIZONS:
                scenarios.append((f"{m}-x{i}-k{k}", m, x, k))
    print(f"[DERIVED] horizons K: {', '.join(map(str, HORIZONS))} samples "
          f"(2/6/12 min); Monte Carlo worlds per question: {MC_N} "
          f"(seed {MC_SEED})")
    n_questions = sum(N - H70 - k for _sid, _m, _x, k in scenarios)
    print(f"[DERIVED] scenarios: {len(scenarios)} "
          f"(3 metrics x thresholds x {len(HORIZONS)} horizons) = "
          f"{n_questions} graded questions")
    print()

    # -- the projector's ledger, history segment ONLY ------------------------
    print("--- the projector's ledger (history segment only) ---")
    ledgers = {}
    for sid, m, x, k in scenarios:
        if (m, x) in ledgers:
            continue
        ledgers[(m, x)] = build_ledger(hist_vals[m], x)
        L = ledgers[(m, x)]
        s = L["support"]
        print(f"[DERIVED] ledger {METRIC_LABEL[m]} > {x:g}: "
              f"P(over next | over now) = {L['p_over_given']['over']:.3f} "
              f"(support {s['trans_over_over']}/{s['over']}), "
              f"P(over next | under now) = {L['p_over_given']['under']:.3f} "
              f"(support {s['trans_under_over']}/{s['under']}), "
              f"ledger base rate P(over) = {L['p_over']:.3f}; "
              f"sheath w = {L['sheath']['over->over']:.3f} / "
              f"{L['sheath']['under->over']:.3f}")
    print()

    # -----------------------------------------------------------------------
    # PREDICTION phase - the projector answers every question. It reads the
    # prefix (seq <= t) only; the held-out windows (t+1..t+K) are untouched
    # until the scoring phase below.
    # -----------------------------------------------------------------------
    print("--- prediction phase: the projector answers from its ledger ---")
    rng = random.Random(MC_SEED)
    preds = []   # rows: sid, metric, X, K, seq, question, p
    shown_q = set()
    for sid, m, x, k in scenarios:
        for t in range(H70, N - k):
            vals = {mm: lines[t]["readings"][mm] for mm in METRICS}
            prefix = ", ".join(f"{METRIC_LABEL[mm]}={vals[mm]:g}"
                               for mm in METRICS)
            question = (f"given this prefix ({prefix}), what is the probability "
                        f"the {METRIC_LABEL[m]} exceeds {x:g} in the next "
                        f"{k} samples?")
            start = "over" if lines[t]["readings"][m] > x else "under"
            p, fired = project(ledgers[(m, x)], start, k, rng)
            preds.append({"sid": sid, "metric": m, "x": x, "k": k,
                          "seq": t + 1, "question": question, "p": p,
                          "start": start})
            if sid not in shown_q:
                shown_q.add(sid)
                print(f"[PREDICTION] seq {t + 1} [{sid}] "
                      f"start={start} -> P = {p:.3f} "
                      f"({fired}/{MC_N} simulated worlds fired)")
                print(f"             Q: {question}")
    print(f"[PREDICTION] {len(preds)} questions answered, every probability "
          f"fixed BEFORE the truth was opened\n")

    # -----------------------------------------------------------------------
    # SCORING phase - the seal is broken here. The held-out segment's values
    # are read for the first time, strictly after every prediction is stored.
    # -----------------------------------------------------------------------
    print("--- scoring: the seal is broken; truth = the held-out segment ---")
    base_rates, per_scen = {}, []
    for sid, m, x, k in scenarios:
        rows = [r for r in preds if r["sid"] == sid]
        ys = [1.0 if any(lines[i]["readings"][m] > x
                         for i in range(r["seq"], r["seq"] + k))  # seq = 1-based t
              else 0.0 for r in rows]
        base = window_base_rate(hist_vals[m], x, k)
        base_rates[sid] = base
        bp = sum((r["p"] - y) ** 2 for r, y in zip(rows, ys)) / len(ys)
        bb = sum((base - y) ** 2 for y in ys) / len(ys)
        per_scen.append({"sid": sid, "metric": m, "x": x, "k": k, "n": len(ys),
                         "mean_p": sum(r["p"] for r in rows) / len(ys),
                         "truth_rate": sum(ys) / len(ys), "base": base,
                         "brier_p": bp, "brier_b": bb, "ys": ys})

    print(f"{'scenario':<18}{'X':>6}{'K':>4}{'n':>5}{'meanP':>8}"
          f"{'truth':>8}{'base':>8}{'Brier(P)':>10}{'Brier(base)':>13}")
    print("-" * 72)
    for s in per_scen:
        print(f"{s['sid']:<18}{s['x']:>6g}{s['k']:>4}{s['n']:>5}"
              f"{s['mean_p']:>8.3f}{s['truth_rate']:>8.3f}{s['base']:>8.3f}"
              f"{s['brier_p']:>10.4f}{s['brier_b']:>13.4f}")
    print()

    # pooled aggregate - every graded question weighs equally (declared)
    tot = len(preds)
    brier_p = sum(s["brier_p"] * s["n"] for s in per_scen) / tot
    brier_b = sum(s["brier_b"] * s["n"] for s in per_scen) / tot

    wins = sum(1 for s in per_scen if s["brier_p"] < s["brier_b"])
    print(f"[DERIVED] pooled Brier over {tot} graded questions: "
          f"projector = {brier_p:.4f}  vs  base-rate baseline = {brier_b:.4f}")
    print(f"[DERIVED] per-scenario wins: projector beats the baseline in "
          f"{wins}/{len(per_scen)} scenarios")
    verdict = (brier_p < brier_b)
    print(f"[DERIVED] VERDICT: the projector "
          f"{'BEATS' if verdict else 'DOES NOT BEAT'} the base-rate baseline "
          f"on the held-out truth "
          f"({brier_p:.4f} vs {brier_b:.4f})")
    print("[OBSERVATION] every truth number above came from the held-out "
          "segment (seq "
          f"{H70 + 1}-{N}) - reality the projector never generated; "
          "its ledger was the history segment only")

    # -- bank the truth set --------------------------------------------------
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({
            "type": "protocol", "split": SPLIT, "hist_n": H70, "heldout_n": N - H70,
            "horizons": list(HORIZONS), "mc_n": MC_N, "mc_seed": MC_SEED,
            "thresholds": {m: thresholds_for(hist_vals[m]) for m in METRICS},
            "classes": {"p": "PREDICTION", "y": "OBSERVATION",
                        "brier": "DERIVED", "base_rate": "DERIVED"},
        }) + "\n")
        for s in per_scen:
            rows = [r for r in preds if r["sid"] == s["sid"]]
            for r, y in zip(rows, s["ys"]):   # ys: fixed in the scoring phase
                fh.write(json.dumps({
                    "type": "graded_question", "sid": s["sid"],
                    "metric": s["metric"], "x": s["x"], "k": s["k"],
                    "seq": r["seq"], "question": r["question"],
                    "p_prediction": round(r["p"], 6),
                    "y_observation": int(y),
                    "base_rate_derived": round(base_rates[s["sid"]], 6),
                }) + "\n")
    print(f"[OBSERVATION] truth set banked: {OUT} "
          f"({tot} graded questions, classes labeled per field)\n")

    # -- the honest unknowns -------------------------------------------------
    print("--- honest unknowns ---")
    print("  1. [UNKNOWN] Monte Carlo sampling noise: ~1.1% per question at "
          "p=0.5 (n=2000 worlds); it is inside every PREDICTION above and "
          "propagates into the Brier scores.")
    print("  2. [UNKNOWN] conditioning is the Neurion's window-1 law: the "
          "walk's start state is the prefix's LAST tick; longer prefix "
          "structure is unused by this protocol.")
    print("  3. [UNKNOWN] the ledger is the history segment's quiet regime; "
          "the held-out contains a load arc the history never showed - "
          "external calibration measures that regime shift, it cannot repair "
          "it.")
    print("  4. [UNKNOWN] thresholds/horizons are protocol constants from the "
          "history-segment quantile rule, frozen before scoring; other "
          "constants would score differently and none were tuned against the "
          "truth.")
    print(f"  5. [UNKNOWN] {tot} graded questions come from ONE "
          f"{N - H70}-sample holdout of ONE host: the scores quantify this "
          "truth set, not generalization to other hosts or regimes.")
    print("  6. [UNKNOWN] disk is constant at 99% - its scenarios are a "
          "degenerate control (the event never occurs; both models score "
          "~0.0), so they establish nothing about skill.")
    print("  7. [UNKNOWN] 'next K samples' is a position claim over the 30s "
          "cadence (RECORDED-FACT), not a wall-clock claim; the record "
          "carries no timestamps.")


if __name__ == "__main__":
    main()
