"""tev1 verifier service — MORTAR M3's trained lookup verifier as an HTTP lane.

Runs on Lappy (192.168.0.33) under the ssa-train-venv python
(/home/aaron/ssa-train-venv/bin/python: torch 2.15+cu132, transformers 5.24,
peft 0.22), port 8766, bound to 127.0.0.1 — Lappy-local, the lane serve.py's
/ask handler consults when the fleet refuses or the coverage gate is ambiguous.

CPU-only BY DESIGN: the 0.5B base + LoRA adapter (~2 GB fp32 weights, 1-2 s
per greedy 8-token call) never touches the 3060, so the verifier cannot
contend with the llama-swap residents (GPU law stays clean; no CUDA context
is ever opened and the card is not even read).

API:
  GET  /health -> {"ok": true, "model": <base>, "adapter": <path>,
                   "device": "cpu", "evidence_class": "INFERENCE"}
  POST /verify {"ask": str,
                "candidates": [{"wall": str, "pair": "obj*act",
                                "rank": float, "coverage": float}, ...]}
            -> {"verdict": "VERIFIED"|"REJECTED"|"UNKNOWN",
                "confidence_note": str, "evidence_class": "INFERENCE"}

Prompt fidelity law: the user block is byte-for-byte the training template of
data/tev1_sft.jsonl (tev1_train_prep.py user_content/cand_line):
  "ASK: {ask}\n\nCANDIDATES:\n{i}. [wall={wall}] {pair} | rank={r} | coverage={c}"
with the system row being the exact tev1 job spec string the adapter was
fine-tuned on. The caller (serve.py's wire) sends the gate's DECISION UNIT as
a single-candidate array — every training row verifies one candidate, the one
the gate acted on. Zero candidates use the trained no-candidate row shape
("CANDIDATES: none above floor ..."). Greedy decode, 8 new tokens, the verdict
is prefix-matched against the 3-way enum; no enum prefix -> UNKNOWN with the
raw text in the confidence note (an honest miss, never a guessed verdict).
evidence_class is always "INFERENCE": this is a fine-tuned model's judgement,
not an engine fact.

Run (on Lappy):
  cd /home/aaron/mortar && nohup /home/aaron/ssa-train-venv/bin/python \
      verify_serve.py >> verify.log 2>&1 &
Self-test (loads the model, scores the 4 bench hard cases, exits):
  /home/aaron/ssa-train-venv/bin/python verify_serve.py --selftest
"""
import argparse
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Offline first: the base weights live in the HF cache on Lappy; no network.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

import torch  # noqa: E402  (after the offline env vars)
from peft import AutoPeftModelForCausalLM  # noqa: E402
from transformers import AutoTokenizer  # noqa: E402

HOST = "127.0.0.1"
PORT = 8766
BASE_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
ADAPTER = os.environ.get(
    "TEV1_ADAPTER", "/opt/tev1-train/out/tev1_lora")  # gpu-readable staging
MAX_NEW_TOKENS = 8  # the seam: the verdict is one word; 8 tokens is generous
MAX_CANDIDATES = 8  # cap the candidate block (ranked rows, never truncated silently)
EVIDENCE_CLASS = "INFERENCE"  # model judgement, not an engine fact

# Byte-for-byte the training system row (tev1_train_prep.py SYSTEM).
SYSTEM = (
    "You are tev1, MORTAR's lookup verifier. Given an ask and retrieved candidate "
    "pairs with rank/coverage, output one of: VERIFIED (the candidates match the "
    "ask's objects), REJECTED (mismatch), or UNKNOWN (insufficient evidence). "
    "Output exactly one word."
)
VERDICTS = ("VERIFIED", "REJECTED", "UNKNOWN")  # same length: prefix-safe order

_MODEL = None
_TOK = None
_GEN_LOCK = threading.Lock()  # generate() is not thread-safe; serialize calls


def cand_line(i, wall, pair, rank, coverage):
    """tev1's trained candidate line — tev1_train_prep.py cand_line shape."""
    return "{}. [wall={}] {} | rank={} | coverage={}".format(
        i, wall, pair, rank, coverage)


def build_user_content(ask, candidates):
    """The trained user row: ASK + numbered candidate block; zero candidates
    use the trained no-candidate shape."""
    if not candidates:
        return ("ASK: {}\n\nCANDIDATES: none above floor "
                "(best rank={} | coverage={})".format(ask, 0.0, 0.0))
    lines = [cand_line(i + 1, str(c.get("wall", "")), str(c.get("pair", "")),
                       c.get("rank", 0.0), c.get("coverage", 0.0))
             for i, c in enumerate(list(candidates)[:MAX_CANDIDATES])]
    return "ASK: {}\n\nCANDIDATES:\n{}".format(ask, "\n".join(lines))


def load():
    """Load base + LoRA once. fp32 on CPU: the safest numeric story for a
    0.5B verifier, ~2 GB RAM, no GPU involvement at all."""
    global _MODEL, _TOK
    t0 = time.perf_counter()
    _TOK = AutoTokenizer.from_pretrained(BASE_MODEL)
    _MODEL = AutoPeftModelForCausalLM.from_pretrained(ADAPTER, dtype=torch.float32)
    _MODEL.eval()  # inference only; stays off the GPU entirely
    print("[tev1-verify] loaded {} + {} on cpu in {:.1f}s".format(
        BASE_MODEL, ADAPTER, time.perf_counter() - t0), flush=True)


def verdict_of(text):
    """Prefix-match the 3-way enum against the greedy output."""
    t = text.strip().strip('"').strip()
    for v in VERDICTS:
        if t.startswith(v):
            return v
    return None


def verify(ask, candidates):
    """One consult: trained prompt -> greedy 8 tokens -> enum prefix match."""
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": build_user_content(ask, candidates)},
    ]
    prompt = _TOK.apply_chat_template(
        messages, add_generation_prompt=True, tokenize=False)
    inputs = _TOK(prompt, return_tensors="pt").to(_MODEL.device)
    with _GEN_LOCK:
        with torch.no_grad():
            out = _MODEL.generate(
                **inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=False,
                num_beams=1, pad_token_id=_TOK.eos_token_id)
    raw = _TOK.decode(out[0][inputs["input_ids"].shape[1]:],
                      skip_special_tokens=True)
    verdict = verdict_of(raw)
    if verdict is None:
        # No enum prefix in the budget: report UNKNOWN and show what came out.
        snippet = raw.strip()[:60] or "<empty>"
        return ({"verdict": "UNKNOWN",
                 "confidence_note": ("no enum prefix in {} greedy tokens "
                                     "(raw: {!r})").format(MAX_NEW_TOKENS, snippet),
                 "evidence_class": EVIDENCE_CLASS})
    return ({"verdict": verdict,
             "confidence_note": "enum prefix on the greedy decode (raw: {!r})".format(
                 raw.strip()[:60]),
             "evidence_class": EVIDENCE_CLASS})


# ---------------------------------------------------------------------------
# The 4 bench known_bug hard cases (tev1_train_prep.py BENCH, real engine
# numbers) — the self-test rows. 4/4 here is the trained gate; 3 recall
# rescues (VERIFIED on weak numbers) + 1 anti-hallucination (REJECTED on
# pylib logging-config for a mower ask).
# ---------------------------------------------------------------------------
BENCH = [
    {"ask": "I stepped on a splinter", "candidates": [
        {"wall": "firstaid", "pair": "splinter*remove", "rank": -2.48,
         "coverage": 0.50}], "verdict": "VERIFIED"},
    {"ask": "pitch the tent before it gets dark", "candidates": [
        {"wall": "campsite", "pair": "tent*pitch", "rank": -2.94,
         "coverage": 0.60}], "verdict": "VERIFIED"},
    {"ask": "the toaster is smoking", "candidates": [
        {"wall": "kitchen", "pair": "toaster*clean", "rank": -2.58,
         "coverage": 0.50}], "verdict": "VERIFIED"},
    {"ask": "the mower will not start", "candidates": [
        {"wall": "pylib", "pair": "logging-config*start", "rank": -7.29,
         "coverage": 0.75}], "verdict": "REJECTED"},
]


def selftest():
    ok = 0
    for b in BENCH:
        r = verify(b["ask"], b["candidates"])
        hit = r["verdict"] == b["verdict"]
        ok += hit
        print("  {} {:<9} ask={!r} want={} note={}".format(
            "PASS" if hit else "FAIL", r["verdict"], b["ask"], b["verdict"],
            r["confidence_note"]), flush=True)
    print("[selftest] {}/{} bench hard cases".format(ok, len(BENCH)), flush=True)
    return ok == len(BENCH)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    last_code = 0

    def _send(self, code, payload):
        self.last_code = code
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass  # the lane logs its own lines

    def do_GET(self):
        t0 = time.perf_counter()
        if self.path.split("?")[0] == "/health":
            self._send(200, {"ok": _MODEL is not None, "model": BASE_MODEL,
                             "adapter": ADAPTER, "device": "cpu",
                             "evidence_class": EVIDENCE_CLASS})
        else:
            self._send(404, {"error": "not found"})
        print("[tev1-verify] GET {} -> {} ({:.3f}s)".format(
            self.path, self.last_code, time.perf_counter() - t0), flush=True)

    def do_POST(self):
        t0 = time.perf_counter()
        if self.path.split("?")[0] != "/verify":
            self._send(404, {"error": "not found"})
            print("[tev1-verify] POST {} -> 404".format(self.path), flush=True)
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
            ask = body.get("ask")
            candidates = body.get("candidates", [])
            if not isinstance(ask, str) or not ask.strip():
                raise ValueError("'ask' must be a non-empty string")
            if not isinstance(candidates, list):
                candidates = []
        except (ValueError, UnicodeDecodeError) as e:
            self._send(400, {"error": "bad verify body: {}".format(e)})
            print("[tev1-verify] POST /verify -> 400 ({:.3f}s)".format(
                time.perf_counter() - t0), flush=True)
            return
        try:
            result = verify(ask, candidates)
        except Exception as e:  # a model hiccup is a 503, never a crash
            self._send(503, {"error": "verify failed: {}".format(e)})
            print("[tev1-verify] POST /verify -> 503 {} ({:.3f}s)".format(
                type(e).__name__, time.perf_counter() - t0), flush=True)
            return
        self._send(200, result)
        print("[tev1-verify] POST /verify ask={!r} n_cands={} -> {} ({:.2f}s)".format(
            ask.strip()[:60], len(candidates), result["verdict"],
            time.perf_counter() - t0), flush=True)


def main():
    ap = argparse.ArgumentParser(description="tev1 verifier service (port 8766)")
    ap.add_argument("--selftest", action="store_true",
                    help="score the 4 bench hard cases and exit")
    ap.add_argument("--host", default=HOST)
    ap.add_argument("--port", type=int, default=PORT)
    args = ap.parse_args()
    load()
    if args.selftest:
        raise SystemExit(0 if selftest() else 1)
    print("[tev1-verify] listening on {}:{} (cpu, evidence_class={})".format(
        args.host, args.port, EVIDENCE_CLASS), flush=True)
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
