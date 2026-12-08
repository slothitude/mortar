#!/usr/bin/env python
'''tev1 verifier LoRA fine-tune -- MORTAR M3 (smartrout tev1 lineage recipe).

STAGED, NOT RUN. Owner gate: confirm base model + recipe + GPU window
(tev1_training_plan.md). Runs on Lappy (the 3060), AFTER the card is free:

  1. curl -X POST http://127.0.0.1:8180/api/models/unload/qwen4
  2. sudo nvidia-smi            # memory.used < ~1200 MiB
  3. python "train_te v1.py"    # this run
  4. next llama-swap request reloads qwen4 automatically (TTL law)

Windows note: forward slashes in paths.
'''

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
