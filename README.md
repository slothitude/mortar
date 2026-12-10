# MORTAR

> **Mortar is really prepositions** — it owns everything language says *between* the things.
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

**The space itself is preposition space** — named axes, not learned ones. Objects are points located by prepositional coordinates; traversal is motion; the Ledger is the trajectory log; Monte Carlo samples possible regions. Earth (physical relations) and Sky (abstract relations) are two navigation modes over one graph. And the invariant: **P → N** — every preposition is a directional retrieval instruction whose destination is a noun node. Records are executable: resolving one walks from the subject, follows the operator, arrives at the destination's wall evidence — or fails honestly.

**The bottom-up layering, as a data model**: WORLD (observations produce evidence) → **AIR** (free organs — distinctions discovered from observations, floating unbound, each known by its evidence signature) → **BODIES** (organs bound into coherent assemblies by recurring interaction, proven by prediction and by the do-operator's common-cause control) → **LANGUAGE** (names and navigational signals pointing into the world). Nouns and verbs are linguistic roles — a noun names a body, a verb names a binding — not the definition of the medium. Air is the population of everything discovered but not yet joined. And per the 12-09 refinement: **organs are transformations that keep reappearing in observations** — the synthetic closed loop discovered six of them blind, identified Earth/Sky as the strongest disjoint rotation pair, composed them on 500 unseen states (RMSE 0.0016), and refused the strongest merely-correlated pair by intervention. See `BODIES_EXPERIMENT.md`.

## See it live

- **retromonkey.com.au/omni/** — the public showcase: the architecture animated, and a working Mortar demo (ask anything — instant provenance-cited answers or honest silence, your choice of question)
- **retromonkey.com.au/chat/** — the full console (Telegram-gated): Omni with the agent loop, artifacts, skills, memory, docs, subagents
- **retromonkey.com.au/cc/client_example.md** — the machine contract: any agent with the token talks to Omni's full gated loop from anywhere

## The tiers — each does exactly one job

```text
  TENSE ROUTER  dispatches   past → ledger · future → monte carlo ·
                             present → walls · cross-world → graph/compose
  the WALL      recalls      SQLite FTS5 walls of pre-written signposts,
                             keyed by object — mmap'd, SSD-resident
  BM25          routes       1994's finest: term matching, zero training
  COVERAGE      gates        "did the wall cover your words?" — if weak,
                             honest silence instead of a guess
  the GRAPH     traverses    first-class edges with validity conditions —
                             walks the causal chain where words don't reach
  the STITCHER  smooths      one small model (4B), joins fragments only —
                             optional, 0.7 s, facts preserved exactly
  LEDGER        sequences    Godot-style signals + gates: events, order,
                             happens-before. The log IS the history.
  MONTE CARLO   projects     N counterfactual ledgers — the future as a
                             distribution with its causal paths attached
  AUDIT         explains     the cognitive ledger: walls probed, evidence
                             selected, gates fired, what remains unknown —
                             every answer carries its reasoning trail
  the APPETITE  grows        four triggers: refusal clusters, ledger events
                             on wall-less objects, traversal pressure, miner
                             offers ("an offer is not a demand")
  the TEACHER   learns       on refusal, asks Qwen4, mines the answer into
                             provenance-tagged patches, never asks again
  NEURION       learns       the time domain's unit: exact temporal core +
                             plastic causal sheath + interventional tier —
                             causal strength earned by do-operator, not guessed
  RECORDS       address      relationships as first-class facts: 9 typed
                             preposition operators, provenance, ledger refs —
                             transitions supersede, never delete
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
| Monte Carlo machinery | **5/5** — determinism, monotonicity, path soundness, degenerate collapse, silence |
| Neurion confound discrimination | **PASSED** — decoy weight collapsed 0.260 → 0.024 by do-operator intervention; true cause stayed high |
| The learning wire | refusal → Qwen4 → **5 provenance-tagged patches** → admitted → the same question answered |
| Composition discovery | **5/5 criteria** — 4/4 held-out pairs discovered by composition, 0 invented, ambiguity + insufficiency honest |
| Rule discovery (M13) | the composition RULES hidden — the rule **DISCOVERED** from raw edges alone; **12/12** predictions true, FDR 6.9% |
| Temporal entity discovery | **6/6 entities, 0 labels** — births and deaths discovered (E born at tick 100, F died at 120); prediction beats noise floor |
| Organ system (Phases 1–4) | synthetic **7/7** + real data honest: confidence withheld, variation refused, 0 invented |
| SWE navigation | Tier A **file-hit 12/12 delta** on home repo; Tier B fn-hit **Δ+1** on external astroid (file-level saturated by Qwen4 training knowledge — honest ceiling) |
| M12 reality acceptance | **all three PASS** — reconstruction 5/5 position-cited; do-effect **−1.000** measured on real interventions (sequence≠causation visible in the audit); Brier 0.000 (honest plateau caveat) |
| External calibration (M14) | projector graded against held-out reality for the first time: **Brier 0.137 vs 0.170 base-rate null** — beats the null on real data; 15 scenarios, 820 questions, thresholds frozen pre-scoring |
| Signpost provenance | every audit line carries `source=qwen4 confidence=teacher` vs `seed/curated` vs `miner/mined` — **"stored" and "true" stay visibly distinct**; answer behavior byte-identical |
| Rule discovery (M13) | the composition RULES hidden — the rule **DISCOVERED** from raw edges alone; **12/12** predictions true, FDR 6.9% |
| Clause mining (M15) | 9,868 clause-level records, graph **59×** — real-English rule discovery still **NULL**, now with the reason: hub nouns concentrate chains; the criterion rewards diversity real docstrings lack |
| Rule discovery (M13) | the composition RULES hidden — the rule **DISCOVERED** from raw edges alone; **12/12** predictions true, FDR 6.9% |
| Temporal entity discovery | **6/6 entities, 0 labels** — births and deaths discovered; prediction beats the noise floor |
| SWE ladder (A→B→C) | fn-hit **61% vs 35%** at Tier C scale (23 tasks, 6 repos); file-level saturated by Qwen4 training knowledge — the honest ceiling |
| **Body emergence — replicated** | 30 worlds, gates pre-frozen (manifest committed before any run): Mortar **100% true-body recovery, 60/60 decoys refused, 0 false bodies**, lift **parity with object-centric clustering** (paired diff +0.017 z, CI straddles 0) vs slot-attention 0% recovery / 0% refusal. Decision rule pre-committed, verdict **SUPPORTED** (2a620bd). The trade-off seen at benchmark scale was sampling noise: the causal gate costs nothing measurable |
| **Organ emergence + lifecycle (exp 3)** | counts EMERGE, never supplied: noun 9 vs 8 true, verb **6 vs 6 exact** (ARI 0.758/0.687 on natural-language sentences from the walls' own vocabulary); 368 ledger lifecycle events (born 45, merged 209, dissolved 4; bodies born 19, grown 9, dissolved 12); hidden associations recovered (battery*charge 12.85 lift, dog*walk 10.24); the planted storm-decoy REFUSED (delta +0.000) while a true pair confirmed on the same verb organ (957e6b5) |
| **Preposition stars navigate** | stars as explicit graph nodes: Earth multi-step route recovered (Reservoir→FROM→Pump→THROUGH→Filter→…→INTO→Tank), Sky multi-step (Observation→INTO→Evidence→FOR→Hypothesis→ABOUT→Theory), ambiguous destinations BOTH retained. Then grounding: star meanings LEARNED from journey statistics alone — definitions never shown; Earth stars grounded by geometry (87.9%), Sky by journey distribution; the THROUGH/PAST cell 26.5% on geometry → **96.9% with learned noun-community features**; FROM/INTO discovered as inverses (cd4faea) |
| **The learning loop, exercised** | observe → discover → assemble → **predict → test → REVISE** → remember: a world whose rules change midstream — shift detected via its own prediction error (lag 0–3 episodes), the dead body dissolved only after the shift, the new body bound fresh (do-effect +0.99), the persistent body preserved, the decoy refused in both phases, and the no-shift control produced ZERO revisions (e56c8ab) |
| **Error-driven self-restructure** | learn → freeze → contradict → restructure: the stale binding's break-record names the exact failing episodes (r +0.94…+0.98 held, then −0.38/−0.29/−0.13), the body split + dissolved, the new pair bound at do-effect +0.99, sibling decoys still refused — source-scanned: zero latent organ names in the revise/propose/do paths (c546df3) |
| **World projection (MC futures)** | split anticipated **4.9× above base rate** before it happens (P 0% → 11.4% → 53.0% vs 10.8%); the do-refused decoy projects at max 12.6% — strip the causal memory (correlation-only control) and it jumps to **76.6%, the top projected binding**: consistency ≠ truth, the causal gate sets the priors (851befb) |
| **F1 ablation — silence buys correctness** | gate ON vs OFF formal A/B: ON 72/80 honest-score (90.8% answerable, 2 hallucinations) vs OFF 7/80 (10.8%, **15 hallucinations**); 65/80 rows differ, every one ON-pass→OFF-fail; the cost of honesty is **+80.0 pts**, not a refusal tax (d759a78) |
| **AGI-2 probes — the gaps measured** | 1,120 AGI-2 tasks on disk; symbolic axis: canonicalization collapse **0/3,083 pairs** — a paradigm gap (counting/ordering/direction semantics), not a relabel · compositional: matched cohorts **0%/0%** at depth ≤3, depth-4 added zero chains — vocabulary, not depth · contextual: relation-record predicates captured **nothing new** (0.52% unchanged, pair-set identical) — the basis lives elsewhere. ARC_AGI2_GAP_ANALYSIS.md + AGI-2 probes (8cbcfd4, arc_predicates 7095207) |
| **AGI-2 entry build — underway** |
| **AGI-2 entry build — underway** | 1,120 AGI-2 tasks on disk; the three gaps probed and MEASURED (symbolic: paradigm gap, canonicalization collapse 0.00% — needs semantic operators, not relabels · compositional: 0/0% matched cohorts — vocabulary, not depth · contextual: 0.52% conditional-collapse, relation-record predicates captured nothing new — the basis is elsewhere). The entry build fired: semantic operators (counting/ordering/direction with parameters derived from measurement), primitive breadth (extraction + context-recolor — the composition lane's named closers), and the contextual-basis research (measuring what AGI-2's rule scope actually lives on across failing-task pairs) |
| **ARC-AGI** |
| **ARC-AGI** |
| **ARC-AGI** | 400 training tasks, loader + grid adapter (cells-as-nouns, shapes-as-organs, prepositions); honest **0/3 → 6/10** after the drawing-operator vocabulary ("let mortar draw") — draw_line, spiral, symmetrize, extend, connect, component_recolor DISCOVERED per-task; 4 abstentions name their exact gaps (M13 law: a rule must reproduce EVERY train pair, else no rule) |
| Prior art | 10 systems + open sweep: **IBM Watson DeepQA is the closest** (extractive no-generation, confidence-gated silence); the defensible claim is a new **assembly** — zero-model answer path, silence as a structural gate, preposition-space theory — not a new *type* |
| Fleet deployment | **live on the network** — Lappy :8765, 26 domains, tense-dispatched, audit trails with provenance, the qwen4-brained verifier in the gate, appetite growing |
| The walls remember the home | Mortar's BM25 runs the **lore recall** of the home agent chain — every agent decision (route, auth, outcome) lands in an append-only ledger the walls can search ([[home-agent-chain]]) |

## The laws

1. **Speed law** — Mortar pays at wall-build time, never at answer time. A reply already exists on the wall before you ask. Upgrades may add latency only to parts that actually run; never regress to generating every word.
2. **Coverage law** — rank saturates on dense walls; query-relative coverage separates real lookups from near-wall noise. Rank ranks, coverage accepts.
3. **Honest silence** — a weak lookup is a *no answer*, never a guessed one.
4. **Time law** — wall-clock is irrelevant; signal order is the logic. *"The ball fell before it hit the floor"* is one causal link: before = position in the ledger.
5. **Temporal law** — never confuse remembered reality with imagined possibility. The past is the Ledger (what did happen); the present is what the evidence supports (continually reconstructed); the future is the Monte Carlo (what might happen — each trajectory a hypothesis, never a fact).
6. **Fixation law** — density is not truth. Attention and evidence are different currencies: a self-feeding loop may grow forever as a speculation cloud, but promotion to fact requires the do-operator or the admission law — never intensity.
7. **The bottom-up law** — World → Observations → Organs → Bodies → Language. Observations produce distinctions; distinctions reveal regularities; regularities give birth to organs; relationships between organs give rise to bodies. The air is a continually growing population of discovered possibilities.

## Quick start

```bash
pip install nothing        # stdlib only
python tense.py            # THE FRONT DOOR: past→ledger · future→monte carlo · present→walls
python mortar.py           # fleet demo across the mortar-agents
python mortar.py bm25 "the dog needs a walk"
python mc.py               # the projector: 10,000 counterfactual worlds
python relationships.py    # the causal graph: edges, conditions, traversal
python react.py demo       # MORTAR-INSTRUCT-REACT: multi-turn, object carry-over
python teacher.py          # the learning wire: refuse → ask Qwen4 → learn forever
python bench.py            # the gated suite — exit 0 or the engine doesn't ship
python mc_bench.py         # the projector's gate — determinism, monotonicity, collapse
python composition_discovery.py  # discover relationships never directly observed
python rule_discovery.py         # M13: the composition RULES hidden — found from edges alone
python entity_persistence.py     # temporal discovery: entities, births, deaths — 0 labels
python git_ledger.py             # the repo's own history as a causal ledger
python swe_harness.py            # the SWE A/B: navigation vs no-navigation
python drives.py                 # hunger + fixation — drives that prioritize, never validate
python serve.py            # HTTP API :8765 → ask /agents /appetite /tense /neurion /health
python client.py "how do I parse json"   # from any lane, any machine
```

Fleet: **20 mortar-agents** — twelve household worlds + the language walls (**pylib** 1,419 CPython patches · **c** 618 man-page patches · **git** 3,227, carry-anchor governed) + **walls the system taught itself** (the teacher's lessons join after admission). Grow it three ways: mining (`miner.py`, `c_miner.py` — any corpus becomes an agent), the appetite (refusals cluster into work orders), or the teacher (asks Qwen4, learns forever).

## Architecture

```text
                    ┌── past ──▶ LEDGER       one history, evidence
ask ──▶ TENSE ROUTER┼── future ▶ MONTE CARLO  N counterfactual worlds
                    └── present
                         ├── single wall ──▶ BM25 + coverage + stitch
                         ├── no wall ──▶ honest silence ──▶ appetite
                         │                    └─▶ teacher ──▶ learn
                         └── multi-world ──▶ GRAPH TRAVERSAL
                                              (edges + validity conditions)
```

- `mortar.py` — engine: walls, BM25, coverage gate, V5 object-anchor, fleet routing
- `tense.py` — the front door: past/future/present dispatch
- `bus.py` / `ledger.py` — signals, gate chains, parallel chains, happens-before
- `relationships.py` — first-class edges: direction + validity condition + traversal
- `mc.py` / `mc_bench.py` / `calibration.py` — the projector, its machinery gate, its calibration bank
- `neurion.py` / `intervention.py` — the time domain's learning unit and its do-operator
- `audit.py` — the cognitive ledger: typed reasoning trails, position-cited
- `records.py` — relationships as addressable facts: 9 typed preposition operators
- `appetite.py` — the growth trigger: all four triggers live
- `teacher.py` — the learning wire: refusal → Qwen4 → provenance-tagged patches → admission
- `react.py` — the instruct-react loop; `serve.py` / `client.py` / `godot/mortar_client.gd` — the fleet face
- `miner.py`, `c_miner.py`, `godot_miner.py`, `java_miner.py`, `edge_miner.py` — corpus and edge miners
- `bench.py`, `sweep.py`, `coverage.py`, `bench_collision.py`, `gate_prototype.py` — the gate and its lab
- `composition_discovery.py` / `rule_discovery.py` — discovery by composition; the rules themselves hidden (M13)
- `entity_persistence.py` — temporal identity tracking: births, deaths, persistence — 0 labels
- `organs.py` / `organs_real.py` / `discovery_validate.py` — the organ system: compartments discovered from evidence
- `drives.py` — hunger + fixation: drives that prioritize, never validate (the fixation law)
- `git_ledger.py` / `swe_harness.py` / `swe_astroid.py` / `tier_c.py` — the SWE ladder: the repo's history as a causal ledger, the A/B harness, the staged Lite sample
- `data/tev1_*.jsonl` — the verifier's training set, shelf-stable
- `awfa_extract.py` / `awfa_ingest.py` — the AWFA manual lane: OpenCV figure extraction + extractive distillation into the firstaid wall

## The AWFA wall — a real manual, with pictures (12-10)

The firstaid wall stopped being a folk seed. The owner's AWFA First Aid
E-Manual (131 pp) is now **31 treatment patches** — DRSABCD through snake,
spider and marine envenomation — whose signposts are **the manual's own
sentences** (extractive: PDF wraps re-joined, acronyms preserved,
per-patch provenance "AWFA E-Manual documented"; the curated burn/sprain
entries it superseded were retired).

`awfa_extract.py` pulls the figures — fitz locates each placement rect,
**OpenCV** crops to the true non-white bbox, drops icons/rules/banners,
dedupes by hash: 171 embedded → **113 clean PNGs**. `awfa_ingest.py`
distills the topics and assigns figures from **CURATED_FIGURES** — every
figure hand-reviewed on contact sheets, because page ranges leak
neighbours (the snake patch used to show the funnel-web from p102's
spider section). Stems validate against the inventory at ingest; bad
lists can't ship silently.

The image lane itself: the wall build carries a `patch_images` table,
`MortarAgent.wall_images()` reads it (degraded read — walls built before
12-10 honestly have no figures), `ask_bm25(images_out=)` hands the
winner's figures out-of-band so the reply string keeps its wire shape,
and `/ask` responses carry domain-prefixed `images[]` — absent when the
patch has none. Never invented.

Also 12-10: **short asks always consult the verifier.** "hello" scored
coverage 1.00 — one term present is trivially "decisive" — and admitted
the gitignore doc; "are you there" came through the rank floor onto a
pydicom test page. Both served doc fragments as verified wall answers
with tev1 never asked (consult on those exact candidates: REJECTED /
UNKNOWN). The fix: ≤2-content-word asks pay the ~1.4 s consult; real
lookups (3+ content words) keep the fast path.

## Roadmap

- **tev1 verifier** — dataset banked; the serving gate now runs the **qwen4 brain** (few-shot exemplars fixed the collision class the 0.5B hallucinated — honest negative recorded: d1-2B as verifier scored 63.3%, crisp criteria are d1's game, exemplar judgment is not)
- **signpost provenance** — ✅ done: every signpost carries its source and confidence; "stored" and "true" stay distinct
- **edge quality** — mined edges are proposals (27% in-world rediscovery measured); traversal + operator typing upgrade them to verified connections
- **external calibration** — ✅ done: the projector beats the base-rate null on held-out reality (Brier 0.137 vs 0.170)
- **stitcher-LM v1** — fluency only at the joints, never per-word
- **rule discovery, wave 2** — clause-level mining narrowed the real-English null to hub concentration; the next lever is operator-typed records

## ARC Prize 2027 — the competition push

**ARC is the arena where Mortar's discipline is the design philosophy**: rules discovered from a handful of observations, held-out truth never self-graded, composition over memorization. Non-LLM systems are explicitly legal — *"The leaderboard is open to all model types"*; the starter kit ships a CPU profile *"suitable for non-ML agents"*; the Kaggle eval runs internet-off.

- **The field**: ARC Prize 2026 closed Dec 4 2026 — winner **91.25%** ($427.5k), a compute-and-team result. Target: **ARC Prize 2027** (ARC-AGI-4, promised Q1-2027; historical pattern opens ~Mar 25, submissions due ~Nov 2). 2027 rules don't exist yet — rules-watch is milestone M0.
- **Where we are**: 400 training tasks loaded; grid adapter (cells as nouns, shapes as organs, spatial prepositions, BECAME/MOVED/ADDED/REMOVED observations); a drawing-operator vocabulary (draw_line, connect, extend, symmetrize, spiral, surround, fill_rect, stamp, count_place, component_recolor) discovered per-task under the M13 law — **6/10 honest on training tasks, every abstention naming its gap** (the abstention audit is part of the result, not an apology).
- **The rule that shapes the entry** (2026 scoring, verbatim): *"you should predict exactly 2 outputs for every test input grid"*; *"If any of the 2 predicted outputs matches the ground truth exactly, you score 1 for that task, otherwise 0."* Blank scores 0, identical to wrong; no partial credit — **honest abstention is fatal as submission behavior**. So it becomes internal policy: abstain inward, emit the two best-effort grids outward, disclose the abstention rate in the writeup. The honesty law governs what Mortar claims, never whether it shows up.
- **The honest tiers**: the **paper track (ideas-over-score) is the primary lane** — winnable on the theory and discipline that already exist. A mid-board leaderboard entry (25–50% on public eval) is possible if the compositional rule layer lands by 2027. The top-3 prizes are the tier above — not our game, and pretending otherwise would break every law on this page.
- **Owner gate**: the open-source mandate (own code CC0/MIT-0 **before** receiving private scores) is an entry precondition.
- **Full plan**: `COMPETITION_PLAN.md` (rules, dates, scoring verbatim, M0–M6 dated backwards from the assumed deadline, risks). Prior-art ground truth: `PRIOR_ART.md`.


## The papers

| Paper | Claim | Status |
|---|---|---|
| `ARCPOSIUM_PAPER.md` — *The Answer That Cites Its Wall* | honest silence as a structural guarantee in a zero-model answer path | draft complete, 36-row evidence table, F1 answered |
| `BODIES_PAPER.md` — *Predictive Coherence Is Not Structural Membership* | intervention-based binding vs correlation-first alternatives; replication SUPPORTED (30 worlds, pre-registered) | draft complete, benchmark frozen at f14250d |
| `PRIOR_ART.md` | Watson DeepQA named closest; the defensible claim is a new assembly, not a new type | committed |
| `COMPETITION_PLAN.md` + `ARC_AGI2_GAP_ANALYSIS.md` | ARC Prize 2027 entry: rules, dates, the three measured gaps | committed |

## The failure registry

`FAILURES.md` curates every named failure — the storm hidden inside the dry organs, the transient verb churn, the 329 refused fragments, the ARC abstention audits, the real-English null — because where the architecture struggles is as informative as where it wins.

## Honest limits

Mortar can only say what its walls hold — by design. Its recall inside a world is bounded by wall coverage; its fluency by the stitcher; its certainty by a threshold that a tiny trained verifier will eventually own. It does not pretend otherwise — that's the point.

---

*Built in one day. Python stdlib only. Author: slothitude. Mortar pays at wall-build time, never at answer time.*
