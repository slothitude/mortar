# MORTAR bridge runtime verification — godot/mortar_client.gd (headless Godot, Rog)

Date: 2026-12-08 · Target: `MortarClient` (`class_name MortarClient`) in `C:\Users\aaron\mortar\godot\mortar_client.gd` (READ-ONLY, unmodified) · Server: Mortar on Lappy `192.168.0.33:8765`

## Preconditions

- **Godot binaries found on Rog:**
  - `C:\Users\aaron\Godot\Godot_v4.6.1-stable_win64_console.exe` (4.6.1 stable, official)
  - `C:\Users\aaron\godot-adk-graph-editor\test_env\Godot_v4.7.1-stable_win64_console.exe` (4.7.1 stable, official)
  - Note: `where godot` resolves to `C:\Users\aaron\Godot\godot.bat`, which points at the 4.7.1 **GUI** exe (no stdout). Console exes were used so output is capturable.
- **Server reachability (curl from Rog):** `GET /agents` → HTTP 200, JSON list; `POST /ask {"text":"the dog needs a walk"}` → HTTP 200, `domain: "pets"`. Server is live.

## Harness files created

- `C:\Users\aaron\mortar\godot\test_mortar.gd` — extends SceneTree, preloads mortar_client.gd by path, runs 3 checks (agents / ask / negative ask), quits with exit code.
- `C:\Users\aaron\mortar\godot\project.godot` — minimal `config_version=5` project shell required by `--path` (script-mode law: `--script` needs a project dir).

## Command used

```
"C:/Users/aaron/Godot/Godot_v4.6.1-stable_win64_console.exe" --headless --path C:/Users/aaron/mortar/godot --script test_mortar.gd
```

(cross-checked with the 4.7.1 console exe; identical command, same output)

## Output — Godot 4.6.1 (exit code 0)

```
Godot Engine v4.6.1.stable.official.14d19694e - https://godotengine.org

=== MORTAR VERIFY start (192.168.0.33:8765, godot 4.6.1-stable (official)) ===
[AGENTS] count=17 pets_present=true
[AGENTS] domains: battery, campsite, circuits, cooking, drone-battery-pack-wont, electronics, firstaid, garage, git, kitchen, laundry, music, pets, photo, pylib, solar, workshop
PASS agents: 17 domains, 'pets' present
[ASK] ok=true domain='pets'
[ASK] reply: [pets·bm25 -5.11] The dog is pacing by the door and clearly overdue a walk — keep the lead short near the road and let him sniff along the way; wipe muddy paws off at the mat before he gets to the carpet.
[ASK] stitched: ''
PASS ask: ok=true domain=pets
[ASK-NEG] ok=false reply='cannot reach Mortar at 127.0.0.1:9 (HTTPRequest result 13) — start it on that host with `python serve.py`'
PASS ask-fail: unreachable host -> ok=false, error rides in reply
=== MORTAR VERIFY end ===
VERDICT: PASS
EXIT_CODE=0
```

## Output — Godot 4.7.1 (exit code 0)

Identical output (banner `v4.7.1.stable.official.a13da4feb`); same three PASS lines, `VERDICT: PASS`, `EXIT_CODE=0`.

## Verdict

**PASS** — `MortarClient.ask()` and `MortarClient.agents()` work unchanged, in-script, headless, on both Godot 4.6.1 and 4.7.1. The live server returns domain `pets` for "the dog needs a walk", and the unreachable-host fail path returns the documented `ok=false` shape with the error in `reply`.

## Friction found in mortar_client.gd for headless script mode

1. **No headless friction — zero adaptation needed.** In `--script` mode with a script that `extends SceneTree`, `Engine.get_main_loop()` IS that SceneTree, so the client's hard guard (`main_loop is SceneTree`) passes and its HTTPRequest node attaches to root and runs fine in `--headless`.
2. **Two harness-side requirements** (client-side, not client bugs): the `--script` must extend `MainLoop`/`SceneTree` (Godot script-mode law), and `--path` needs a `project.godot` to exist.
3. **class_name is not registered in script mode** — no editor scan, so `MortarClient.ask(...)` by global name would fail outside the editor. The harness preloads by path (`preload("res://mortar_client.gd")`). A caveat for any future script-mode consumers.
4. **Default host is stale for this deployment:** both `ask()` and `agents()` default `host = "192.168.0.52"` (Rog itself), but Mortar lives on Lappy `192.168.0.33`. Callers must pass `host` explicitly or they silently hit Rog and fail. Worth fixing at the call sites (client is read-only here).
5. **`agents()` has no failure signal in its return value:** on unreachable host / non-JSON it returns an empty `PackedStringArray` with only a `push_warning` — indistinguishable from a 0-domain fleet. `ask()` has a proper `ok=false` shape; `agents()` does not.
6. **Domain count is 17, not 16** as briefed: the fleet has grown (`drone-battery-pack-wont` among the extras; `git`/`pylib` carry 3227/1419 patches). `pets` is present; the brief's "16-domain list" no longer matches the live server.
