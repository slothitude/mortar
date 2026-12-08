# MORTAR

> **The glue of the English language.**
> *"Attention is the semantic search."* — Mortar is that claim, built.

A chatbot with **no AI in the answer path**. No tokens generated, no big model in the loop, no hallucinated confidence. Answers come from pre-built phrase walls, picked by plain BM25, gated by term coverage, and smoothed by an optional tiny model. Every reply lands in **under a millisecond** — or the system stays honestly silent.

```text
ask:    the kettle is slow to boil and tastes off
mortar: The kettle is furred up inside — a citric acid soak fixes it in an
        hour; rinse twice before the next cup.          [0.4 ms, no GPU]

ask:    my drone needs a new battery
mortar: [no wall] I have no signposts for that yet.     ← honest silence
```

## The thesis

A transformer's attention is a soft semantic lookup: query·key scores a memory, weights pick what matters. Mortar runs the **same computation with discrete parts** — softmax swapped for retrieval:

| Transformer | Mortar |
|---|---|
| query | your ask |
| Q·K score | BM25 rank |
| attention weight gate | term-coverage check |
| key-value memory | the phrase wall |
| output projection | the stitcher |

And in graph terms: content words are **nodes**, glue words are **edges**, a phrase is a **pre-verified motif**, the wall is a **motif library**, and answering is a **graph walk** that refuses to traverse edges that don't exist. LLM attention is the same walk — learned and softened. Mortar keeps the graph explicit, on disk, and refuses to walk edges that don't exist.

## The tiers — each does exactly one job

```text
  the WALL      recalls      SQLite FTS5 walls of pre-written signposts,
                             keyed by object — mmap'd, SSD-resident
  BM25          routes       1994's finest: term matching, zero training
  COVERAGE      gates        "did the wall cover your words?" — if weak,
                             honest silence instead of a guess
  the STITCHER  smooths      one small model (4B), joins fragments only —
                             optional, 0.7 s, facts preserved exactly
  LEDGER        sequences    Godot-style signals + gates: events, order,
                             happens-before. The log IS the history.
  AUDIT         explains     the cognitive ledger: walls probed, evidence
                             selected, gates fired, what remains unknown —
                             every answer carries its reasoning trail
  tev1          verifies     (M3, dataset banked) a 0.8B decider that
                             judges lookups where thresholds saturate
```

## Three memories, three operations

| Memory | Component | Remembers |
|---|---|---|
| What is **known** | the phrase walls | verified signposts, keyed by object |
| What **happened** | the ledger | events in causal order — before = position, not timestamp |
| What **relates** | signals | connections, sequences, what followed what |

Operations run in order, and the last one is the least intelligent:

1. **KNOW** — retrieve established knowledge from the walls
2. **UNDERSTAND** — follow relationships, order and constraints through the ledger
3. **RESPOND** — render it in language with the stitcher

The ledger records the system's own cognitive operations too: question asked, walls searched, evidence selected, gates passed or refused, conclusion reached, what remains unknown. Answers are auditable, not opaque.

**Sequence ≠ causation** — the ledger establishes order (observations); rules (gates) assert causation. A gate is a rule; the log is a record. Never confuse the two.

## The numbers

| Claim | Measured |
|---|---|
| Full reply, no stitch | **< 1 ms** (decider µs + keyed read 33.9 µs + stitch µs) |
| Wall reads at fleet scale | **33.9 µs** keyed, hot-set skewed 9:1 |
| Untrained routing on the gate | **90–94%**, suite-gated and honest as the fleet grows (80-case bench: route/honest/carry/big-wall) — the gate is the contract; current: 90.0% with 13 walls, exactly at gate. History: 98.5% (constants sweep, pre-V5) → 95.6% (V5 anchor, closes the hallucination class) → 90.0% (git wall re-admitted) |
| Coverage gate vs rank floor | **96.7%** vs 50% balanced at scale |
| V5 object-anchor | closed the constants-proof hallucination class (bench-proven, adversarially spot-checked) |
| Wall build | **265k patches/s**; 0.21 KB/patch → 10M patches ≈ **2 GB on SSD** |
| Qwen4-scale parallel | a 20B-param n-gram engram ships this pattern at production scale (`--ple`, mmap) |
| tev1 dataset | **7,200 lines** banked, zero train/val leakage, three label kinds |

## The laws

1. **Speed law** — Mortar pays at wall-build time, never at answer time. A reply already exists on the wall before you ask. Upgrades may add latency only to parts that actually run; never regress to generating every word.
2. **Coverage law** — rank saturates on dense walls; query-relative coverage separates real lookups from near-wall noise. Rank ranks, coverage accepts.
3. **Honest silence** — a weak lookup is a *no answer*, never a guessed one.
4. **Time law** — wall-clock is irrelevant; signal order is the logic. *"The ball fell before it hit the floor"* is one causal link: before = position in the ledger.

## Quick start

```bash
pip install nothing        # stdlib only
python mortar.py           # fleet demo across 12 mortar-agents
python mortar.py bm25 "the dog needs a walk"
python react.py demo       # MORTAR-INSTRUCT-REACT: multi-turn, object carry-over
python bench.py            # the gated suite — exit 0 or the engine doesn't ship
python serve.py            # HTTP API :8765 → ask / agents / health
python client.py "how do I parse json"   # from any lane, any machine
```

Fleet: **14 mortar-agents** — `workshop kitchen campsite garage music firstaid laundry pets photo cooking electronics` + the language walls: **pylib** (1,419 patches from real CPython docstrings), **c** (618 patches from 596 C standard-library man pages), **git** (3,227 patches, carry-anchor governed). Grow it by mining: `miner.py`, `godot_miner.py`, `c_miner.py`, `java_miner.py` — any corpus becomes an agent; java (3,678 JDK patches) sits in fixtures pending governance.

## Architecture

```text
ask ──▶ BM25 per-wall top-K ──▶ coverage ≥ 0.75 ──▶ object-anchor ──▶ stitch ──▶ reply
                                     │                                   (optional,
                                     ▼                                    0.7 s)
                              weak? → honest silence
```

- `mortar.py` — engine: walls, BM25, coverage gate, fleet routing (coverage-first)
- `bus.py` / `ledger.py` — signals, gate chains, parallel chains, happens-before
- `react.py` — the instruct-react loop (object carry-over, action chains)
- `serve.py` / `client.py` / `godot/mortar_client.gd` — fleet-facing HTTP + Godot bridge
- `miner.py`, `godot_miner.py` — corpus → wall (Python docstrings, Git docs proven)
- `bench.py`, `sweep.py`, `coverage.py`, `bench_collision.py`, `gate_prototype.py` — the gate and its lab
- `data/tev1_*.jsonl` — the verifier's training set, shelf-stable

## Roadmap

- **tev1 verifier** — dataset banked; trains when walls go dense
- **signpost provenance** — every signpost carries its source and confidence, so "stored" and "true" stay distinct
- **compositional assembly** — multi-wall answers: retrieve relationships across independent knowledge stores and know when the evidence runs out (walls for the first experiment — battery, circuits, solar — are being built; the target question: *"why does my solar battery stop charging when I connect another appliance?"*)
- **stitcher-LM v1** — fluency only at the joints, never per-word
- **fleet governance** — carry-anchor validated 24/24; big-wall re-admission law (rank-floor capped on walls > 500 patches)

## Honest limits

Mortar can only say what its walls hold — by design. Its recall inside a world is bounded by wall coverage; its fluency by the stitcher; its certainty by a threshold that a tiny trained verifier will eventually own. It does not pretend otherwise — that's the point.

---

*Built in one day. Python stdlib only. Author: slothitude. Mortar pays at wall-build time, never at answer time.*
