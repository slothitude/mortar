# ORGANS — Phase 1 Integration Report (12-08)

The organ-system build (compartment discovery for noun/verb nodes) integrates
into MORTAR's existing architecture. This report documents what exists, what
the compartments attach to, and where the boundaries are — per the spec's
rule 1 (inspect before editing) and the owner's boundary decision (Mortar is
the implementation home; the_book is a future tenant).

## 1. Existing node schemas

- **Wall patches** (`mortar.py` Fleet, `agents/*.seed.json`): the current
  "node" unit is a wall patch — {object, object_keywords, action,
  action_keywords, signposts[], provenance?}. Objects are addressable as
  (domain, object) pairs. 17 walls, ~4,900 patches fleet-wide.
- **Relationship records** (`records.py`): RelationshipRecord — {rid,
  subject, operator (9 typed prepositions), object, valid_when, state
  (active/superseded/retired), provenance, evidence[], ledger_refs[]}.
  Addressable as r####. Transitions supersede, never delete.
- **What compartments attach to**: the organ schema hangs OFF wall objects
  and relationship records — a node_id like `battery.charging` addresses
  both its wall patches and any organism model. No new node namespace.

## 2. Existing relationship schemas

- `relationships.py`: Edge = (src, dst, rel, condition) over (domain, obj)
  nodes; WorldGraph with traverse/explain; NODE_WORDS as pointing vocabularies.
- `records.py`: 9 typed preposition operators, each with a computable check
  (True/False/UNKNOWN); UNKNOWN is first-class (never guessed).
- **Boundary**: compartments add INTERNAL state to nodes; they do not replace
  or re-type edges. A compartmented node still traverses identically.

## 3. Existing event representation

- `bus.py`: Signal (domain, obj, act, payload) + Bus log — position-ordered,
  no clock in causal answers (the time law).
- `ledger.py`: Ledger over the bus log — happens_before, history(pattern),
  chain_of(obj), resume(obj).
- **Event-nodes as objects** (canon, next deepening): the organ system's
  verb-process models are the first consumers of this — a MOVE process
  compartment records its state transitions AS ledger signals.

## 4. Existing Ledger interfaces

- `Ledger.history(pattern)`, `.happens_before(a, b)`, `.chain_of(obj)`,
  `.resume(obj)` — all position-based (time law: order = position, never clock).
- `Ledger._pos` resolves Signals or pattern dicts (identity scan for
  non-Signal entries — the audit lane's fixed position bug is the precedent
  for careful position semantics).

## 5. Existing provenance mechanisms

- Five evidence classes (canon): direct observations · recorded facts ·
  derived conclusions · predictions · unknown/unverified.
- Provenance fields in production: taught_by=qwen4 (teacher),
  mined-preposition (operator miner), observation (sensors), hand (authored).
- **Compartment law**: every discovered compartment carries its evidence refs
  and discovery provenance; interpretation (semantic labels) is a SEPARATE
  provenance class applied only after discovery (discovery first,
  interpretation second).

## 6. Existing traversal APIs

- `relationships.WorldGraph.traverse(start, goal, max_depth)` — all simple
  paths, conditions carried per edge.
- `compose.py` — multi-wall fragment assembly with honest insufficiency.
- `mc.py` Projection — counterfactual walks over the causal graph.
- **Boundary**: rotation-based navigation (rotation_prototype.py) is an
  EXPERIMENTAL layer (Phase 9 per the spec) — the graph remains the
  authoritative destination resolver (spec 3.6: do not replace exact graph
  destinations with approximate vectors).

## 7. Existing tests and conventions

- `bench.py` — 80-case gated suite (exit 0 required; ≥90%).
- `mc_bench.py` — 5/5 machinery tests (determinism, monotonicity, path
  soundness, collapse, silence).
- `calibration.py` — Brier bank (self-consistent; external truth set pending).
- Convention: every new tier lands with its own gate, failures ledgered,
  deterministic outputs, no RNG in assertions.

## 8. Six-layer implementation boundaries

| Layer | File(s) | Organ-system touchpoint |
|---|---|---|
| 01 Perception | serve.py, tense.py, client.py, sensors.py | observations ARE compartment input u(t) |
| 02 Objects | walls, records.py | organisms attach to object nodes |
| 03 Relationships | records.py, relationships.py | unchanged (compartments don't re-type edges) |
| 04 Pathways | traversal, compose | unchanged (traverses compartmented nodes identically) |
| 05 Time & Events | ledger.py, bus.py | verb-process compartments emit state transitions here |
| 06 Intelligence | mc.py, neurion.py, teacher.py | **the discovery engine lives here** (Phase 4) |

## 9. The Neurion — the two-timescale starting point

`neurion.py`'s Neurion is already a 2-compartment organism in the spec's
sense: an EXACT CORE (slow, temporal statistics — τ large, retains history)
and a PLASTIC SHEATH (fast, causal strength — τ small, bounded local updates).
Its validated behavior (confound discrimination, do-operator integration) is
the evidence that two-timescale compartments separate meaningful dynamics.

The organ system GENERALIZES this: from 2 fixed compartments to k DISCOVERED
compartments per node, with BIC-selected counts, stability requirements, and
INSUFFICIENT_EVIDENCE honesty. The Neurion's learning contract (held-out
truth, never self-graded) becomes the discovery engine's contract.

## 10. Integration points (Phase 2 targets)

1. `organs.py` — NodeOrganism + Compartment schema (spec section 5 shapes,
   adapted: no invented candidate_function; discovery_status enum with
   INSUFFICIENT_EVIDENCE first-class).
2. Attachment: organism models keyed by node_id (domain.obj), stored in
   data/organism_models/ — NOT inside wall seeds (walls stay pure).
3. The discovery engine (Phase 4, not yet authorized) reads observations
   from the sensor lane's data/observations.jsonl pattern + ledger history.
4. teacher.py interpretation pass (Phase later): semantic labels for
   discovered compartments, provenance=interpreted, separate from discovery.

## 11. What Phase 1 does NOT do

- No compartment code (Phase 2).
- No discovery experiments (Phase 3).
- No changes to walls, records, edges, traversal, or the ledger (the spec's
  preserve-list).
- No rotation work (spec 3.6: experimental, Phase 9).
