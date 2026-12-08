# MORTAR — design seed (2026-12-08)

Side project. Canon name christened by the owner ("that's a cool name").

## Thesis (owner, 12-08) — the presentation line
**"Attention is the semantic search." Mortar is that claim, built.**
**Mortar: the glue of the English language** — the wall stores the connecting
tissue of English (Zipf's glue: few forms, massive frequency) keyed to the
bricks the decider lays. The hot-set skew IS Zipf's law on SSD.
**Glue words are the graph connections** — content words = nodes, glue = edges;
a phrase = a pre-verified motif (small subgraph); the wall = a motif library;
BM25 = node matching, coverage = edge-consistency, stitcher = motif gluing,
gates = ordered traversals. LLM attention = the same graph walk, learned and
softened. Mortar keeps the graph explicit, on disk, and refuses to walk edges
that don't exist.

A transformer's attention is a soft semantic lookup: query·key scores a
memory, weights pick what matters, the blend becomes context. Mortar runs the
same shape with discrete parts — the ask is the query, BM25 is the Q·K score,
coverage is the weight gate (which lookups to trust), the phrase wall is the
key-value memory, the stitcher is the output projection. Same computation,
swapped softmax → retrieval: inspectable, sub-millisecond, honest silence
instead of confident hallucination. Qwen4's engram — a 20B-param keyed table
bolted on at layer 2 — is the industry conceding the same point in hardware.


## M5 seed (owner, 12-08) — the signal layer
Mortar's gap = TIME and SEQUENCE OF EVENTS. Owner's fix: Godot's signal idea.
- `signal` = typed event from a turn: (domain, object, action) + timestamp
- `connect` = agents subscribe to each other's events (cross-domain reflexes)
- gates = ordered await-chains: a process is signal-linked steps
- potential parallelism = independent chains run concurrently; the bus is the
  only sync point (per-agent walls already isolate state)
- signal log = walls gain tense ("done Tuesday") — sequence memory
- DESIGN LAW: the bus orchestrates, the walls still answer. Signals sequence
  retrieval; they never replace it. SSA canon: signals propose, gates authorize.
- TIME LAW (owner, 12-08): wall-clock time is irrelevant; SIGNAL ORDER is the
  logic. "The ball fell before it hit the floor" = one causal link, not two
  timestamps. Before/after = position in the signal log (happens-before).
  Gates enforce causality; the log IS the history.
- THE TIME DOMAIN'S NAME: **LEDGER** — christened by the owner (12-08).
  Building ledger board = the structural member everything attaches to;
  record ledger = the ordered history. The log IS the history; the bus IS
  the member everything hangs on. Canon.
- THE TRINITY (external review, owner-adopted 12-08): walls remember WHAT IS
  KNOWN; the Ledger remembers WHAT HAPPENED; signals remember WHAT RELATES.
  Operations: KNOW (walls) → UNDERSTAND (ledger+signals) → RESPOND (stitcher).
  Responding is the last operation, not the central intelligence.
- COGNITIVE LEDGER (review recommendation, adopted): the Ledger records the
  system's own reasoning — question asked, walls searched, evidence selected,
  gates passed/refused, conclusion reached, what remains unknown. Auditable
  reasoning history, not an opaque answer.
- ENTRY TYPES: observation / rule / inference / verified-fact — explicit and
  separate.
- SEQUENCE ≠ CAUSATION LAW: the Ledger establishes ORDER (observations);
  RULES (gates) assert causation. A gate is a rule; the log is a record.
  Never confuse the two — A before B is evidence, never proof.
- M8 SEED (owner, 12-08): "ledger could become a monte carlo" — the Ledger
  grows a projector: validity conditions become sampled variables (rates
  from wall numbers when held, honest priors when not); walk the causal
  graph N times; each walk = a counterfactual ledger; outcomes report as
  distributions with their causal paths attached. What-if questions become
  forecasts. LAW EXTENSION: simulated worlds are labeled SIMULATED and
  never blend with the observed ledger (observation ≠ projection). Each
  walk is µs-class — 10,000 futures cost less than one LLM word.
- TEMPORAL SPLIT LAW (owner, 12-08): "monte carlo for future time, ledger
  for past." ONE causal graph, two tenses: the Ledger walks it BACKWARD
  (the past — one history, observed, evidence); the projector walks it
  FORWARD (the future — N histories, sampled, projection). Same edges,
  same conditions, opposite directions of time. Neither may impersonate
  the other.

## Naming law (owner, 12-08)
- **MORTAR** — the wall system itself: decider + phrase wall + stitcher.
- **MORTAR-INSTRUCT-REACT** — the driven form: instruction in → reaction out. A mortar-agent running the instruct→react loop.
- **mortar-agent** — one running Mortar instance: its decider + its wall + its stitcher.
- **mortar-agents** — the fleet of them; one agent per domain/world, each with its own wall.

## The one-liner
tev1 picks the object + action (the pin) → an SSD-resident phrase wall fills the
language around it → a tiny stitcher walks the wall in order. A full chatbot at a
fraction of a Qwen4.

## Architecture

```
tev1 (RAM, tiny, closed-enum)      → semantic skeleton: object + action slots
        ↓
phrase wall (SSD, huge, engram-style) → keyed by OBJECT: signposts pointing
        ↓                               inward at the object and its actions
stitcher (rules or 1-4B patcher)   → glues fragments: agreement, tense, joins
```

## Why it works (engram mechanics)
- Keyed lookup (like a database), not streamed weights → mmap-friendly
- Skewed access: a few thousand common phrases get hit constantly → page cache
  absorbs nearly everything, SSD pays only for cold lookups
- Wall quantizes independently of the decider (Qwen4's `--ple` trick)
- Whole bot target: < 1 GB RAM + a few GB SSD

## Speed law (owner observation, M0 bench, 12-08)
Mortar is faster than anything before because it pays at WALL-BUILD time,
never at ANSWER time. A reply already exists on the wall before you ask.
M0 measured: decider µs + keyed read 33.9 µs + stitch µs → full reply < 1 ms.
Upgrade rule: additions (trained tev1, stitcher-LM) may add latency only on
the parts they actually run — never regress to generating every word.

## Data layout law (the signpost wall)
NOT a flat phrase bag — walls keyed by object/action. Each object node owns its
halo of surface forms ("all pointing to the object and its actions"). Generation
= choosing which signposts to read, stitcher orders the walk.

## Honest risks (why phrase-MT died)
1. THE STITCH — gluing fragments into flowing text is the hard 20%.
   Mitigation: clause-granularity entries + tiny patcher for joints.
2. THE CLOSED WORLD — anything not on the wall can't be said.
   Mitigation: domain-scoped bots first (vocabulary genuinely closed).

## Proof it's real
Qwen4-35B-A3B ships this pattern at production scale: 20B-param n-gram engram
lives on SSD via mmap (`--load-mode mmap --lazy-mode on -ot
per_layer_token_embd=CPU --ple <engram>`), 18 GB RAM + 20 GB on disk.
Bench running on Lappy 2026-12-08.

## Status
- Folder created 2026-12-08. No code yet.
- Next per plan-before-doing law: PLAN.md before any build.
