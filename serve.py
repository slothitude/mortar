"""MORTAR fleet HTTP lane — stdlib-only server exposing the phrase walls.

Endpoints (port 8765):
  GET  /health -> {"ok": true, "agents": <n>, "domains": [...]}
  GET  /agents -> [{"domain": ..., "patches": <n pairs>}, ...]
  POST /ask    body {"text": str, "lane": "bm25"|"keyword" (default bm25),
                     "stitch": bool (default false)}
            -> {"domain": ..., "reply": ..., "stitched": ..., "stitch_seconds": ...}

Builds the Fleet once at startup and reuses it for every ask.

Run:  python serve.py
"""
import json
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import mortar
import stitcher

HOST = "0.0.0.0"
PORT = 8765

# Reply prefixes look like "[pylib·bm25 1.23] ...", "[pets] ...",
# "[kitchen·closed world] ...", "[no wall·bm25] ...", "[no wall] ..."
PREFIX_RE = re.compile(r"^\[([^\]]+)\]\s?")
MIDDOT = "·"


def parse_reply(reply: str):
    """Split a fleet reply into (domain, remainder). domain is None for
    no-wall misses or replies with no recognizable prefix."""
    m = PREFIX_RE.match(reply)
    if not m:
        return None, reply
    tag, rest = m.group(1), reply[m.end():]
    if tag.startswith("no wall"):
        return None, rest
    return tag.split(MIDDOT)[0], rest


def log(msg: str):
    print(msg, flush=True)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, code: int, payload):
        self.last_code = code
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):  # default logger writes to stderr; we log our own line
        pass

    def do_GET(self):
        t0 = time.perf_counter()
        path = self.path.split("?")[0]
        if path == "/health":
            self._send(200, {
                "ok": True,
                "agents": FLEET.size(),
                "domains": [ag.domain for ag in FLEET.agents],
            })
        elif path == "/agents":
            self._send(200, [
                {"domain": ag.domain, "patches": len(ag.pairs)}
                for ag in FLEET.agents
            ])
        else:
            self._send(404, {"error": "not found"})
        log(f"GET {path} -> {self.last_code} ({time.perf_counter() - t0:.3f}s)")

    def do_POST(self):
        t0 = time.perf_counter()
        path = self.path.split("?")[0]
        if path != "/ask":
            self._send(404, {"error": "not found"})
            log(f"POST {path} -> 404 ({time.perf_counter() - t0:.3f}s)")
            return

        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        raw = self.rfile.read(length) if length > 0 else b""
        try:
            body = json.loads(raw.decode("utf-8"))
            if not isinstance(body, dict):
                raise ValueError("body must be a JSON object")
        except (ValueError, UnicodeDecodeError) as e:
            self._send(400, {"error": f"bad JSON body: {e}"})
            log(f"POST /ask -> 400 bad json ({time.perf_counter() - t0:.3f}s)")
            return

        text = body.get("text")
        lane = body.get("lane", "bm25")
        stitch = body.get("stitch", False)
        if not isinstance(text, str) or not text.strip():
            self._send(400, {"error": "'text' must be a non-empty string"})
            log(f"POST /ask -> 400 bad text ({time.perf_counter() - t0:.3f}s)")
            return
        if lane not in ("bm25", "keyword"):
            self._send(400, {"error": "'lane' must be 'bm25' or 'keyword'"})
            log(f"POST /ask -> 400 bad lane ({time.perf_counter() - t0:.3f}s)")
            return
        if not isinstance(stitch, bool):
            stitch = bool(stitch)

        try:
            reply = FLEET.ask_bm25(text) if lane == "bm25" else FLEET.ask(text)
        except Exception as e:  # engine failure must not kill the lane
            self._send(500, {"error": f"fleet ask failed: {e}"})
            log(f"POST /ask -> 500 fleet error ({time.perf_counter() - t0:.3f}s)")
            return

        domain, remainder = parse_reply(reply)
        out = {
            "domain": domain,
            "reply": reply,
            "stitched": None,
            "stitch_seconds": None,
        }
        if stitch:
            try:
                smooth, dt = stitcher.smooth(remainder)
                out["stitched"] = smooth
                out["stitch_seconds"] = round(dt, 3)
            except Exception as e:  # stitcher down / timeout -> stay honest
                out["stitched"] = None
                out["stitch_seconds"] = None
                out["error"] = f"stitcher failed: {e}"

        self._send(200, out)
        log(f"POST /ask lane={lane} stitch={stitch} -> 200 domain={domain} "
            f"({time.perf_counter() - t0:.3f}s)")


FLEET = mortar.Fleet()

if __name__ == "__main__":
    log(f"[mortar-serve] fleet ready: {FLEET.size()} agents "
        f"({', '.join(ag.domain for ag in FLEET.agents)})")
    log(f"[mortar-serve] listening on {HOST}:{PORT}")
    try:
        HTTPServer((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        sys.exit(0)
