"""MORTAR client — ask the phrase-wall fleet over HTTP. Stdlib only, no deps.

Library:
    from client import ask
    out = ask("encode bytes to base64")
    # {"domain": "pylib", "reply": "[pylib·bm25 1.23] ...", "stitched": None, ...}

CLI:
    python client.py "encode bytes to base64"
    python client.py --stitch "encode bytes to base64"
    python client.py --agents
    python client.py --host 127.0.0.1 --lane keyword "question"

Honest silence: a reply starting "[no wall" (domain is None) means no wall
answered. That is a valid answer ("unanswered"), never an error.
"""
from __future__ import annotations

import argparse
import http.client
import json
import socket
import sys

DEFAULT_HOST = "192.168.0.33"
DEFAULT_PORT = 8765
CONNECT_TIMEOUT = 3.0  # seconds; fail fast when the lane is down


class MortarError(RuntimeError):
    """Mortar is unreachable, or answered with an HTTP/JSON error."""


def _open(host, port, timeout):
    """Connect fast (CONNECT_TIMEOUT) so a dead lane reports in ~3s, then hand
    the socket a full read budget for the actual ask."""
    try:
        sock = socket.create_connection((host, port), timeout=CONNECT_TIMEOUT)
    except OSError as e:
        raise MortarError(
            f"cannot reach Mortar at {host}:{port} ({type(e).__name__}: {e})"
            f" — start it on that host with `python serve.py`"
        ) from None
    sock.settimeout(timeout)
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    conn.sock = sock  # reuse the fast-connected socket for the request
    return conn


def _request(conn, method, path, body=None, headers=None):
    """One request/response, JSON-decoded; raises MortarError on anything odd."""
    try:
        conn.request(method, path, body=body, headers=headers or {})
        resp = conn.getresponse()
        raw = resp.read()
    except (OSError, http.client.HTTPException) as e:
        raise MortarError(
            f"Mortar at {conn.host}:{conn.port} dropped the lane "
            f"({type(e).__name__}: {e}) — is `python serve.py` still running?"
        ) from None
    try:
        out = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        raise MortarError(
            f"Mortar answered HTTP {resp.status} with non-JSON ({e}): {raw[:200]!r}"
        ) from None
    if resp.status != 200:
        msg = out.get("error", "") if isinstance(out, dict) else ""
        raise MortarError(f"Mortar error (HTTP {resp.status}): {msg or 'no detail'}")
    return out


def ask(text, lane="bm25", stitch=False, host=DEFAULT_HOST, port=DEFAULT_PORT, timeout=30):
    """Ask the fleet one question.

    Returns serve.py's parsed JSON dict:
      {"domain": str|None, "reply": str,
       "stitched": str|None, "stitch_seconds": float|None}
    domain is None when no wall answered (reply starts with "[no wall").
    Raises MortarError (a RuntimeError) if the lane is down or errors.
    """
    if not isinstance(text, str) or not text.strip():
        raise MortarError("text must be a non-empty string")
    if lane not in ("bm25", "keyword"):
        raise MortarError("lane must be 'bm25' or 'keyword'")
    body = json.dumps({"text": text, "lane": lane, "stitch": bool(stitch)}).encode("utf-8")
    conn = _open(host, port, timeout)
    try:
        out = _request(conn, "POST", "/ask", body=body,
                       headers={"Content-Type": "application/json"})
    finally:
        conn.close()
    if not isinstance(out, dict) or "reply" not in out:
        raise MortarError(f"unexpected reply shape from Mortar: {out!r}")
    return out


def agents(host=DEFAULT_HOST, port=DEFAULT_PORT, timeout=10):
    """List the fleet: [{"domain": str, "patches": int}, ...]."""
    conn = _open(host, port, timeout)
    try:
        out = _request(conn, "GET", "/agents")
    finally:
        conn.close()
    if not isinstance(out, list):
        raise MortarError(f"unexpected /agents shape from Mortar: {out!r}")
    return out


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="client.py", description="ask the MORTAR phrase-wall fleet over HTTP")
    p.add_argument("question", nargs="?", help="what to ask the fleet")
    p.add_argument("--stitch", action="store_true",
                   help="also smooth the raw wall line into plain English")
    p.add_argument("--agents", action="store_true", help="list domains and exit")
    p.add_argument("--host", default=DEFAULT_HOST, help=f"default {DEFAULT_HOST}")
    p.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"default {DEFAULT_PORT}")
    p.add_argument("--lane", choices=("bm25", "keyword"), default="bm25")
    p.add_argument("--timeout", type=float, default=30.0)
    args = p.parse_args(argv)

    try:
        if args.agents:
            for a in agents(args.host, args.port, args.timeout):
                print(a["domain"])
            return 0
        if not args.question:
            p.error("give a question, or --agents")
        out = ask(args.question, lane=args.lane, stitch=args.stitch,
                  host=args.host, port=args.port, timeout=args.timeout)
        print(out.get("stitched") or out.get("reply") or "")
        return 0
    except MortarError as e:
        print(f"client.py: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
