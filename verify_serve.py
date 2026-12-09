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

The systemone brain (TEV1_BRAIN=systemone, 12-09) documents its own mapping
honestly here: it does NOT follow the prompt-fidelity law above. It sends a
reduced state (the ask + candidate lines, truncated to 1500 chars; no tev1
system row, no collision exemplars) to llama-swap's typed-decision lane
(/v1/systemone, d1-2B) as ONE score question — criteria
["REJECTED","UNKNOWN","VERIFIED"], 3 levels — and maps the integer score
straight onto the verdict enum (0->REJECTED, 1->UNKNOWN, 2->VERIFIED). The
d1 probability rides in the confidence note; out-of-range scores are honest
UNKNOWNs. The llamaswap/local brains keep the trained prompt untouched.

Tier-2 eval history (79 rows, real candidates; the one allowed instruction
revision, both numbers reported):
  revision 1 (the plain 3-way definition wording):
    gold 29/31, no_wall 7/38 = 18.4%, wrong_action 0/10, total 36/79 = 45.6%
  revision 2 (ordered decision rule: object-absence gate -> action test):
    gold 27/31 = 87.1%, no_wall 22/38 = 57.9%, wrong_action 1/10 = 10.0%,
    total 50/79 = 63.3%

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
import urllib.request  # noqa: E402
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

# ---- the brain switch (12-09): TEV1_BRAIN=llamaswap serves the verdict from
# llama-swap's qwen4 (the full tev1: a 35B judging lookups, the collision
# class included as exemplars) instead of the 0.5B+LoRA local brain. Same
# prompt contract, same verdict enum, same API — only the judgement improves.
BRAIN = os.environ.get("TEV1_BRAIN", "local")  # "local" | "llamaswap" | "systemone"
LLAMASWAP_URL = os.environ.get(
    "TEV1_LLAMASWAP_URL", "http://127.0.0.1:8180/v1/chat/completions")
LLAMASWAP_MODEL = os.environ.get("TEV1_BRAIN_MODEL", "qwen4")

# ---- the third brain (12-09): TEV1_BRAIN=systemone routes the verdict to
# llama-swap's typed-decision lane (d1-2B resident) at /v1/systemone. One
# score question, 3 levels; the criteria order IS the verdict enum:
# score 0 -> REJECTED, 1 -> UNKNOWN, 2 -> VERIFIED.
SYSTEMONE_URL = os.environ.get(
    "TEV1_SYSTEMONE_URL", "http://127.0.0.1:8180/v1/systemone")
SYSTEMONE_MODEL = os.environ.get("TEV1_BRAIN_MODEL", "d1-2B")
SYSTEMONE_STATE_CHARS = 1500  # state budget: the ask + candidate lines, hard cap
SYSTEMONE_CRITERIA = ["REJECTED", "UNKNOWN", "VERIFIED"]  # index = verdict
# Revision 2 (12-09): the first wording ("Does the candidate wall pair match
# the ask's objects? ...") scored 36/79 — d1 read an absent object as a
# proven REJECT and an object-match/wrong-action as UNKNOWN or VERIFIED. The
# revision makes the decision ordered (object-absence gate first, then the
# action test) instead of a three-way definition list. One revision only;
# both numbers are recorded in the module docstring.
SYSTEMONE_INSTRUCTIONS = (
    "Decide in this order. First: is the candidate pair's object word the "
    "same object the ask is about? If NO — the object is absent from the "
    "ask's objects and the pair comes from a different wall — score "
    "UNKNOWN: an absent object is missing evidence, not a proven mismatch. "
    "If YES, then: does the pair's action word match the action the ask "
    "wants done? If the action matches (or is a direct form of it), score "
    "VERIFIED. If the action is a different, wrong action for the ask, "
    "score REJECTED — a wrong action is a real mismatch, never an unknown."
)

# Collision-class exemplars — the trained row shapes, including the exact
# mower failure the 0.5B hallucinates (pylib logging-config*start at
# gate-passing rank/coverage) and its generalization (filing cabinet).
FEWSHOT = (
    ("ASK: my lantern has lamp and place problems\n\nCANDIDATES:\n"
     "1. [wall=campsite] lantern*hang | rank=-7.31 | coverage=0.50",
     "VERIFIED"),
    ("ASK: the water filter needs handling\n\nCANDIDATES:\n"
     "1. [wall=campsite] water filter*rinse | rank=-3.50 | coverage=0.91",
     "REJECTED"),
    ("ASK: the mower will not start\n\nCANDIDATES:\n"
     "1. [wall=pylib] logging config*start | rank=-7.29 | coverage=0.75",
     "UNKNOWN"),
    ("ASK: the filing cabinet won't start\n\nCANDIDATES:\n"
     "1. [wall=pylib] logging config*start | rank=-7.29 | coverage=0.75",
     "UNKNOWN"),
)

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


def _verify_llamaswap(ask, candidates):
    """Qwen4 as the verifier brain: the trained prompt + collision-class
    exemplars, greedy, thinking disabled for latency (chat_template_kwargs).
    Same verdict enum and honest-miss semantics as the local brain."""
    messages = [{"role": "system", "content": SYSTEM}]
    for user_row, assistant_row in FEWSHOT:
        messages += [{"role": "user", "content": user_row},
                     {"role": "assistant", "content": assistant_row}]
    messages.append({"role": "user",
                     "content": build_user_content(ask, candidates)})
    body = json.dumps({
        "model": LLAMASWAP_MODEL,
        "messages": messages,
        "temperature": 0.0,
        "max_tokens": MAX_NEW_TOKENS,
        "chat_template_kwargs": {"enable_thinking": False},
    }).encode("utf-8")
    req = urllib.request.Request(LLAMASWAP_URL, data=body,
                                 headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    raw = ((data.get("choices") or [{}])[0].get("message", {})
           .get("content") or "").strip()
    verdict = verdict_of(raw)
    if verdict is None:
        snippet = raw[:60] or "<empty>"
        return {"verdict": "UNKNOWN",
                "confidence_note": ("no enum prefix in qwen4 output "
                                    "(raw: {!r})".format(snippet)),
                "evidence_class": EVIDENCE_CLASS}
    return {"verdict": verdict,
            "confidence_note": "qwen4 brain ({} tok in {:.2f}s)".format(
                LLAMASWAP_MODEL, time.perf_counter() - t0),
            "evidence_class": EVIDENCE_CLASS}


def _verify_systemone(ask, candidates):
    """d1-2B (the systemone typed-decision lane) as the verifier brain.

    Honest mapping note — this brain does NOT keep the prompt-fidelity law:
    the llamaswap/local brains send byte-for-byte the trained tev1 prompt
    (system row + collision exemplars + greedy enum decode); systemone sends
    a REDUCED state (the ask plus the candidate lines, truncated to
    SYSTEMONE_STATE_CHARS; no tev1 system row, no few-shot exemplars) and one
    score question, then maps the integer score straight onto the verdict
    enum via the criteria order. The d1 answer's own probabilities and
    confidence ride in the confidence note. A missing or out-of-range score
    is an honest UNKNOWN, never a guessed verdict."""
    cands = list(candidates)[:MAX_CANDIDATES]
    state = "ASK: " + ask.strip()
    if cands:
        lines = [cand_line(i + 1, str(c.get("wall", "")), str(c.get("pair", "")),
                           c.get("rank", 0.0), c.get("coverage", 0.0))
                 for i, c in enumerate(cands)]
        state += "\n\nCANDIDATES:\n" + "\n".join(lines)
    else:
        state += ("\n\nCANDIDATES: none above floor "
                  "(best rank=0.0 | coverage=0.0)")
    state = state[:SYSTEMONE_STATE_CHARS]
    body = json.dumps({
        "model": SYSTEMONE_MODEL,
        "state": state,
        "questions": {"match": {"instructions": SYSTEMONE_INSTRUCTIONS,
                                "type": "score",
                                "criteria": SYSTEMONE_CRITERIA}},
    }).encode("utf-8")
    req = urllib.request.Request(SYSTEMONE_URL, data=body,
                                 headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    ans = ((data.get("answers") or {}).get("match") or {})
    try:
        idx = int(round(float(ans.get("score", -1))))
    except (TypeError, ValueError):
        idx = -1
    if not 0 <= idx < len(SYSTEMONE_CRITERIA):
        return {"verdict": "UNKNOWN",
                "confidence_note": ("systemone score out of enum range "
                                    "(raw: {!r})".format(ans.get("score"))),
                "evidence_class": EVIDENCE_CLASS}
    p = (ans.get("probabilities") or {}).get(str(idx))
    return {"verdict": SYSTEMONE_CRITERIA[idx],
            "confidence_note": ("systemone score={} p={} conf={} ({} in "
                                "{:.2f}s)".format(
                                    idx, p, ans.get("confidence"),
                                    SYSTEMONE_MODEL,
                                    time.perf_counter() - t0)),
            "evidence_class": EVIDENCE_CLASS}


def verify(ask, candidates):
    """One consult: trained prompt -> greedy 8 tokens -> enum prefix match."""
    if BRAIN == "llamaswap":
        return _verify_llamaswap(ask, candidates)
    if BRAIN == "systemone":
        return _verify_systemone(ask, candidates)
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
            self._send(200, {"ok": (_MODEL is not None
                                    or BRAIN in ("llamaswap", "systemone")),
                             "model": BASE_MODEL,
                             "adapter": ADAPTER, "device": "cpu",
                             "brain": BRAIN,
                             "brain_model": (LLAMASWAP_MODEL
                                             if BRAIN == "llamaswap"
                                             else (SYSTEMONE_MODEL
                                                   if BRAIN == "systemone"
                                                   else BASE_MODEL)),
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
    if BRAIN == "llamaswap":
        print("[tev1-verify] brain=llamaswap ({} via {}) — no local weights "
              "loaded".format(LLAMASWAP_MODEL, LLAMASWAP_URL), flush=True)
    elif BRAIN == "systemone":
        print("[tev1-verify] brain=systemone ({} via {}) — no local weights "
              "loaded".format(SYSTEMONE_MODEL, SYSTEMONE_URL), flush=True)
    else:
        load()
    if args.selftest:
        raise SystemExit(0 if selftest() else 1)
    print("[tev1-verify] listening on {}:{} (cpu, brain={}, "
          "evidence_class={})".format(args.host, args.port, BRAIN,
                                      EVIDENCE_CLASS), flush=True)
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
