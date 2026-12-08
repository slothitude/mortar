# MORTAR client — 30-second integration

Mortar is a fleet of tiny "phrase walls": each domain's knowledge is compressed into
short learned phrase patches, and a question is answered by whichever wall fires on it.
The thesis is **attention is the semantic search** — no embeddings, no model call,
just the patch that the question attends to, over one plain HTTP request.

## Start the server

On the host that owns the walls (currently **Rog**, 192.168.0.52):

```
cd C:\Users\aaron\mortar
python serve.py        # builds the fleet once, then binds 0.0.0.0:8765
```

Any machine on the LAN can then hit `http://<that host>:8765`. The python client
defaults to `192.168.0.33` — pass `--host` / the `host=` kwarg when the server
lives elsewhere.

## Ask it

curl one-liner:

```
curl -s http://192.168.0.52:8765/ask -H "Content-Type: application/json" -d '{"text":"encode bytes to base64"}'
```

Python (stdlib only — `client.py` has no dependencies):

```python
from client import ask

out = ask("encode bytes to base64")        # lane="bm25"|"keyword", stitch=False
print(out["reply"])                        # raw wall line
# ask("...", stitch=True) -> out["stitched"] is the smoothed plain-English line
```

CLI:

```
python client.py "encode bytes to base64"          # prints the reply (stitched line if present)
python client.py --stitch "encode bytes to base64"
python client.py --agents                          # prints the domains
python client.py --host 127.0.0.1 --lane keyword "question"
```

Errors surface as `MortarError` (a `RuntimeError`) with a hint to start
`python serve.py`; the connect timeout is 3s so a dead lane fails fast.

## Reply shapes

`POST /ask` (`{"text": ..., "lane": "bm25"|"keyword", "stitch": bool}`) returns:

Domain hit:

```json
{"domain": "pylib",
 "reply": "[pylib·bm25 1.23] use base64.b64encode ...",
 "stitched": null, "stitch_seconds": null}
```

No wall answered:

```json
{"domain": null,
 "reply": "[no wall·bm25] ...",
 "stitched": null, "stitch_seconds": null}
```

With `"stitch": true`, `stitched` is the smoothed plain-English line (and
`stitch_seconds` its cost); if the stitcher is down, `stitched` stays `null` and
an `error` key explains why — still HTTP 200. HTTP 400 = bad body, 500 = fleet
failure (JSON `{"error": ...}` on both).

Also available: `GET /health` → `{"ok": true, "agents": n, "domains": [...]}`;
`GET /agents` → `[{"domain": ..., "patches": n}, ...]`.

## Honest silence — read this before integrating

A reply starting `"[no wall"` (`domain == null`) means **unanswered**, not broken.
Treat it as a valid "I don't know": fall back, move on, or report it as such.
Never retry-loop on it, never raise an error on it, never treat it as a failure
of the lane. Silence is data.
