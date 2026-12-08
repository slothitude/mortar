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
