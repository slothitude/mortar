# MORTAR — plan of record (2026-12-08)

Answer owed to the owner: **does Mortar work?** M0 proves the mechanics end-to-end.

## Canon names (locked 12-08)
- MORTAR — the wall system: decider + phrase wall + stitcher
- MORTAR-INSTRUCT-REACT — the driven form: instruction in → reaction out
- mortar-agent / mortar-agents — one running instance / the fleet

## M0 — "does it work" proof (this build)
Scope: ONE mortar-agent in ONE toy domain (workshop & garden — neutral world,
per the no-business law). Three parts:

1. **decider** — `decide(text) → {object, action}`. M0 = rule/keyword stub with
   the tev1-shaped interface (closed enums, verifiable slots). A trained tev1
   plugs into this exact seam later — nothing else changes.
2. **wall** — SQLite table `signposts(object, action, phrase, order_idx)`,
   keyed lookup, file on disk, `PRAGMA mmap_size` so the OS page cache does the
   engram-on-SSD trick for real. Skewed access proven by a lookup bench.
3. **stitcher** — rules only: read the wall's signposts for (object, action) in
   order, join with connectors, emit one coherent reply.

Gates for M0:
- [ ] unknown object → honest closed-world reply (no hallucinated wall)
- [ ] stitched replies read as coherent sentences on every sample ask
- [ ] wall lookup bench: keyed reads in the sub-millisecond class
- [ ] decider seam documented so tev1 can drop in unchanged

## M2 — untrained-first retrieval decider (DONE 12-08, owner hypothesis test)
Owner's thought: LLMs are just relationship-graphs; maybe BM25 + engram walls
alone carry the decider. Result: **confirmed at M0 scale.**

- BM25 lane added (SQLite FTS5, one doc per patch, `bm25()` ranking, OR-joined
  terms) — zero training, zero keyword dictionaries in the loop.
- Scorecard (9 asks): BM25 answered what the keyword decider missed
  ("sleeping bag smells damp" → perfect patch; "wheels wobble" → right agent),
  but raw retrieval hallucinated on out-of-wall asks ("tent pegs" → guitar).
- **The floor law**: bm25 rank cleanly separates right from wrong
  (correct ≤ -3.29, wrong ≥ -2.76). Floor at -3.0 → below-floor = honest
  no-wall. Scorecard with floor: 9/9 correct-or-honest.
- Verdict: the untrained decider problem is SOLVED by BM25+floor. Remaining
  misses are wall-coverage gaps, not decider gaps → wall growth (M3) is next,
  and the trained tev1's future job shrinks to learning the floor/rerank.

## M3 — tev1 verifier (designed by the M2 scale test, 12-08)
The scale test found BM25 rank saturates on dense walls (every ask shares
vocabulary; out-of-wall probes scored BETTER than in-wall). That saturation
is the tev1 job spec — owner confirmed: "this is why we use a tev1, we know
how to train them."
- **Job**: lookup verification, NOT routing. Input: (ask, BM25 top-k patches,
  rank, term coverage) → verify/verify-floor/none.
- Recipe: fleet-known (smartrout tev1 lineage), 0.8B-class decider.
- Untrained tiers stay: wall=recall, BM25=routing, floor=silence.

## M4 — fan-out build (DONE 12-08, three parallel lanes, one file each)
- **coverage.py** — coverage-gate experiment: coverage ≥ 0.75 separates real
  from nonexistent lookups at scale (96.7% balanced vs rank floor's 50%).
  Integrated into the engine: BM25 ranks per-candidate, coverage gates, hybrid
  fallback (rank ≤ -3.0 AND coverage ≥ 0.5). Fleet bug found & fixed: gating
  only the global rank winner lets a wrong agent's rank shadow the right one.
- **miner.py** — corpus miner: stdlib docstrings → pylib.seed.json (1419
  patches, 701 objects, deterministic sha256-verified). 5/5 validation asks
  gate-pass, 4/5 semantically right. Proves walls grow from real text with
  zero hand-authoring. Known gaps: C-APIs have no docstrings (honest gaps);
  docstring verb law = summary-line-leading verb.
- **react.py** — MORTAR-INSTRUCT-REACT: multi-turn REPL with object
  carry-over ("clean it" → last object), headless demo verified 6/6.
- Fleet: 10 mortar-agents (9 toy domains + pylib). Scale fixture quarantined
  in fixtures/. Engine: mortar.py (wall+BM25+coverage+fleet), harnesses:
  mortar_scale.py, coverage.py.

## M4.1 — wave-3 infrastructure (DONE 12-08)
- **serve.py** — HTTP API :8765 (/ask, /agents, /health, optional stitch
  pass ~1s warm). Mortar is now callable fleet-wide. Verified 5/5 curls.
- **bench.py** — 68 gold cases, 94.1% pass, deterministic, exit-gated at 90%.
  Four known_bugs = M3 fuel: 3 gate-strictness recall misses (rank −2.48…−2.94
  + coverage 0.50–0.60 on real patches), 1 true hallucination path (phrasing
  fragility: "will not start" passes pylib logging at 0.75 coverage).
- **tev1_data.py** — M3 dataset DONE: 6000 train / 1200 val
  (gold 4200/840, wrong_action 900/180, no_wall 900/180), zero overlap
  (md5-verified, byte-identical reruns), foreign objects substring-verified
  clean, wrong_action double-filtered, per-domain gold balance. tev1 training
  can start on the owner's word — recipe is fleet-known (smartrout lineage).
- Fleet: 12 mortar-agents (+cooking, +electronics). Keyword lane is DEAD
  under pylib's shadow — bm25+coverage is the canon lane. tev1 verifier
  (M3) inherits: the 4 bench known_bugs are its first hard cases.

## M4.2 — wave 4 + tuned floor (12-08)
- **sweep.py** — 15-config gate sweep, bench-gated: BM25_FLOOR −2.2 + gate
  0.75 → **98.5% (67/68), route 100%**, all 3 recall misses recovered,
  constants-only, APPLIED to mortar.py and bench-confirmed (exit 0).
- Finding: the mower hallucination ("will not start" → pylib logging, rank
  −7.29 coverage 0.75) survives ALL configs — the hybrid rank branch admits
  it structurally. CONSTANTS CANNOT FIX IT. This is the tev1 verifier's
  first required case; a structural gate change is its alternative.
- **PRESENTATION.md** — the talk track: "attention is the semantic search",
  mapping table, every number, demo script, honest boundary. 1284 words.
- Remaining wave-4 lanes: godot_miner (second corpus), react context chains,
  client.py integration doc.

## M4.3 — V5 object-anchor gate (APPLIED 12-08)
gate_prototype.py tested 6 structural variants; V5 (candidate must be
object-anchored by a query content word — the object-first doctrine as a
gate predicate) closed the constants-proof hallucination class: mower, saw,
"please start it" all silent; 5 unseen leaks killed. Bench 95.6% (route
recall cost: synonym-only asks like "match a pattern with regex" now honest-
silent — that residue IS tev1's future job). Adversarial bonus: in-wall
"the boat will not start" now routes workshop instead of leaking.
Known limit (honest): everyday nouns that are also library object names
(generator, thread, socket) can still collide — noun-collision corpus
expansion before trusting 100%-class numbers.

## M7 — composition DEMONSTRATED (12-08, the reviewer's challenge answered)
Baseline measured → compose v0 honestly refused (lexical boundary) →
relationships.py traversal crossed it: 5-edge causal chain across 3
independent walls (solar.charge-controller →supplies→ appliance-priority
→adds-branch-to→ circuit.load →raises→ overload →cuts→ battery.charging
→trips→ disconnecting), wall-evidenced per step, 5 unverified edge
conditions stated separately. Honest limits: hand-authored edges, one
world-triple, conditions unverified (0 checked). Next: auto-mined edges,
more worlds, condition checking against the ledger's observations.

## M6 — Mortar for the languages (owner direction 12-08)
"the mortar of python/c/java" — language docs as walls: pylib proved the
pattern (real stdlib docstrings, rank −19 answers). C ADMITTED (618 patches
from 596 man pages, bench 92.5%); Java mined (3,678 JDK-25 patches) and
banked in fixtures pending governance.

## M9 — THE APPETITE (in build, owner word 12-08)
The wall-growth trigger daemon. Four triggers, priority order:
1. Refusal pressure (primary): audit UNKNOWN clusters ≥3 hits on shared
   content words → work order. One refusal = noted, not built.
2. Ledger events (world-first): signals naming a wall-less object prove it
   exists — the box builds from observed history.
3. Traversal pressure: composed paths through thin nodes demand that box.
4. Miner opportunity (informational).
Pipeline: work order → builder (miner/author) → ADMISSION LAW → join.
Law: the trigger comes from Mortar's own honest signals, never from
guessing. The silence names its own cure; the ledger names its children.
GPU trade-off recorded (owner decision): 92k context kept, experts on CPU,
gen ceiling ~14.9 tok/s — KV+attention fill the 6GB card at 94k ctx
(measured, NO_FIT_FOUND across all expert splits); hardware revisit later.

## M1+ (not started, need owner word)
- tev1 verifier (M3 spec above) — now confirmed needed on REAL corpus too:
  fnmatch docs out-rank `re` (miner validation ask 5)
- fleet governance: big generic walls (pylib) outrank toy domain walls on
  generic English → domain-priority/affinity needed
- stitcher-LM for fluency (pylib answers are raw docstring fragments)
- wall quantization/independent swap (the Qwen4 `--ple` trick)

## Reference
- Qwen4 engram bench (Lappy, 2026-12-08) proves SSD-resident tables at scale.
- NOTES.md holds the design seed and naming law.

## M12 TEST PLAN — the three acceptance tests (written 12-08, fires on owner go)

Phase 0 — ACCUMULATE: sensors.py --stream 120 (30s intervals, ~1h real
history into data/observations.jsonl). Gate: >=100 clean samples, honest
gaps, restart-persistence at history scale.

Phase 1 — HISTORICAL RECONSTRUCTION: 5 random positions; disk/mem/load at
sample N answered from ledger positions ONLY (no LLM, no interpolation).
Gate: 5/5 correct, position-cited, OBSERVATION-labeled; restart mid-test.

Phase 2 — CAUSAL INVESTIGATION: inject a real incident (2-core CPU load,
90s — the do-operator for real, ground truth by construction). Gate:
Neurion ranks the injected cause #1, answer labeled INFERENCE, sequence !=
causation visible in the audit.

Phase 3 — PREDICTION VS OBSERVATION: MC projects load/memory N+k ahead;
reality arrives; Brier-scored. Gate: >=10 predictions, Brier reported,
>=0.8 predictions verify >=70% (small-sample error bars stated).

Phase 4 — REPORT: three tests + five-class labeling audit + failure ledger.
