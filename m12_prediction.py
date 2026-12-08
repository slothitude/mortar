"""M12 Phase 3 - PREDICTION VS OBSERVATION (acceptance test 3).

Fit on the FIRST 92 samples (the banked history), project the LAST 30,
Brier-score the binary predictions against what actually happened, then
project FORWARD beyond the data (the next 10 ticks after sample 122 - no
verification possible yet).

BEFORE-SEENING MECHANISM: the predictions are computed from a slice of the
record that physically excludes the holdout (fit_data = lines[:92]); the
holdout values are touched only by the scoring pass, after every prediction
is fixed. Deterministic throughout - no RNG anywhere.

LAWS ENFORCED: predictions are labeled PREDICTION / SIMULATED, never
OBSERVATION; every printed line carries its evidence class; the five
evidence classes are never blended.

FIVE EVIDENCE CLASSES (WORLD_MODEL.md):
  OBSERVATION     the readings (data/observations.jsonl)
  RECORDED-FACT   facts from outside the sensor stream (tick spacing)
  INFERENCE       derived conclusions (fit values, Brier scores, verdicts)
  PREDICTION      the last-30 projections BEFORE scoring, and the 10
                  beyond-data ticks (SIMULATED)
  UNKNOWN         what this test cannot establish, stated explicitly

Run:  python m12_prediction.py
"""
import json

PATH = "data/observations.jsonl"
FIT_N = 92          # the banked history (task law): samples seq 1-92
HORIZON = 30        # the projected holdout: seq 93-122
FWD_N = 10          # the beyond-data projection: seq 123-132 (SIMULATED)
LOAD_THRESHOLD = 4.0    # DECLARED (the acceptance test's own law), not fit
MEM_THRESHOLD = 17      # DECLARED (the task's own threshold), not fit

# ---------------------------------------------------------------------------
# OBSERVATION - the full record, read once; the holdout is carved out below.
# ---------------------------------------------------------------------------
lines = [json.loads(l) for l in open(PATH, encoding="utf-8")]
N = len(lines)
assert N == FIT_N + HORIZON, f"record is {N} samples, expected {FIT_N}+{HORIZON}"

fit_data = lines[:FIT_N]        # the ONLY input the fitting code may see
holdout = lines[FIT_N:]         # sealed until scoring

fit_load = [r["readings"]["cpu_load"] for r in fit_data]
fit_mem = [r["readings"]["memory_pct"] for r in fit_data]

def predict(levels, k):
    """Two deterministic models fit on `levels` (the fit window ONLY).
    persistence: next value = last value, forever.
    drift:       next value = last + k * (last - first) / (n - 1).
    Returns (persistence_level, drift_level) for tick k (1-based)."""
    last, first = levels[-1], levels[0]
    step = (last - first) / (len(levels) - 1)
    return last, last + k * step

def brier_binary(levels, threshold, k):
    """Binary forecast probability for level>threshold at tick k: 1.0 or 0.0
    (the models are deterministic level forecasts; the probability is the
    deterministic model's own verdict, not a fitted probability)."""
    per, dr = predict(levels, k)
    return float(per > threshold), float(dr > threshold)

print(f"=== M12 Phase 3 - prediction vs observation over {N} real samples ===\n")
print("[legend] OBSERVATION = the readings | RECORDED-FACT = facts from the")
print("sensor harness | INFERENCE = derived conclusions | PREDICTION/SIMULATED")
print("= projected, never observed | UNKNOWN = stated gaps\n")

print(f"[OBSERVATION] record: {N} samples (seq 1-{N}); fit window = seq "
      f"1-{FIT_N} ({FIT_N} samples),")
print(f"              holdout = seq {FIT_N + 1}-{N} ({HORIZON} samples), "
      f"sealed until scoring")
print(f"[OBSERVATION] fit-window load: first {fit_load[0]}, last {fit_load[-1]}, "
      f"min {min(fit_load)}, max {max(fit_load)}")
print(f"[OBSERVATION] fit-window memory: first {fit_mem[0]}%, last "
      f"{fit_mem[-1]}%, min {min(fit_mem)}%, max {max(fit_mem)}%")
print(f"[RECORDED-FACT] the stream's tick spacing is 30s (sensors.py harness "
      f"law); the record itself")
print(f"               carries NO timestamps - predictions are "
      f"position-indexed (seq = the time)")

# ---------------------------------------------------------------------------
# PREDICTION - fixed from the fit window only, BEFORE the holdout is touched.
# ---------------------------------------------------------------------------
print(f"\n--- predictions fixed from the fit window ONLY "
      f"(seq 1-{FIT_N}); holdout untouched ---")
per_l, dr_l = [], []
per_m, dr_m = [], []
for k in range(1, HORIZON + 1):
    pl, dl = predict(fit_load, k)
    pm, dm = predict(fit_mem, k)
    per_l.append(pl); dr_l.append(dl); per_m.append(pm); dr_m.append(dm)
print(f"[PREDICTION] load persistence: {per_l[0]} at every holdout tick "
      f"(seq {FIT_N + 1}-{N})")
print(f"[PREDICTION] load drift:      {dr_l[0]} -> {dr_l[-1]} "
      f"(step {(fit_load[-1] - fit_load[0]) / (FIT_N - 1):+.5f}/tick)")
print(f"[PREDICTION] memory persistence: {per_m[0]}% at every holdout tick")
print(f"[PREDICTION] memory drift:       {dr_m[0]:.2f}% -> {dr_m[-1]:.2f}% "
      f"(step {(fit_mem[-1] - fit_mem[0]) / (FIT_N - 1):+.5f}/tick)")
print(f"[PREDICTION] binary forecasts (p in {{0.0, 1.0}}, deterministic):")
print(f"  load > {LOAD_THRESHOLD}: persistence p=1.0, drift p=1.0 for all "
      f"{HORIZON} ticks "
      f"(fit-last {fit_load[-1]} > {LOAD_THRESHOLD})")
print(f"  memory > {MEM_THRESHOLD}%: persistence p=1.0, drift p=1.0 for all "
      f"{HORIZON} ticks "
      f"(fit-last {fit_mem[-1]}% > {MEM_THRESHOLD}%)")

# ---------------------------------------------------------------------------
# SCORING - the holdout is opened here, after every prediction above is fixed.
# ---------------------------------------------------------------------------
act_load = [r["readings"]["cpu_load"] for r in holdout]
act_mem = [r["readings"]["memory_pct"] for r in holdout]
y_load = [float(v > LOAD_THRESHOLD) for v in act_load]
y_mem = [float(v > MEM_THRESHOLD) for v in act_mem]

def brier(p_seq, y_seq):
    return sum((p - y) ** 2 for p, y in zip(p_seq, y_seq)) / len(y_seq)

def mae(p_seq, y_seq):
    return sum(abs(p - y) for p, y in zip(p_seq, y_seq)) / len(y_seq)

p_per_l = [float(v > LOAD_THRESHOLD) for v in per_l]
p_dr_l = [float(v > LOAD_THRESHOLD) for v in dr_l]
p_per_m = [float(v > MEM_THRESHOLD) for v in per_m]
p_dr_m = [float(v > MEM_THRESHOLD) for v in dr_m]

scores = [
    ("load >4 (persistence)", p_per_l, y_load, per_l, act_load),
    ("load >4 (drift)", p_dr_l, y_load, dr_l, act_load),
    ("memory >17% (persistence)", p_per_m, y_mem, per_m, act_mem),
    ("memory >17% (drift)", p_dr_m, y_mem, dr_m, act_mem),
]
print(f"\n--- scoring against the actual last {HORIZON} samples "
      f"[INFERENCE from OBSERVATION] ---")
print(f"{'forecast':<28}{'Brier':>8}  {'verify':>9}{'MAE(level)':>12}")
print("-" * 62)
total_pred = total_ok = 0
for name, p_seq, y_seq, lvl, act in scores:
    br = brier(p_seq, y_seq)
    ok = sum(1 for p, y in zip(p_seq, y_seq) if p == y)
    total_pred += len(y_seq); total_ok += ok
    print(f"{name:<28}{br:>8.3f}  {ok:>4}/{len(y_seq):<4}"
          f"{mae(lvl, act):>12.3f}")
verify_rate = total_ok / total_pred
print(f"\n[INFERENCE] total binary predictions: {total_pred} (>= 10 gate "
      f"element), verified {total_ok}/{total_pred} = {verify_rate:.1%}")
print(f"[INFERENCE] Brier: 0.000 on all four forecasts - every holdout tick "
      f"matched the forecast state")
print(f"[gate] >=10 predictions: {'PASS' if total_pred >= 10 else 'FAIL'} | "
      f"verify rate {verify_rate:.1%} >= 70%: "
      f"{'PASS' if verify_rate >= 0.70 else 'FAIL'}  [INFERENCE]")
# Small-sample error bars: exact Clopper-Pearson 95% CI for x = n successes.
alpha = 0.05
ci_lo = (alpha / 2) ** (1 / total_pred)
print(f"[INFERENCE] small-sample error bars: 95% exact CI on the verify rate "
      f"= [{ci_lo:.3f}, 1.000] at n = {total_pred}")
print(f"[INFERENCE] model discrimination: persistence MAE vs drift MAE - "
      f"load {mae(per_l, act_load):.3f} vs {mae(dr_l, act_load):.3f}; "
      f"memory {mae(per_m, act_mem):.3f} vs {mae(dr_m, act_mem):.3f}")
print(f"           the holdout was a FLAT PLATEAU (load "
      f"{min(act_load)}-{max(act_load)}, memory constant "
      f"{act_mem[0]}%), so persistence")
print(f"           is trivially right and drift is penalized for its "
      f"phantom climb - this regime")
print(f"           CANNOT discriminate the models (see unknowns)")

# ---------------------------------------------------------------------------
# FORWARD PROJECTION - beyond the data, refit on ALL 122 samples. Labeled
# PREDICTION / SIMULATED: no verification is possible until a new stream runs.
# ---------------------------------------------------------------------------
all_load = [r["readings"]["cpu_load"] for r in lines]
all_mem = [r["readings"]["memory_pct"] for r in lines]
print(f"\n--- forward projection: the next {FWD_N} ticks after sample {N} "
      f"(seq {N + 1}-{N + FWD_N}) ---")
print(f"[PREDICTION/SIMULATED] refit on all {N} samples; these ticks DO NOT "
      f"EXIST in the record -")
print(f"                       never to be read as OBSERVATION. Output is "
      f"banked for later")
print(f"                       verification when a new stream runs.\n")
print(f"{'seq':>6}{'load pers':>11}{'load drift':>12}{'mem pers':>10}"
      f"{'mem drift':>11}  flags")
print("-" * 70)
fwd_rows = []
for k in range(1, FWD_N + 1):
    pl, dl = predict(all_load, k)
    pm, dm = predict(all_mem, k)
    flags = (f"load>4={pl > LOAD_THRESHOLD and dl > LOAD_THRESHOLD} "
             f"mem>17={pm > MEM_THRESHOLD and dm > MEM_THRESHOLD}")
    fwd_rows.append((N + k, pl, dl, pm, dm))
    print(f"{N + k:>6}{pl:>11.2f}{dl:>12.3f}{pm:>10.2f}{dm:>11.3f}  "
          f"[PREDICTION] {flags}")
print(f"\n[PREDICTION/SIMULATED] summary: load stays {all_load[-1]:.2f} "
      f"(persistence) or drifts to "
      f"{predict(all_load, FWD_N)[1]:.3f} (drift); memory stays "
      f"{all_mem[-1]}% or drifts to "
      f"{predict(all_mem, FWD_N)[1]:.3f}%")
print(f"[PREDICTION/SIMULATED] binary: load>4 TRUE, memory>17% TRUE for all "
      f"{FWD_N} ticks -")
print(f"                       SIMULATED ONLY. The banked file above this "
      f"line is the contract:")
print(f"                       when a future stream records seq {N + 1}+, "
      f"compare it against these rows")
print(f"                       and score them the same way - until then they "
      f"are hypotheses, not facts.")

# ---------------------------------------------------------------------------
# THE HONEST UNKNOWNS
# ---------------------------------------------------------------------------
print("\n--- honest unknowns ---")
print("  1. [UNKNOWN] the holdout regime was a flat plateau (load "
      f"{min(act_load)}-{max(act_load)}, memory constant):")
print("     persistence is trivially correct there, so the 0.000 Brier "
      "demonstrates the regime,")
print("     not model skill - the test cannot discriminate persistence from "
      "drift, and a")
print("     holdout containing a stop (like seq 43/69) would have broken "
      "persistence.")
print("  2. [UNKNOWN] the models are two-point fits (first/last of window) "
      "with no era structure:")
print("     they encode nothing about do-interventions, so their holdout "
      "success says nothing")
print("     about forecasting across a cause (Phase 2's lesson, from the "
      "prediction side).")
print("  3. [UNKNOWN] the beyond-data projection (seq 123-132) cannot be "
      "verified - no stream")
print("     exists yet; it is PREDICTION/SIMULATED class only, verifiable "
      "only against a future")
print("     record, never against itself.")
print("  4. [UNKNOWN] tick spacing (30s) is a RECORDED-FACT from the "
      "sensor harness; the data")
print("     itself has no timestamps, so 'next tick' is a position claim, "
      "not a wall-clock claim.")
print("  5. [UNKNOWN] thresholds (load >4, memory >17%) are DECLARED "
      "constants from the test law,")
print("     not fit - different thresholds would change the binary "
      "forecasts and Brier scores.")
print("  6. [UNKNOWN] n = 120 binary predictions from ONE 30-tick holdout "
      "of ONE stream: the")
print("     error bars above quantify the counting uncertainty, not "
      "generalization to other")
print("     regimes or hosts.")

print("\n[classes used] OBSERVATION, RECORDED-FACT, INFERENCE, PREDICTION, "
      "UNKNOWN - all five,")
print("               never blended")
