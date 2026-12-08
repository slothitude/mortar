# MORTAR fleet deployment — Lappy (192.168.0.33), 2026-12-08

Deployed by a subagent per deploy work-order. Rog mortar files untouched (copy-only).

## What was copied to Lappy

Target: `/home/aaron/mortar/` on Lappy (created).

| Lappy path | source (Rog) |
|---|---|
| `/home/aaron/mortar/mortar.py` | `C:\Users\aaron\mortar\mortar.py` |
| `/home/aaron/mortar/serve.py` | `C:\Users\aaron\mortar\serve.py` |
| `/home/aaron/mortar/stitcher.py` | `C:\Users\aaron\mortar\stitcher.py` |
| `/home/aaron/mortar/agents/*.seed.json` (12) | `C:\Users\aaron\mortar\agents\` |
| `/home/aaron/mortar/agents/*.seed.sqlite` (12 walls) | `C:\Users\aaron\mortar\agents\` |

Copied via scp (dir `agents/` wholesale — every file in it is a `.seed.json` or
`.seed.sqlite`, so no other patterns were swept in). Skipped by design:
`__pycache__/`, `fixtures/`, and every other `.py` (bench, bus, client, coverage,
gate_prototype, godot_miner, miner, mortar_scale, react, sweep, tev1_data) plus
root `wall.sqlite` and the docs.

All 12 walls shipped prebuilt; mortar.py only rebuilds a wall if its sqlite is
missing, so no rebuild happened on Lappy.

## Llama-swap check (stitcher path)

`ss -tln | grep 8180` on Lappy → `LISTEN 0 4096 *:8180` — llama-swap is up, so
stitcher's `http://192.168.0.33:8180` (MODEL qwen35-4b) resolves from Lappy.
Stitch-off requests never touch it; stitch-on requests 404-fallback gracefully
in serve.py if the model is cold.

## How to restart the server on Lappy (one command)

```bash
sshpass -p '7243' ssh aaron@192.168.0.33 "pkill -f 'python3 serve.py'; cd /home/aaron/mortar && nohup python3 serve.py > /home/aaron/mortar/serve.log 2>&1 < /dev/null & disown; sleep 2; curl -s 127.0.0.1:8765/health"
```

(pkill first kills any stale instance; `< /dev/null` + disown so the ssh session
returns immediately instead of hanging on the nohup'd child's descriptors.)

## Verification outputs (2026-12-08)

Lappy local health (`curl -s 127.0.0.1:8765/health`):

```json
{"ok": true, "agents": 12, "domains": ["campsite", "cooking", "electronics", "firstaid", "garage", "kitchen", "laundry", "music", "pets", "photo", "pylib", "workshop"]}
```

Fleet path from Rog (`curl -s http://192.168.0.33:8765/health`): same JSON as above.

Real fleet ask from Rog (`python C:\Users\aaron\mortar\client.py "the dog needs a walk"` —
client.py defaults to host 192.168.0.33):

```
[pets·bm25 -5.11] The dog is pacing by the door and clearly overdue a walk — keep the lead short near the road and let him sniff along the way; wipe muddy paws off at the mat before he gets to the carpet.
```

serve.py process on Lappy: PID 108664 (`python3 serve.py`), log at
`/home/aaron/mortar/serve.log`.

## Caveats

- **nohup process — dies on reboot** (and if someone kills it). A systemd user
  unit is future work, not part of this deployment.
- CPU footprint is idle-light (stdlib HTTP server, SQLite keyed reads); a few
  test asks were the only load. Llama.cpp bench lane untouched — no GPU, no
  systemd, no docker touched on Lappy.
- Anything outside `/home/aaron/mortar/` on Lappy was not modified.


---

## REFRESH 2026-12-08 (engine V5 + new walls + audit endpoint)

Server had gone stale (deployed before the V5 anchor, the battery/circuits/solar/git
walls, and the audit endpoint). Refreshed from Rog by scp, Rog sources untouched
(copy-only). Nothing outside /home/aaron/mortar/ on Lappy was modified; no systemd,
no docker, no GPU touched.

### Files copied Rog -> Lappy (/home/aaron/mortar/)

- mortar.py, serve.py, stitcher.py, audit.py, ledger.py, bus.py, react.py, client.py, bench.py
- agents/*.seed.json + agents/*.sqlite (16 walls: battery, campsite, circuits, cooking,
  electronics, firstaid, garage, git, kitchen, laundry, music, pets, photo, pylib,
  solar, workshop)
- data/tev1_train.jsonl, data/tev1_val.jsonl
- Skipped by design: fixtures/, __pycache__/, *.log

### Restart (kill by PID -- NOT pkill: pkill -f 'python3 serve.py' matches the ssh
wrapper's own cmdline and kills the session; this bit us this refresh)

```bash
pgrep -f 'python3 serve.py'        # note the pids
kill <pids>
cd /home/aaron/mortar && nohup python3 serve.py > /home/aaron/mortar/serve.log 2>&1 < /dev/null & disown; sleep 2
```

### Verification outputs (2026-12-08)

`python C:\Users\aaron\mortar\client.py --agents` -> 16 domains:
battery, campsite, circuits, cooking, electronics, firstaid, garage, git, kitchen,
laundry, music, pets, photo, pylib, solar, workshop

`python C:\Users\aaron\mortar\client.py "the dog needs a walk"`:

```
[pets·bm25 -5.11] The dog is pacing by the door and clearly overdue a walk — keep the lead short near the road and let him sniff along the way; wipe muddy paws off at the mat before he gets to the carpet.
```

Audit ask via curl:

```
curl -s http://192.168.0.33:8765/ask -H "Content-Type: application/json" -d '{"text":"encode bytes to base64","audit":true}'
```

-> domain pylib; response includes "audit": true as an array with 60 entries
   (first entry: {"etype": "question", "note": "ask: 'encode bytes to base64'",
   "based_on": 0}).

Health (`curl -s http://192.168.0.33:8765/health`): {"ok": true, "agents": 16,
"domains": [battery, campsite, circuits, cooking, electronics, firstaid, garage,
git, kitchen, laundry, music, pets, photo, pylib, solar, workshop]}

## Teacher tunnel (12-08)
Qwen4 teaching from Rog needs the Lappy Qwen4 server forwarded:
`ssh -N -L 8201:127.0.0.1:8201 aaron@192.168.0.33` (background, stays up while teaching).
Better: run teaching on Lappy itself, where 127.0.0.1:8201 is native (serve.py already lives there).

---

## REFRESH 2026-12-08 (full build + new GET /tense endpoint)

Second refresh same day: the whole current build now lives on Lappy (previously
only the engine subset was shipped). Serves the 24/7 growth loop. One source
edit was allowed and made: serve.py gained `GET /tense`; every other Rog file
was copied read-only. Nothing outside /home/aaron/mortar/ on Lappy was
modified; no systemd, no docker, no GPU touched (the 8180 llama-server was
left running, untouched).

### serve.py addition (STEP 1a)

- `GET /tense?q=<question>` -> `{"tense": ..., "via": ..., "answer": ...}`
  running `tense.route(question)` (tense.py imported read-only).
- `q` parsed defensively via `urllib.parse.parse_qs(urlsplit(...))`
  `keep_blank_values=True`, stripped; missing or empty `q` -> 400
  `{"error": "missing required query param 'q' — GET /tense?q=<question>"}`.
  Router exception -> 500 (lane stays alive). Everything else in serve.py
  unchanged.
- Local Rog pre-check before deploy (port 8765 free, test server killed after):
  both verification questions returned the same JSON as Lappy, and `/tense`
  / `/tense?q=` both 400'd.

### Files copied Rog -> Lappy (/home/aaron/mortar/)

Modules (29): mortar.py, tense.py, serve.py, stitcher.py, teacher.py,
audit.py, ledger.py, bus.py, records.py, relationships.py, mc.py, mc_bench.py,
calibration.py, neurion.py, intervention.py, appetite.py, compose.py, bench.py,
sweep.py, coverage.py, bench_collision.py, gate_prototype.py, client.py,
edge_miner.py, miner.py, c_miner.py, godot_miner.py, java_miner.py
- agents/*.seed.json (17) + agents/*.seed.sqlite (17 walls, incl. git,
  battery, circuits, solar, pylib, drone-battery-pack-wont)
- data/*.jsonl (6): appetite_work_orders, calibration_scenarios, mined_edges,
  relationship_records, tev1_train, tev1_val
- Skipped by design: fixtures/, __pycache__/ (cleared stale Lappy bytecode
  first), *.log, taught/. Root wall.sqlite, mortar_scale.py, react.py,
  governance.py, tev1_data.py, operator_miner.py, docs not in the work-order
  list (react.py already on Lappy from the earlier refresh, so bench.py
  imports resolve).

### Restart (kill by PID -- NOT pkill)

`pgrep -f 'python3 serve.py'` matches the ssh wrapper's own bash too, so each
pid is filtered by `ps -o comm=` and only the python3 one is killed:

```bash
for pid in $(pgrep -f "python3 serv[e].py"); do c=$(ps -o comm= -p $pid | tr -d " ");
  [ "$c" = "python3" ] && kill $pid; done
cd /home/aaron/mortar && nohup python3 serve.py > /home/aaron/mortar/serve.log 2>&1 < /dev/null & disown; sleep 4
```

Killed old PID 143546 (two bash wrappers correctly skipped); new serve.py
PID 181027, log /home/aaron/mortar/serve.log.
Startup: `[mortar-serve] fleet ready: 17 agents (...)` + `listening on 0.0.0.0:8765`.

### Verification outputs (2026-12-08, all from Rog)

`python C:\Users\aaron\mortar\client.py --agents` -> 17 domains:
battery, campsite, circuits, cooking, drone-battery-pack-wont, electronics,
firstaid, garage, git, kitchen, laundry, music, pets, photo, pylib, solar,
workshop

`curl "http://192.168.0.33:8765/tense?q=what+if+I+connect+another+appliance+to+my+solar+setup"`:

```json
{"tense": "future", "via": "monte-carlo", "answer": "[SIMULATED] P(outcome) = 74.7% (1493/2000 counterfactual worlds, seed 42; observed history untouched) | path0: solar.cloud cover -weakens-> solar.panel output -generates-> solar.charge controller -supplies-> solar.appliance priority -competes-with-> battery.charging -supplies-> circuit.load | ... top failure 412x [evidence-anchored] solar.panel output -generates-> solar.charge controller"}
```

`curl "http://192.168.0.33:8765/tense?q=what+happened+to+the+tyre"`:

```json
{"tense": "past", "via": "ledger", "answer": "[past] 3 recorded event(s), order = log position: tyre: removed (#0) -> seated (#1) -> tightened (#2)"}
```

`POST /ask {"text":"encode bytes to base64","audit":true}` -> HTTP 200,
domain pylib, `"audit"` present as an array of 60 entries (first:
`{"etype": "question", "note": "ask: 'encode bytes to base64'", "based_on": 0}`).

`curl http://192.168.0.33:8765/appetite` -> `{"work_orders": [], "status": {}}`
(pending pool empty; confirmed candidates drain, so an empty emit is healthy).

### Caveats

- Same as before: nohup process dies on reboot; systemd unit is future work.
- teacher.py / bench.py / sweep.py / coverage.py / gate_prototype.py are
  copied but are NOT wired into serve.py — they run standalone on Lappy
  (python3 teacher.py etc.); react.py / mortar_scale.py are not in this
  refresh's file list (react.py present from the earlier refresh; mortar_scale
  would be needed only if coverage.py is run on Lappy).
- The stale nohup'd wrapper bash (pid 143545) from the earlier deploy may
  linger on Lappy; harmless, the python3 child it owned is gone.


## REFRESH 2026-12-09 (tev1 verifier wire — M3 to the gate)

Full build refresh to /home/aaron/mortar/ (61 .py files, 26 agent seeds +
sqlite, data/*.jsonl) plus two new pieces:

- `verify_serve.py` (NEW, repo + Lappy): the tev1 verifier service —
  Qwen2.5-0.5B-Instruct + the trained LoRA adapter (/opt/tev1-train/out/
  tev1_lora, sha256 9d2646b7…), ssa-train-venv python (torch 2.15+cu132 /
  transformers 5.24 / peft 0.22), port 8766 bound to 127.0.0.1. **CPU-only by
  design**: fp32 on the CPU, ~2 GB RAM, 0.5-1.2 s per greedy 8-token call —
  it never opens a CUDA context, so the GPU law is untouched (no contention
  with the llama-swap residents; the card is not even read). Prompt is
  byte-for-byte the training template (tev1_sft.jsonl system row + the
  `ASK:/CANDIDATES:` user block); greedy 8-token decode, verdict
  prefix-matched to the enum, no-prefix -> UNKNOWN with the raw text in the
  note. evidence_class always "INFERENCE".
- `serve.py` (WIRED): TEV1 VERIFIER WIRE in the /ask handler. Consults
  http://127.0.0.1:8766/verify when the reply is an honest silence OR the
  gate's decision is not clean — the winner's coverage in [0.5,
  COVERAGE_GATE] (the bench known_bug coverages: splinter 0.50, tent 0.60,
  toaster 0.50, mower 0.75). The consult verifies the gate's DECISION UNIT
  (the winner as a single-candidate block — every training row verifies one
  candidate; rank is never compared across walls). The verdict is APPENDED as
  {"verifier": {"verdict": ..., "evidence_class": "INFERENCE"}} — never
  applied; every existing shape unchanged; verifier down -> silent degrade
  (no "verifier" key).

Restart: serve.py 181027 -> 314386 (ps -o comm= filter, no self-match);
verify_serve.py started under the venv (nohup, log /home/aaron/mortar/
verify.log, pid 314673).

### Verification outputs (from Rog)

- `python client.py --agents` -> 26 domains (astroid-swe … workshop; 9 new
  swe/tierc walls rode the refresh).
- `GET /tense?q=will the drone battery survive the trip` -> {"tense":
  "future", "via": "monte-carlo", "answer": "[SIMULATED] P(outcome) = 90.1%
  (1803/2000 counterfactual worlds, seed 42) | path0: circuit.overload
  -cuts-> battery.charging -trips-> battery.disconnecting …"}.
- `GET /neurion` -> {"events": 5, "strengths": [], "state": "persisted"}
  (events > 0; strengths empty — no pair has 3+ observations yet).
- `POST /ask {"text":"the mower will not start"}` -> domain tierc-sqlfluff-swe
  (the refreshed build's bm25 PASS: sqlfluff `__init__*edit` rank -12.55 /
  coverage 0.75 — the mower-class cross-domain hit the old build refused via
  the V5 anchor), `"verifier": {"verdict": "UNKNOWN", "evidence_class":
  "INFERENCE"}` — the consult fired (boundary-band winner) and the trained
  verifier REFUSED TO ENDORSE the hallucination.
- Wire paths: "I stepped on a splinter" (floor-band 0.50, gate-admitted) ->
  verifier VERIFIED; "xylophone quantum falafel" (refusal, zero candidates)
  -> verifier UNKNOWN; "encode bytes to base64" (clean 1.0-coverage pass) ->
  NO verifier key (no consult). Verifier down -> ask still answers, no
  "verifier" key (degrade tested live).

### Honest failure — the mower REJECTED is not reproducible

The plan's expected mower verdict (REJECTED, per the bench anti-hallucination
gate) does not reproduce on the deployed adapter under the canonical training
prompt. Evidence, all measured on Lappy:

- The adapter's own training eval already shows it: the staged
  /opt/tev1-train/data/tev1_sft.jsonl has 8 bench rows and the canonical
  mower row (`ASK: the mower will not start` + `[wall=pylib]
  logging-config*start | rank=-7.29 | coverage=0.75` -> REJECTED) scores
  FAIL VERIFIED at eval time — train.log's "bench gate: 7/4 (must be 4/4)"
  is 7/8 with that row failing. The row that PASSES REJECTED uses a
  DIFFERENT format: a truncated system row ("You are tev1, MORTAR's lookup
  verifier.") — a staging artifact, not the line-1 template.
- Service self-test (canonical format): 3/4 bench hard cases — splinter /
  tent / toaster VERIFIED, mower VERIFIED (want REJECTED).
- Variant probes: full-system + any mower/pylib candidate -> VERIFIED or
  UNKNOWN, never REJECTED; REJECTED IS reachable on trained wrong_action
  shapes ("the water filter needs handling" + water filter*rinse ->
  REJECTED), so the REJECTED head is alive — the mower anti-hallucination
  specifically was not learned under the canonical system prompt.
- Consequence chosen: the wire reports the honest verdict. On the live
  mower consult the verifier says UNKNOWN (non-endorsement) — a weaker but
  truthful anti-hallucination signal than the gate's REJECTED target.
  Payload design notes: sending all top-8 candidates is OOD (every training
  row is single-candidate) and the model ENDORSES the wrong cross-domain hit
  (VERIFIED) — hence the single-candidate decision-unit shape.

### Caveats

- Both services are nohup processes; they die on reboot (systemd is future
  work, unchanged from the standing caveat).
- The verifier consult adds ~0.5-1.2 s to refusal/ambiguous asks only.
- /opt/tev1-train/ untouched (adapter stays where training left it;
  verify_serve reads it via TEV1_ADAPTER env override if it moves).
