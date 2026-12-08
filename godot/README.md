# MORTAR for Godot — `mortar_client.gd`

Copy `mortar_client.gd` into any folder of your Godot 4 project. It registers a global class
`MortarClient` — no autoload, no scene changes, no dependencies.

Ask Mortar with `await` from inside an async func (never blocks the main thread):

```gdscript
func on_player_question(text: String) -> void:
    var out: Dictionary = await MortarClient.ask(text, true)  # stitch=true -> plain English
    if out.ok:
        npc_say(out.stitched if out.stitched != "" else out.reply)
    else:
        push_warning(out.reply)  # on ok=false, `reply` holds the error message
```

The reply is normalized to `{ok: bool, domain: String, reply: String, stitched: String}`.
`domain` is the wall that answered (`"pylib"`, `"pets"`, ...); `reply` is the raw wall line
(`"[pylib·bm25 1.23] use base64.b64encode ..."`); `stitched` is the smoothed plain-English
line when you passed `stitch=true`, else `""` (also `""` when the stitcher is down).

**Honest silence:** when no wall knows, `domain == ""` and `reply` starts `"[no wall"` with
`ok` still true — that is a valid "I don't know", not an error. Fall back, move on, never
retry-loop it.

Also: `var domains: PackedStringArray = await MortarClient.agents()` lists wall domains
(empty array = lane down, warning pushed). Defaults target the Mortar host — currently
**Rog (192.168.0.52:8765)**, started there with `python serve.py` in `C:\Users\aaron\mortar\`.

Status: syntax-checked against Godot 4 docs, **not runtime-verified — first Godot run is the gate**.
