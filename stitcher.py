"""MORTAR stitcher tier — fluency patching via the fleet's resident 4B.

Takes a raw stitched wall reply, asks the small model to smooth joints only:
same facts, no new facts, better flow. The speed law holds — the stitcher
only runs on replies that need it, and never regenerates content.

Run:  python stitcher.py            # experiment set
      python stitcher.py "text"     # smooth one reply
"""
import json
import sys
import time
import urllib.request

SWAP = "http://192.168.0.33:8180"
MODEL = "qwen35-4b"

PROMPT = (
    "You are a sentence smoother for a retrieval chatbot. Rewrite the user's "
    "text as one or two fluent sentences. RULES: keep every fact exactly; add "
    "no new facts; change no technical terms; fix only grammar, word order, "
    "and rough joins between fragments. Output ONLY the rewritten text."
)


def smooth(text: str) -> tuple[str, float]:
    body = json.dumps({
        "model": MODEL,
        "messages": [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": text},
        ],
        "max_tokens": 250,
        "temperature": 0.2,
    }).encode()
    req = urllib.request.Request(
        f"{SWAP}/v1/chat/completions", data=body,
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=180) as r:
        out = json.load(r)
    dt = time.perf_counter() - t0
    return out["choices"][0]["message"]["content"].strip(), dt


SAMPLES = [
    ("pylib/base64", "Encode the bytes-like object s using base64 and return a bytes object — "
     "optional altchars should be a byte string of length 2 which specifies an alternative "
     "alphabet for the + and / characters; this allows an application to e.g, generate url "
     "or filesystem safe base64 strings; encode bytes using the url- and filesystem-safe "
     "base64 alphabet; argument s is a bytes-like object to encode; the result is returned "
     "as a bytes object."),
    ("pylib/json", "Subclass of valueerror with the following additional properties — the "
     "unformatted error message doc; the json document being parsed pos; the start index "
     "of doc where parsing failed lineno; the line corresponding to pos colno; the column "
     "corresponding to pos."),
    ("toys/cat (already fluent — should stay near-identical)", "The cat needs feeding twice "
     "a day — morning and evening suit it best; it turns up the moment the pantry door "
     "opens; keep the bowl topped up between meals."),
]


def main():
    if len(sys.argv) > 1:
        out, dt = smooth(" ".join(sys.argv[1:]))
        print(f"[{dt:.1f}s] {out}")
        return
    for name, raw in SAMPLES:
        out, dt = smooth(raw)
        print(f"=== {name} ({dt:.1f}s) ===")
        print(f"raw:  {raw[:140]}{'...' if len(raw) > 140 else ''}")
        print(f"out:  {out}\n")


if __name__ == "__main__":
    main()
