# tev1 verifier training plan — MORTAR M3 (staged 12-08, owner gate before run)

Everything below is STAGED, not run. The owner confirms the three open
questions at the bottom; that confirmation is the gate for the fine-tune.

## 0. Staged artifacts
| file | what |
|---|---|
| `tev1_train_prep.py` | data formatter + trainer stager (deterministic, rerun-safe) |
| `data/tev1_sft.jsonl` | 6004 SFT train rows = 6000 formatted raw + 4 bench known_bug hard cases |
| `data/tev1_val_sft.jsonl` | 1200 SFT val rows (raw `data/tev1_val.jsonl` left untouched) |
| `train_te v1.py` | the run script (transformers 5.17 + peft 0.19, parameterized, self-gated on GPU). Shell note: quote the name — `python "train_te v1.py"` |

SFT row shape: system = tev1 verifier job spec (VERIFIED / REJECTED / UNKNOWN,
one word); user = `ASK:` + `CANDIDATES:` block in the bm25-lane shape
(`[wall=<domain>] <object>*<action> | rank=<r> | coverage=<c>`); assistant = the
verdict. Label mapping: `gold → VERIFIED`, `wrong_action → REJECTED`,
`no_wall → UNKNOWN`. Split/order preserved byte-for-byte from the raw files.

**Anti-shortcut law (deliberate):** the rank/coverage numbers in the synthetic
candidates are md5-derived noise drawn from ONE distribution for all three
classes. The 4 bench hard cases carry the REAL engine numbers. A model that
just learns "coverage ≥ 0.75 → accept" scores ~50%; the val accuracy can only
be earned from object/action semantics — which is exactly the tev1 job.

## 1. Base model candidates + VRAM math (6 GB RTX 3060, Lappy)
| candidate | weights bf16 | peak (LoRA r16, batch 8, seq≤320) | verdict |
|---|---|---|---|
| **Qwen2.5-0.5B-Instruct (primary)** | ~0.49 B params ≈ **0.99 GB** | 0.99 (weights) + ~0.03 (LoRA+AdamW fp32 states) + ~1.0–1.8 (activations) + ~0.5 (CUDA ctx) ≈ **2.5–3.4 GB** | fits with ≥ 2.5 GB headroom |
| Qwen2.5-1.5B-Instruct | ~1.54 B ≈ 3.1 GB | ≈ 5.6–6.3 GB | does NOT fit reliably on 6 GB → fallback only, needs batch 4 + grad_accum 2 and still risks OOM |
| SmolLM2-360M-Instruct | ~0.36 B ≈ 0.72 GB | ≈ 2.3 GB | CPU-class fallback if 0.5B misbehaves |

LoRA parameter math for 0.5B (24 layers, hidden 896, 14 q-heads, 2 kv-heads,
head_dim 64): r=16 on q/k/v/o ≈ 90 k params/layer → ~2.2 M trainable (~0.4 % of
the model). Adapters bf16 4.3 MB + fp32 AdamW m/v ≈ 30 MB — negligible.

## 2. LoRA + hyperparameters (smartrout tev1 lineage defaults)
- LoRA: `r=16, alpha=32, dropout=0.05`, targets `q_proj, k_proj, v_proj, o_proj`,
  bias=none, CAUSAL_LM. No MLP targets for the first run (matches lineage).
- lr `2e-4`, cosine schedule, warmup_ratio 0.03
- epochs `3`, batch `8` (grad_accum 1 → effective batch 8; 6004×3/8 ≈ 2252 steps,
  ~10–20 min on the 3060)
- bf16, `adamw_torch`, seed 42, labels masked to the assistant verdict token(s)
  only (chat-template prefix common-length mask)
- loss on `VERIFIED|REJECTED|UNKNOWN` only — a 3-way closed enum, the tev1 seam
  (closed enums, verifiable slots)

CLI overrides exist for every constant (`--lora_r --lr --epochs --batch_size …`).

## 3. GPU coordination sequence (llama-swap law)
The 3060 is Lappy's card; llama-swap (:8180) is the only resident loader and
the queue owns GPU leases. The training run needs the card free BETWEEN the
unload and the next model load:

1. **Owner confirms the window** (the gate — no run before this).
2. Stage to a gpu-readable path on Lappy (gpu user cannot read /home/aaron):
   `scp -r` the mortar train files to `/opt/tev1-train/` (prep script, both
   sft jsonl, `train_te v1.py`).
3. **Sanctioned unload** of whatever resident holds the card:
   `curl -X POST http://127.0.0.1:8180/api/models/unload/qwen4`
   (the unload endpoint takes the model name — check which resident is loaded
   first and unload that one; on-demand models also expire by the 30-min TTL).
4. **Verify free**: `ssh aaron@192.168.0.33 "sudo nvidia-smi"` → memory.used
   < ~1200 MiB. (Observation law: sudo nvidia-smi.)
5. **Run** (gpu-readable lane, e.g. `sudo -u gpu` or a hub gpu-lease job):
   `cd /opt/tev1-train && python "train_te v1.py"`.
   The script self-guards: it reads nvidia-smi and REFUSES to start while a
   resident holds > 1200 MiB, printing the unload command (`--skip_gpu_check`
   overrides on the owner's word).
6. **Release**: nothing to do — the next llama-swap request reloads the model
   automatically (TTL law). Confirm with `sudo nvidia-smi` that the resident
   is back, and record the run in the mortar diary.

## 4. Evaluation plan (runs automatically post-training; rerun via `--eval_only`)
- **Held-out 1200 val rows**: overall accuracy + per-class (gold / wrong_action /
  no_wall) + confusion pairs printed. **Gate: ≥ 95 % overall.**
- **The 4 bench known_bug hard cases** (in train, tagged `source=bench_known_bug`,
  excluded from eval scoring): **4/4 required.**
  - 3 × VERIFIED = the recall gate (splinter -2.48/0.50, tent -2.94/0.60,
    toaster -2.58/0.50 — real patches the constants gate refused);
  - 1 × REJECTED = the anti-hallucination gate (mower "will not start" → pylib
    logging-config -7.29/0.75 — the case constants CANNOT fix, per sweep.py).
- Greedy decode, 8 new tokens, exact-match against the enum; FAIL lines print
  the ask + the bench.py note. A 4/4 bench pass + ≥95 % val = tev1 earned the
  decider seam; the untrained tiers (wall=recall, BM25=routing, floor=silence)
  stay untouched.

## 5. Open questions — the owner's gate
1. **Base model**: Qwen2.5-0.5B-Instruct (primary per VRAM math above) — confirm?
2. **Recipe vs smartrout lineage**: lr 2e-4 / 3 epochs / batch 8, LoRA r16 α32
   on q/k/v/o — confirm these are the lineage defaults, or name the deltas?
3. **GPU window**: when to free the 3060 and which resident to unload, plus the
   Lappy staging path (`/opt/tev1-train/`) — confirm?
