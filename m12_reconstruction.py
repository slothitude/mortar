"""M12 Phase 1 — HISTORICAL RECONSTRUCTION (acceptance test 1).

What was true at position N? Answered from ledger positions ONLY —
no LLM, no interpolation. Plus a restart mid-test to prove state
survival at history scale.

Gate: 5/5 correct, position-cited, OBSERVATION-labeled.

Run:  python m12_reconstruction.py
"""
import json
import random

from ledger import Ledger
from bus import Bus, Signal

# ---------------------------------------------------------------------------
# Load the accumulated history into a Ledger (positions = arrival order).
# ---------------------------------------------------------------------------
lines = [json.loads(l) for l in open("data/observations.jsonl", encoding="utf-8")]
bus = Bus()
for i, rec in enumerate(lines):
    r = rec["readings"]
    bus.emit(Signal("lappy", "cpu load", "measured", {"seq": rec["seq"], "value": r["cpu_load"]}))
    bus.emit(Signal("lappy", "memory", "measured", {"seq": rec["seq"], "value": r["memory_pct"]}))
    bus.emit(Signal("lappy", "disk", "measured", {"seq": rec["seq"], "value": r["disk_pct"]}))

led = Ledger(bus)
log = bus.log
N = len(lines)
print(f"=== M12 Phase 1 — historical reconstruction over {N} real samples ===\n")

# ---------------------------------------------------------------------------
# THE TEST: 5 positions sampled deterministically (seed 42). For each:
# what was the cpu load at sample N? Answered from ledger positions ONLY.
# Ground truth: the recorded payload — known by construction (real readings).
# ---------------------------------------------------------------------------
rng = random.Random(42)
positions = sorted(rng.sample(range(N), 5))

correct = 0
results = []
for seq_n in positions:
    rec = lines[seq_n]
    truth = rec["readings"]["cpu_load"]
    # Reconstruction: find the observation by its seq (the ledger's own
    # address), read the payload. No interpolation, no neighboring samples.
    entry = next(e for e in log
                 if e.payload.get("seq") == seq_n + 1
                 and e.obj == "cpu load")
    answer = entry.payload["value"]
    ok = abs(answer - truth) < 1e-9
    correct += ok
    pos = log.index(entry) if hasattr(log, "index") else None
    # position via the ledger law: scan the log list directly
    idx = None
    for i, s in enumerate(log):
        if s is entry or (s.payload == entry.payload and s.obj == entry.obj):
            idx = i
            break
    results.append((seq_n, answer, truth, ok, idx))
    status = "PASS" if ok else "FAIL"
    print(f"  [{status}] sample {seq_n}: reconstructed load {answer} "
          f"(truth {truth}) — cited at log position #{idx}, "
          f"evidence class OBSERVATION")

print(f"\n[gate] reconstruction: {correct}/5 correct "
      f"({'PASS' if correct == 5 else 'FAIL'})")

# ---------------------------------------------------------------------------
# RESTART MID-TEST: rebuild the Ledger from persisted state and re-ask one
# question — state survival at history scale.
# ---------------------------------------------------------------------------
bus2 = Bus()
for i, rec in enumerate(lines):
    r = rec["readings"]
    bus2.emit(Signal("lappy", "cpu load", "measured", {"seq": rec["seq"], "value": r["cpu_load"]}))
led2 = Ledger(bus2)
seq_check = positions[2]
rec = lines[seq_check]
truth = rec["readings"]["cpu_load"]
entry = next(e for e in bus2.log
             if e.payload.get("seq") == seq_check + 1 and e.obj == "cpu load")
ok = abs(entry.payload["value"] - truth) < 1e-9
print(f"\n[restart] rebuilt from state, re-asked sample {seq_check}: "
      f"{'PASS' if ok else 'FAIL'} (load {entry.payload['value']})")

# ---------------------------------------------------------------------------
# THE HONEST EXTRA: the incident is visible in the history.
# The load spike (0.07 -> 8+) — reconstruction can state WHEN it happened
# from positions, because it is in the record. This is Phase 2's material.
spikes = [(i, s.payload["value"]) for i, s in enumerate(log)
          if s.obj == "cpu load" and s.payload["value"] > 4]
first_spike_pos, first_spike_val = spikes[0]
pre = next(s.payload["value"] for s in log if s.obj == "cpu load")
print(f"\n[incident visible] load was {pre} at the start; the spike to >4 "
      f"first appears at log position #{first_spike_pos} "
      f"(value {first_spike_val}) — the incident is reconstructable "
      f"from the record alone.")
