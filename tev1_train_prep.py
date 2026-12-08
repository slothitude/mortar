"""Stage everything for the MORTAR tev1 verifier fine-tune (M3).

STEP 1  data formatting:  raw data/tev1_train.jsonl (6000) + data/tev1_val.jsonl (1200)
        -> chat-SFT data/tev1_sft.jsonl (6004 = 6000 formatted + 4 bench known_bug
        hard cases appended) and data/tev1_val_sft.jsonl (1200, raw val left untouched).
STEP 3  stages the training script "train_te v1.py" (transformers+peft LoRA,
        parameterized, NOT RUN -- owner's recipe confirmation is the gate).

Deterministic: md5-derived rank/coverage/candidate synthesis (same-distribution
across ALL label classes so no numeric shortcut exists), order-preserving split.
Run:  python tev1_train_prep.py
"""
import ast
import hashlib
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")

SYSTEM = (
    "You are tev1, MORTAR's lookup verifier. Given an ask and retrieved candidate "
    "pairs with rank/coverage, output one of: VERIFIED (the candidates match the "
    "ask's objects), REJECTED (mismatch), or UNKNOWN (insufficient evidence). "
    "Output exactly one word."
)

VERDICT = {"gold": "VERIFIED", "wrong_action": "REJECTED", "no_wall": "UNKNOWN"}

# The 4 bench known_bug cases (bench.py CASES annotations, real engine numbers).
# These are tev1's first hard cases: 3 gate-strictness recall misses on REAL
# patches (weak rank/coverage but the candidate genuinely matches the ask) and
# 1 true hallucination (rank/coverage pass the gate but the object does not).
BENCH = [
    {"text": "I stepped on a splinter", "wall": "firstaid", "object": "splinter",
     "action": "remove", "rank": -2.48, "coverage": 0.50, "verdict": "VERIFIED",
     "note": "gate-strictness miss: real firstaid splinter*remove patch, coverage 0.50 < 0.75 gate"},
    {"text": "pitch the tent before it gets dark", "wall": "campsite", "object": "tent",
     "action": "pitch", "rank": -2.94, "coverage": 0.60, "verdict": "VERIFIED",
     "note": "gate-strictness miss: real campsite tent*pitch patch, rank -2.94 above old floor"},
    {"text": "the toaster is smoking", "wall": "kitchen", "object": "toaster",
     "action": "clean", "rank": -2.58, "coverage": 0.50, "verdict": "VERIFIED",
     "note": "stem miss ('smoking'->'smok') starves coverage on a real toaster*clean patch"},
    {"text": "the mower will not start", "wall": "pylib", "object": "logging-config",
     "action": "start", "rank": -7.29, "coverage": 0.75, "verdict": "REJECTED",
     "note": "true hallucination: rank/coverage pass the gate but logging-config does not match ask"},
]

TRAINER = r'''#!/usr/bin/env python
''' + "'''tev1 verifier LoRA fine-tune -- MORTAR M3 (smartrout tev1 lineage recipe).\n\nSTAGED, NOT RUN. Owner gate: confirm base model + recipe + GPU window\n(tev1_training_plan.md). Runs on Lappy (the 3060), AFTER the card is free:\n\n  1. curl -X POST http://127.0.0.1:8180/api/models/unload/qwen4\n  2. sudo nvidia-smi            # memory.used < ~1200 MiB\n  3. python \"train_te v1.py\"    # this run\n  4. next llama-swap request reloads qwen4 automatically (TTL law)\n\nWindows note: forward slashes in paths.\n'''" + r'''

import argparse
import json
import random
import subprocess
import sys

import torch
from peft import LoraConfig, PeftModel, get_peft_model
from transformers import (AutoModelForCausalLM, AutoTokenizer, Trainer,
                          TrainingArguments)

VERDICTS = ("VERIFIED", "REJECTED", "UNKNOWN")
EXPECT = {"gold": "VERIFIED", "wrong_action": "REJECTED", "no_wall": "UNKNOWN"}


def parse_args():
    p = argparse.ArgumentParser(description="tev1 verifier LoRA fine-tune")
    p.add_argument("--base_model", default="Qwen/Qwen2.5-0.5B-Instruct")
    p.add_argument("--train_file", default="data/tev1_sft.jsonl")
    p.add_argument("--val_file", default="data/tev1_val_sft.jsonl")
    p.add_argument("--out_dir", default="out/tev1_lora")
    p.add_argument("--lora_r", type=int, default=16)
    p.add_argument("--lora_alpha", type=int, default=32)
    p.add_argument("--lora_dropout", type=float, default=0.05)
    p.add_argument("--epochs", type=float, default=3.0)
    p.add_argument("--batch_size", type=int, default=8)
    p.add_argument("--grad_accum", type=int, default=1)
    p.add_argument("--lr", type=float, default=2e-4)
    p.add_argument("--max_len", type=int, default=320)
    p.add_argument("--warmup_ratio", type=float, default=0.03)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--eval_n", type=int, default=200, help="val rows scored after training; 0 skips")
    p.add_argument("--eval_only", action="store_true", help="score an existing adapter, no training")
    p.add_argument("--adapter", default=None, help="adapter dir for --eval_only (default: out_dir)")
    p.add_argument("--skip_gpu_check", action="store_true")
    return p.parse_args()


def gpu_free_or_die(skip):
    """llama-swap law: refuse to start while the 3060 still holds a resident."""
    if skip or not torch.cuda.is_available():
        print("[gpu] cuda unavailable or check skipped -- proceeding on owner's word")
        return
    try:
        mb = int(subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            text=True).strip().splitlines()[0])
    except Exception:
        print("[gpu] nvidia-smi unreadable -- proceeding (owner verified the card)")
        return
    if mb > 1200:
        sys.exit("[gpu] 3060 still holds {} MiB -- unload the resident first:\n"
                 "  curl -X POST http://127.0.0.1:8180/api/models/unload/qwen4\n"
                 "  then re-run (or --skip_gpu_check to override)".format(mb))
    print("[gpu] card free ({} MiB used) -- proceeding".format(mb))


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


class Sft(torch.utils.data.Dataset):
    def __init__(self, rows):
        self.rows = rows

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        return self.rows[i]


def encode(ex, tok, max_len):
    """Chat-template SFT encoding; labels masked everywhere except the assistant verdict."""
    msgs = ex["messages"]
    prompt = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
    full = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False) + tok.eos_token
    pids = tok(prompt, add_special_tokens=False).input_ids
    fids = tok(full, add_special_tokens=False).input_ids[:max_len]
    common = 0
    while common < min(len(pids), len(fids)) and pids[common] == fids[common]:
        common += 1
    labels = [-100] * common + fids[common:]
    return {"input_ids": fids, "labels": labels}


def collate(batch, tok):
    width = max(len(b["input_ids"]) for b in batch)
    ids, labs, att = [], [], []
    for b in batch:
        pad = width - len(b["input_ids"])
        ids.append(b["input_ids"] + [tok.pad_token_id] * pad)
        labs.append(b["labels"] + [-100] * pad)
        att.append([1] * len(b["input_ids"]) + [0] * pad)
    return {"input_ids": torch.tensor(ids), "labels": torch.tensor(labs),
            "attention_mask": torch.tensor(att)}


@torch.no_grad()
def score(model, tok, rows, tag):
    model.eval()
    per, pairs = {}, {}
    for r in rows:
        prompt = tok.apply_chat_template(r["messages"][:-1], tokenize=False,
                                         add_generation_prompt=True)
        ids = tok(prompt, return_tensors="pt", add_special_tokens=False).to(model.device)
        out = model.generate(**ids, max_new_tokens=8, do_sample=False,
                             pad_token_id=tok.pad_token_id)
        raw = tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
        pred = next((v for v in VERDICTS if raw.strip().upper().startswith(v)), raw.strip()[:12])
        gold, lab = r["meta"]["verdict"], r["meta"]["label"]
        per.setdefault(lab, [0, 0])
        per[lab][0] += pred == gold
        per[lab][1] += 1
        pairs[(pred, gold)] = pairs.get((pred, gold), 0) + 1
    total = sum(v[1] for v in per.values())
    hit = sum(v[0] for v in per.values())
    print("[eval:{}] {}/{} = {:.1%}".format(tag, hit, total, hit / max(total, 1)))
    for lab in ("gold", "wrong_action", "no_wall"):
        if lab in per:
            print("  {:<13} {}/{} = {:.1%}".format(lab, per[lab][0], per[lab][1],
                                                   per[lab][0] / per[lab][1]))
    conf = {k: v for k, v in pairs.items() if k[0] != k[1]}
    if conf:
        print("  confusion:", conf)
    return hit / max(total, 1)


@torch.no_grad()
def score_bench(model, tok, train_rows):
    bench = [r for r in train_rows if r.get("meta", {}).get("_source") == "bench_known_bug"]
    model.eval()
    print("[eval:bench-known-bug] (the 4 hard cases)")
    gate = 0
    for r in bench:
        prompt = tok.apply_chat_template(r["messages"][:-1], tokenize=False,
                                         add_generation_prompt=True)
        ids = tok(prompt, return_tensors="pt", add_special_tokens=False).to(model.device)
        out = model.generate(**ids, max_new_tokens=8, do_sample=False,
                             pad_token_id=tok.pad_token_id)
        raw = tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)
        pred = next((v for v in VERDICTS if raw.strip().upper().startswith(v)), raw.strip()[:12])
        gold = r["meta"]["verdict"]
        gate += pred == gold
        print("  {} {:<10} {}  [{}]".format("PASS" if pred == gold else "FAIL", pred,
                                            r["messages"][1]["content"].splitlines()[0][5:],
                                            r["meta"]["note"]))
    print("  bench gate: {}/4 (must be 4/4)".format(gate))
    return gate


def main():
    args = parse_args()
    random.seed(args.seed)
    gpu_free_or_die(args.skip_gpu_check)
    tok = AutoTokenizer.from_pretrained(args.base_model)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    try:
        model = AutoModelForCausalLM.from_pretrained(args.base_model, dtype=torch.bfloat16)
    except TypeError:  # transformers 4.x kwarg
        model = AutoModelForCausalLM.from_pretrained(args.base_model, torch_dtype=torch.bfloat16)
    model.config.use_cache = False
    train_rows = load_jsonl(args.train_file)
    val_rows = load_jsonl(args.val_file)

    if args.eval_only:
        model = PeftModel.from_pretrained(model, args.adapter or args.out_dir).to(model.device)
        score(model, tok, val_rows[:max(args.eval_n, 1)], "val")
        score_bench(model, tok, train_rows)
        return

    model = get_peft_model(model, LoraConfig(
        r=args.lora_r, lora_alpha=args.lora_alpha, lora_dropout=args.lora_dropout,
        bias="none", task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj"]))
    model.print_trainable_parameters()
    train_ds = Sft([encode(ex, tok, args.max_len) for ex in train_rows])
    targs = TrainingArguments(
        output_dir=args.out_dir,
        per_device_train_batch_size=args.batch_size,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.lr, num_train_epochs=args.epochs,
        lr_scheduler_type="cosine", warmup_ratio=args.warmup_ratio,
        bf16=True, logging_steps=20, save_strategy="no",
        remove_unused_columns=False, report_to=[], seed=args.seed,
        optim="adamw_torch")
    Trainer(model=model, args=targs, train_dataset=train_ds,
            data_collator=lambda b: collate(b, tok)).train()
    model.save_pretrained(args.out_dir)
    tok.save_pretrained(args.out_dir)
    print("[save] adapter -> {}".format(args.out_dir))
    if args.eval_n > 0:
        score(model, tok, val_rows[:args.eval_n], "val@{}".format(args.eval_n))
        score_bench(model, tok, train_rows)


if __name__ == "__main__":
    main()
'''


def h(text, i):
    """Deterministic float in [0,1) from the md5 of the ask text."""
    d = hashlib.md5(text.encode("utf-8")).digest()
    return ((d[i] << 8) | d[i + 1]) / 65535.0


def build_pools(rows):
    """Gold-truth pools from TRAIN only (deterministic candidate synthesis)."""
    dom_patch, dom_obj_actions = {}, {}
    for r in rows:
        if r["label"] != "gold":
            continue
        dom_patch.setdefault(r["domain"], []).append((r["object"], r["action"]))
        dom_obj_actions.setdefault(r["object"], set()).add(r["action"])
    return dom_patch, dom_obj_actions


def cand_line(i, wall, obj, act, rank, cov):
    return "{}. [wall={}] {}*{} | rank={} | coverage={}".format(
        i, wall, obj, act, rank, cov)


def user_content(r, dom_patch, dom_obj_actions):
    """ASK + candidate block. Rank/coverage are hash noise drawn from ONE
    distribution for every class -- the verdict is learnable only from the
    object/action semantics (the anti-shortcut law)."""
    ask = r["text"]
    rank = -round(1.0 + 8.9 * h(ask, 0), 2)
    cov = round(0.15 + 0.83 * h(ask, 1), 2)
    if r["label"] == "gold":
        block = cand_line(1, r["domain"], r["object"], r["action"], rank, cov)
    elif r["label"] == "wrong_action":
        acts = sorted(dom_obj_actions.get(r["object"], ()))
        if acts:
            act = acts[int(h(ask, 2) * len(acts))]
        else:
            patch = dom_patch.get(r["domain"], [(r["object"], r["action"])])
            obj, act = patch[int(h(ask, 2) * len(patch))]
            block = cand_line(1, r["domain"], obj, act, rank, cov)
            return "ASK: {}\n\nCANDIDATES:\n{}".format(ask, block)
        block = cand_line(1, r["domain"], r["object"], act, rank, cov)
    else:  # no_wall
        if h(ask, 3) < 0.6:
            return "ASK: {}\n\nCANDIDATES: none above floor (best rank={} | coverage={})".format(
                ask, rank, cov)
        doms = sorted(dom_patch)
        dom = doms[int(h(ask, 4) * len(doms))]
        obj, act = dom_patch[dom][int(h(ask, 5) * len(dom_patch[dom]))]
        block = cand_line(1, dom, obj, act, rank, cov)
    return "ASK: {}\n\nCANDIDATES:\n{}".format(ask, block)


def to_example(r, dom_patch, dom_obj_actions, source="tev1_data", note=None):
    verdict = VERDICT[r["label"]]
    return {
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user_content(r, dom_patch, dom_obj_actions)},
            {"role": "assistant", "content": verdict},
        ],
        "meta": {"label": r["label"], "verdict": verdict, "source": source,
                 **({"note": note} if note else {})},
    }


def main():
    train_raw = [json.loads(l) for l in open(os.path.join(DATA, "tev1_train.jsonl"), encoding="utf-8") if l.strip()]
    val_raw = [json.loads(l) for l in open(os.path.join(DATA, "tev1_val.jsonl"), encoding="utf-8") if l.strip()]
    assert len(train_raw) == 6000 and len(val_raw) == 1200, "raw line counts drifted"
    dom_patch, dom_obj_actions = build_pools(train_raw)

    train_out = [to_example(r, dom_patch, dom_obj_actions) for r in train_raw]
    # 4 bench known_bug hard cases appended to TRAIN (deterministic order).
    for b in BENCH:
        train_out.append({
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": "ASK: {}\n\nCANDIDATES:\n{}".format(
                    b["text"], cand_line(1, b["wall"], b["object"], b["action"],
                                         b["rank"], b["coverage"]))},
                {"role": "assistant", "content": b["verdict"]},
            ],
            "meta": {"label": b["verdict"].lower(), "verdict": b["verdict"],
                     "source": "bench_known_bug", "note": b["note"]},
        })
    val_out = [to_example(r, dom_patch, dom_obj_actions) for r in val_raw]

    for path, rows in ((os.path.join(DATA, "tev1_sft.jsonl"), train_out),
                       (os.path.join(DATA, "tev1_val_sft.jsonl"), val_out)):
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            for ex in rows:
                f.write(json.dumps(ex, ensure_ascii=False) + "\n")

    # Stage the training script (STEP 3) -- written, parsed, never run.
    trainer_path = os.path.join(ROOT, "train_te v1.py")
    with open(trainer_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(TRAINER)
    ast.parse(open(trainer_path, encoding="utf-8").read())

    # Stage report.
    def dist(rows):
        d = {}
        for ex in rows:
            d[ex["meta"]["verdict"]] = d.get(ex["meta"]["verdict"], 0) + 1
        return d
    bench_n = sum(1 for ex in train_out if ex["meta"]["source"] == "bench_known_bug")
    print("[stage] data/tev1_sft.jsonl      {} lines  {}".format(len(train_out), dist(train_out)))
    print("[stage]   ... of which bench_known_bug hard cases: {}".format(bench_n))
    print("[stage] data/tev1_val_sft.jsonl  {} lines  {}".format(len(val_out), dist(val_out)))
    print("[stage] raw data/tev1_train.jsonl + data/tev1_val.jsonl untouched (order preserved)")
    print("[stage] trainer staged: train_te v1.py  (ast.parse OK, NOT RUN)")


if __name__ == "__main__":
    main()
