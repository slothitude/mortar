"""tev1 tier-2 eval loop — real candidates against the verify service.

For each data/tev1_tier2_eval.jsonl row, build ONE candidate the same way the
tier-2 SFT rendering built it (tev1_tier2_sft.candidate_for, seeded rng), POST
{"ask", "candidates"} to the tev1 verify lane, and score gold->VERIFIED,
no_wall->UNKNOWN, wrong_action->REJECTED per class.

This replaces the earlier empty-candidate baseline, which was not comparable.

Run on Lappy (CPU-only verifier; no GPU involvement):
  cd ~/mortar && /home/aaron/ssa-train-venv/bin/python tev1_tier2_eval.py \
      [--port 8766] [--file data/tev1_tier2_eval.jsonl]
"""
import argparse
import json
import random
import sys
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

MORTAR = Path(__file__).resolve().parent
sys.path.insert(0, str(MORTAR))
from tev1_tier2_sft import SEED, candidate_for, load_walls  # noqa: E402

WANT = {"gold": "VERIFIED", "no_wall": "UNKNOWN", "wrong_action": "REJECTED"}


def main():
    ap = argparse.ArgumentParser(description="tev1 tier-2 eval loop")
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--file", default="data/tev1_tier2_eval.jsonl")
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--tag", default="", help="label printed in the summary")
    args = ap.parse_args()

    url = "http://127.0.0.1:{}/verify".format(args.port)
    inv = load_walls()
    rng = random.Random(args.seed)
    rows = [json.loads(l) for l in (MORTAR / args.file).open(encoding="utf-8")
            if l.strip()]

    per = defaultdict(lambda: [0, 0])
    misses = []
    for row in rows:
        cand = candidate_for(row, inv, rng)
        body = json.dumps({"ask": row["text"], "candidates": [cand]}).encode()
        req = urllib.request.Request(
            url, data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                out = json.loads(resp.read().decode())
        except (urllib.error.URLError, OSError) as e:
            sys.exit("verify lane unreachable at {}: {}".format(url, e))
        pred = out.get("verdict", "?")
        gold = WANT[row["label"]]
        per[row["label"]][0] += pred == gold
        per[row["label"]][1] += 1
        if pred != gold:
            misses.append((row["label"], row["text"], cand, pred))

    tag = args.tag or "tier2-eval"
    total_ok = sum(v[0] for v in per.values())
    total_n = sum(v[1] for v in per.values())
    print("[eval:{}] {}/{} = {:.1%}".format(tag, total_ok, total_n,
                                            total_ok / max(total_n, 1)))
    for lab in ("gold", "no_wall", "wrong_action"):
        ok, n = per[lab]
        print("  {:<13} {}/{} = {:.1%}  (want {})".format(
            lab, ok, n, ok / max(n, 1), WANT[lab]))
    if misses:
        print("  misses:")
        for lab, text, cand, pred in misses:
            print("    {} {:<9} {} | {}".format(lab, pred, text,
                                                json.dumps(cand)))


if __name__ == "__main__":
    main()
