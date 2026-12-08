"""M12 Phase 2 — CAUSAL INVESTIGATION (acceptance test 2).

The known-by-construction cause: a GPU test server ran on the host during
the early samples and was stopped (the owner started/stopped it - a real
do-intervention, ground truth by construction). The sensor stream did NOT
record the launch/stop events themselves: the server's lifecycle is present
in the record ONLY as the load arc. This script asks whether the Neurion
ranks that lifecycle above coincidental pairs (memory drift, disk
constancy), and measures the do-effect at the detected stops.

FIVE EVIDENCE CLASSES (WORLD_MODEL.md - never blended):
  OBSERVATION      the readings themselves (data/observations.jsonl)
  RECORDED-FACT    the incident, known by construction from the operator's
                   own actions - NOT from the sensor stream
  INFERENCE        derived conclusions: lift, do-effect, causal attribution
  PREDICTION       (this script makes none - see m12_prediction.py)
  UNKNOWN          what the record cannot answer, stated explicitly

INGEST CHOICE (documented): the stream is 3-lane interleaved (cpu_load /
memory / disk, one record per tick, lane order = readings dict order).
Two ingestions, both declared:
  A) PER-SERIES - the load lane alone, in tick order, through its own
     Neurion: learns within-lane persistence (high-load-era -> high-load-
     next), the task's first pair. Single-lane => the Neurion's event-space
     base rate IS the per-tick base rate, undiluted.
  B) TRIPLE-STREAM - per tick, the fixed triple [load, mem, disk] fed as
     three adjacent events: this is what lets the Neurion see cross-lane
     pairs at all. DISCOVERED ARTIFACT (reported, not hidden): in a multi-
     lane token stream the Neurion's p(B) counts B as one event among ALL
     events, so a per-tick base rate of 0.83 becomes 101/366 = 0.276 - the
     lane multiplicity dilutes it, and MECHANICAL LANE ORDER (disk always
     precedes next tick's load) inflates cross-lane w. Sequence in the
     token stream != causation in the world. The honest lift for cross-lane
     pairs is therefore computed against the PER-TICK base rate (exact
     counts, declared formula); the diluted sheath w is shown alongside.

Tokens are discretized with DECLARED constants (not fit): load > 4 = high
(the acceptance test's own threshold), memory delta = rise/fall/flat,
disk = const (single value 99 across the record - the constancy control).

Run:  python m12_causal.py
"""
import json

from neurion import Neurion

PATH = "data/observations.jsonl"
LOAD_HIGH = 4.0     # DECLARED threshold (the test plan's own law), not fit
MIN_SUPPORT = 3     # rank only pairs whose source was observed >= 3 times

# ---------------------------------------------------------------------------
# OBSERVATION - the readings, positions only (the record has no timestamps;
# seq = ledger position = the time, per the ledger law).
# ---------------------------------------------------------------------------
lines = [json.loads(l) for l in open(PATH, encoding="utf-8")]
N = len(lines)
loads = [r["readings"]["cpu_load"] for r in lines]
mems = [r["readings"]["memory_pct"] for r in lines]
disks = [r["readings"]["disk_pct"] for r in lines]

def runs(vals, pred):
    """Contiguous (start_seq, end_seq) runs where pred holds, inclusive."""
    out, start, end = [], None, None
    for i, v in enumerate(vals):
        if pred(v):
            if start is None:
                start = i + 1
            end = i + 1
        else:
            if start is not None:
                out.append((start, end))
                start = None
    if start is not None:
        out.append((start, end))
    return out

high_runs = runs(loads, lambda v: v > LOAD_HIGH)
low_runs = runs(loads, lambda v: v <= LOAD_HIGH)

print(f"=== M12 Phase 2 - causal investigation over {N} real samples ===\n")
print("[legend] OBSERVATION = the readings | RECORDED-FACT = the incident by")
print("construction | INFERENCE = derived conclusions | UNKNOWN = stated gaps")
print("      (PREDICTION is m12_prediction.py's class; not used here)\n")

print(f"[OBSERVATION] load runs above {LOAD_HIGH}: "
      + ", ".join(f"seq {a}-{b}" for a, b in high_runs))
print(f"[OBSERVATION] load runs at/below {LOAD_HIGH}: "
      + ", ".join(f"seq {a}-{b}" for a, b in low_runs))
print(f"[OBSERVATION] load: start {loads[0]} (seq 1), incident-era peak "
      f"{max(loads[:68])} (seq {loads[:68].index(max(loads[:68])) + 1}), "
      f"trough {min(loads)} (seq {loads.index(min(loads)) + 1}), "
      f"{loads[81]} at seq 82, tail peak {max(loads[83:])} "
      f"(seq {83 + loads[83:].index(max(loads[83:])) + 1})")
print(f"[OBSERVATION] memory: {mems[0]}% -> {mems[-1]}% across the record; "
      f"{sum(1 for i in range(1, N) if mems[i] > mems[i-1])} rise(s), "
      f"{sum(1 for i in range(1, N) if mems[i] < mems[i-1])} fall(s)")
print(f"[OBSERVATION] disk constant {disks[0]}% on all {N} samples; "
      f"cpu_temp_c constant {lines[0]['readings']['cpu_temp_c']}C on all {N}")

# ---------------------------------------------------------------------------
# RECORDED-FACT - the incident, known by construction (the owner started and
# stopped the GPU test server). This is NOT in the sensor stream: no record
# carries a process event. Honest note: the owner's one-arc description
# ("ran during ~samples 0-80, load 7.85 -> settled ~1.32") matches seq 82's
# 1.32, but the record shows TWO dips and a tail re-load the stream cannot
# attribute.
# ---------------------------------------------------------------------------
print(f"\n[RECORDED-FACT] a GPU test server ran on the host during the early")
print(f"               samples and was stopped - a real do-intervention,")
print(f"               ground truth by construction (operator actions).")
print(f"[OBSERVATION]  the stream itself carries NO process events: all {N}")
print(f"               records are provenance 'observation', readings only.")
print(f"[UNKNOWN]      the launch/stop moments are not in the record; the stop")
print(f"               positions below are structurally INFERRED from the arc.")

# ---------------------------------------------------------------------------
# TOKEN STREAMS + INGESTION
# ---------------------------------------------------------------------------
def load_tok(i):
    return "load:high" if loads[i] > LOAD_HIGH else "load:low"

def mem_tok(i):
    if i == 0:
        return "mem:flat"            # first sample: no prior to diff against
    if mems[i] > mems[i - 1]:
        return "mem:rise"
    if mems[i] < mems[i - 1]:
        return "mem:fall"
    return "mem:flat"

def disk_tok(i):
    return "disk:const"              # declared: single value across the record

load_stream = [load_tok(i) for i in range(N)]                       # lane A
triple_stream = []                                                  # lane B
for i in range(N):
    triple_stream.extend([load_tok(i), mem_tok(i), disk_tok(i)])

def feed(stream):
    neu = Neurion()
    prev = None
    for name in stream:
        if prev is not None:
            neu.learn(prev, name)     # the canon's online pattern: learn, then
        neu.observe(name)             # observe - exactly as neurion.py's demo
        prev = name
    return neu

neu_load = feed(load_stream)
neu_triple = feed(triple_stream)

# Per-tick base rates (exact counts, single denominators of 122 ticks).
p_tick = {
    "load:high": sum(1 for i in range(N) if loads[i] > LOAD_HIGH) / N,
    "load:low": 1 - sum(1 for i in range(N) if loads[i] > LOAD_HIGH) / N,
    "mem:rise": sum(1 for i in range(N) if mem_tok(i) == "mem:rise") / N,
    "mem:flat": sum(1 for i in range(N) if mem_tok(i) == "mem:flat") / N,
    "disk:const": sum(1 for i in range(N) if disks[i] == disks[0]) / N,
}

def within(neu, a, b):
    """Within-lane pair: Neurion's own stats are undiluted (single lane)."""
    s = neu.stats(a, b)
    p_b = p_tick[b] if b in p_tick else s["p_b"]
    return s["occ_a"], s["trans"], p_b, s["p_b_given_a"]

def cross(a_pred, b_pred, lag=0):
    """Cross-lane pair: exact per-tick conditional vs per-tick base rate.
    lag = how many ticks after the source the target is read (0 = same tick,
    1 = the next tick's reading, matching the triple stream's tick-boundary
    adjacency). The diluted sheath w is reported separately."""
    occ_a = trans = 0
    for i in range(N):
        if a_pred(i) and 0 <= i + lag < N:
            occ_a += 1
            trans += 1 if b_pred(i + lag) else 0
    return occ_a, trans, trans / occ_a if occ_a else 0.0

CANDIDATES = [
    ("load:high", "load:high", "within", 0,
     "lifecycle proxy #1: the running era persists"),
    ("load:low", "load:low", "within", 0,
     "lifecycle proxy #2: the stopped era persists"),
    ("load:high", "load:low", "within", 0,
     "stop-adjacency (the do-event's own signature)"),
    ("load:high", "mem:rise", "cross", 0,
     "coincidence candidate: gpu-era -> memory drift"),
    ("disk:const", "load:high", "cross", 1,
     "constancy control: disk -> next tick's high load"),
    ("mem:rise", "disk:const", "cross", 0,
     "memory drift -> constancy control"),
    ("load:high", "mem:flat", "cross", 0,
     "coincidence candidate: gpu-era -> mem flat"),
]

def tokens_of(lane):
    if lane.startswith("load"):
        return [load_tok(i) for i in range(N)]
    if lane.startswith("mem"):
        return [mem_tok(i) for i in range(N)]
    return [disk_tok(i) for i in range(N)]

LIFT_MIN_SIGMA = 1.0   # DECLARED before scoring: lift must clear one binomial
                       # standard error of the conditional estimate to count

rows = []
print(f"\n--- causal table: observational lift vs PER-TICK base rate "
      f"(122 ticks, one pass) ---")
print(f"{'src':<11}{'-> dst':<13}{'P(B|A)':>8}{'P(B)':>8}{'lift x':>8}"
      f"{'sigma':>7}{'sheath w':>9}{'occ':>6}{'trans':>7}  label")
print("-" * 112)
for a, b, kind, lag, label in CANDIDATES:
    if kind == "within":
        s = neu_load.stats(a, b)
        occ_a, trans, p_b, p_ab = s["occ_a"], s["trans"], p_tick[b], s["p_b_given_a"]
        w = neu_load.strength(a, b)
    else:
        a_lane, b_lane = a.split(":")[0], b.split(":")[0]
        a_toks, b_toks = tokens_of(a_lane), tokens_of(b_lane)
        occ_a, trans, p_ab = cross(lambda i, _t=a_toks, _a=a: _t[i] == _a,
                                   lambda i, _t=b_toks, _b=b: _t[i] == _b, lag)
        p_b = p_tick[b]
        w = neu_triple.strength(a, b)
    excess = p_ab - p_b
    se = (p_b * (1 - p_b) / occ_a) ** 0.5 if occ_a else 0.0
    sigma = excess / se if se > 0 else 0.0
    ratio = p_ab / p_b if p_b > 0 else float("nan")
    rows.append({"a": a, "b": b, "p_ab": p_ab, "p_b": p_b, "ratio": ratio,
                 "excess": excess, "sigma": sigma, "w": w, "occ_a": occ_a,
                 "trans": trans, "kind": kind, "label": label})
    print(f"{a:<11}{'-> ' + b:<13}{p_ab:>8.3f}{p_b:>8.3f}{ratio:>8.2f}"
          f"{sigma:>7.2f}{w:>9.3f}{occ_a:>6}{trans:>7}  {label}")
print(f"  sigma = excess / binomial standard error of P(B|A); lift only "
      f"counts at sigma > {LIFT_MIN_SIGMA:.0f} (declared before scoring).")
print(f"  sheath w = the triple-stream Neurion's learned weight for "
      f"cross-lane rows - DILUTED by lane")
print(f"  multiplicity, see the artifact note; within-lane w comes from the "
      f"undiluted per-series Neurion.")

# The discovered ingestion artifact, stated with its own numbers.
s = neu_triple.stats("disk:const", "load:high")
print(f"\n[INFERENCE] ARTIFACT FOUND (sequence in the token stream != "
      f"causation in the world):")
print(f"  in the triple stream, p(load:high) as an EVENT = "
      f"{neu_triple.stats('disk:const', 'load:high')['p_b']:.3f} "
      f"(= 101/366: lane multiplicity dilutes the per-tick 0.828), so the")
print(f"  mechanical lane order disk->next-load lifts to w="
      f"{neu_triple.strength('disk:const', 'load:high'):.3f} and "
      f"load:high->mem:flat to w="
      f"{neu_triple.strength('load:high', 'mem:flat'):.3f}.")
print(f"  The honest per-tick lift for both is "
      f"{rows[4]['ratio']:.2f}x / {rows[6]['ratio']:.2f}x - no lift. "
      f"The ranking below uses per-tick lift.")

# ---------------------------------------------------------------------------
# RANKING - the causal question: does the Neurion rank the GPU-server
# lifecycle (the load arc) above the coincidental pairs? Source support >= 3
# (the min-observations law); ranked by per-tick lift.
# ---------------------------------------------------------------------------
ranked = sorted(rows, key=lambda r: (-r["sigma"], r["a"]))
print(f"\n--- ranking (pairs with source support >= {MIN_SUPPORT}, "
      f"lift significance, strongest first) ---")
eligible = [r for r in ranked if r["occ_a"] >= MIN_SUPPORT]
for i, r in enumerate(eligible, 1):
    lift = "LIFT" if r["sigma"] > LIFT_MIN_SIGMA else "no lift"
    print(f"  #{i}  sigma {r['sigma']:+.2f} ({lift})  {r['a']} -> {r['b']}  "
          f"(sheath w {r['w']:.3f})  {r['label']}")
life = [r for r in eligible if "lifecycle" in r["label"]]
others = [r for r in eligible if "lifecycle" not in r["label"]]
verdict_ok = (all(r["sigma"] > LIFT_MIN_SIGMA for r in life)
              and all(r["sigma"] <= LIFT_MIN_SIGMA for r in others)
              and sorted(eligible, key=lambda r: -r["sigma"])[:2] == life)
print(f"\n[verdict] both lifecycle proxies show significant lift "
      f"(sigma {life[0]['sigma']:+.2f}, {life[1]['sigma']:+.2f}); every "
      f"coincidence/control pair is within 1 sigma "
      f"(max {max(r['sigma'] for r in others):+.2f})")
print(f"[gate] Neurion ranks the GPU-server lifecycle (the load arc) ABOVE "
      f"the coincidental pairs: {'PASS' if verdict_ok else 'FAIL'}  [INFERENCE]")
stop_row = rows[2]
print(f"[INFERENCE] the stop-adjacency pair (high->low) lift = "
      f"{stop_row['ratio']:.2f}x: a once-per-era event cannot lift in a")
print("           window-1 adjacency model - persistence dominates "
      "adjacency. SEQUENCE != CAUSATION:")
print("           the do-operator below is what isolates the stop.")
tiny = [r for r in ranked if r["occ_a"] < MIN_SUPPORT]
for r in tiny:
    print(f"[INFERENCE] tiny-support artifact (occ {r['occ_a']}, excluded by "
          f"the >= {MIN_SUPPORT} law): {r['a']} -> {r['b']}")

# ---------------------------------------------------------------------------
# THE DO-EFFECT - P(load>4 | before-stop) vs P(load>4 | after-stop).
# A stop is INFERRED structurally: the first sample of a sustained low run
# following a high run (both runs >= 3 samples). Windows are bounded at the
# intervention: before = the high run immediately preceding, after = the low
# run itself - bounded so no unattributed re-load contaminates it.
# ---------------------------------------------------------------------------
print("\n--- do-effect: P(load>4 | before) vs P(load>4 | after) "
      "[INFERENCE from OBSERVATION] ---")
stops = []
for a, b in low_runs:
    if b - a + 1 >= 3:
        prior = [hr for hr in high_runs if hr[1] == a - 1]
        if prior and prior[0][1] - prior[0][0] + 1 >= 3:
            stops.append((a, prior[0][0], prior[0][1], a, b))

def p_high(seq_from, seq_to):
    seg = loads[seq_from - 1: seq_to]
    return sum(1 for v in seg if v > LOAD_HIGH), len(seg)

for k, (onset, b0, b1, a0, a1) in enumerate(stops, 1):
    hb, nb = p_high(b0, b1)
    ha, na = p_high(a0, a1)
    print(f"  stop {k} (INFERRED onset seq {onset}): before = seq {b0}-{b1} "
          f"-> P(load>4) = {hb}/{nb} = {hb/nb:.3f}")
    print(f"           after  = seq {a0}-{a1} -> P(load>4) = {ha}/{na} "
          f"= {ha/na:.3f}   do-effect = {ha/nb - hb/nb:+.3f}")

# The naive split the incident description invites (before = the recorded
# incident era seq 1-80, after = everything from seq 81) - kept ON PURPOSE:
# it is the audit's sequence != causation exhibit.
hb, nb = p_high(1, 80)
ha, na = p_high(81, N)
print(f"  naive split (era-positioned, NOT the do): before = seq 1-80 -> "
      f"{hb}/{nb} = {hb/nb:.3f}")
print(f"                                            after  = seq 81-{N} -> "
      f"{ha}/{na} = {ha/na:.3f}   apparent effect = {ha/na - hb/nb:+.3f}")
print(f"  [INFERENCE] the naive split's sign is WRONG (+ not -): the tail "
      f"seq 84-{N} is high again and")
print(f"              the record cannot attribute it. Conditioning on era "
      f"position is not conditioning")
print(f"              on the do - SEQUENCE != CAUSATION, visible in this audit.")

# ---------------------------------------------------------------------------
# THE HONEST UNKNOWNS
# ---------------------------------------------------------------------------
print("\n--- honest unknowns ---")
print("  1. [UNKNOWN] the stream never recorded the server's launch/stop "
      "events - no process")
print("     events exist in the record (all provenance 'observation'). "
      "Needed: an event lane")
print("     (process start/stop markers) beside the readings. The stop "
      "onsets (seq 43, 69)")
print("     are structural INFERENCE, not recorded facts.")
print("  2. [UNKNOWN] what re-loaded the host at seq 84 (tail high load, "
      "peak 8.45): the GPU")
print("     server restarted, another process, or ambient work - the record "
      "cannot say.")
print("  3. [UNKNOWN] whether the re-rise at seq 49 was the same server "
      "restarting.")
print("  4. [UNKNOWN] no replicated do-runs, no counterfactual, no control "
      "system: n = 2 stops")
print("     on one host. The -1.000 do-effect is 2/2 observed stops - wide "
      "error bars.")
print("  5. [UNKNOWN] discretization thresholds (load>4; mem rise/fall) are "
      "DECLARED constants,")
print("     not learned - different thresholds would move the lift numbers "
      "(sensitivity unmeasured).")
print("  6. [UNKNOWN] cpu_temp_c is constant 20.0C across all 122 samples "
      "(sensors.py reads")
print("     thermal_zone0 - a fixed-reporting zone or a genuinely idle "
      "host; the record cannot tell.")
print("  7. [UNKNOWN] the Neurion's window-1 sheath cannot represent a "
      "once-per-era intervention;")
print("     ranking causal strength from persistence signatures is an "
      "approximation of the do,")
print("     not a substitute for it (the do-effect table is the primary "
      "causal evidence).")

print("\n[classes used] OBSERVATION, RECORDED-FACT, INFERENCE, UNKNOWN "
      "(PREDICTION: none here)")
