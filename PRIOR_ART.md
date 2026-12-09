# PRIOR ART — the novelty sweep

2026-12-09. Ten systems + one open sweep, run before any "new type of AI" claim
goes in front of a judge.

**Method note (honest):** the fleet search lane (sunny.researcher, :8498) was
down (connection refused; Lappy itself up, 6 ms). Fallback per contract:
Crossref API + arXiv API (title/abstract-level) + canonical-page reads
(Wikipedia project pages, arXiv abstracts). No full-paper reads, no patent
search, no commercial-product search (Wolfram Alpha et al. unchecked).
Verdicts are graded from this evidence only.

**Mortar's shape, as checked against:** pre-built phrase walls answered by
BM25 + term-coverage gate; honest silence when coverage fails; no model in the
answer path (stitcher optional, facts preserved exactly); graph traversal with
first-class edges carrying validity conditions; preposition space (named axes,
Earth/Sky navigation modes, P→N invariant); temporal ledger (happens-before) +
Monte Carlo futures; audit trails; sub-ms answers.

---

## 1. FrameNet (frame semantics — prepositions as relations?)

(a) **What it is:** A lexical database built on Fillmore's frame semantics:
frames (schematic situations, e.g. Apply_heat), frame elements (semantic
roles), lexical units (words that "evoke" a frame), and corpus-annotated
example sentences. Consumed by semantic role labelers, QA, paraphrase, RTE.

(b) **Overlap:** Semantics as structured relations around a trigger word;
frames like Locative_relation; used in QA pipelines.

(c) **Difference:** Words are *frame triggers*, not edge operators — the page
never treats prepositions as relations between concepts, only as lexical units
like any other. No coordinate space, no navigation, no retrieval/answer engine,
no refusal. Mortar's prepositions are directional retrieval instructions (P→N);
FrameNet's frames are annotation schemas.

(d) **Verdict: NOVEL-ADJACENT** — same "meaning = structured relations"
instinct, different mechanism entirely.

## 2. RCC-8 / qualitative spatial reasoning

(a) **What it is:** Region Connection Calculus: 8 topological binary relations
between regions (DC, EC, EQ, PO, TPP, TPPi, NTPP, NTPPi) reasoned over by
constraint propagation using composition tables.

(b) **Overlap:** Several relations are preposition-like in meaning (EC ≈
"touches", NTPP ≈ "inside/part of"); graph of relations; Allen interval
algebra exists as the temporal cousin.

(c) **Difference:** Relations are formal geometry, not language — no NL
question answering, no retrieval of observed facts (constraints are the input),
no navigation/traversal procedure, no temporal ledger, no abstention: the
calculus propagates and refines, it never declines. Mortar's Earth mode is
philosophically adjacent but lives in language, carries validity conditions,
and can honestly refuse.

(d) **Verdict: NOVEL-ADJACENT** — the "spatial relations as named relations"
idea exists; the language-walkable, refusal-capable form does not.

## 3. ACT-R declarative memory + retrieval

(a) **What it is:** Cognitive architecture: declarative memory holds chunks,
retrieved by subsymbolic activation (base-level recency/frequency + spreading
activation) into buffers; procedural productions pattern-match buffers and
fire one at a time.

(b) **Overlap:** The closest *retrieval-first* relative. Retrieval is a lookup,
not generation — a retrieved chunk IS the answer material, no LM in the loop.
Retrieval is noisy and can fail; a failed retrieval leaves the buffer empty and
productions that need it simply don't fire — an incidental silence.

(c) **Difference:** The intelligence lives in the production rules acting on
retrieved chunks, not in retrieval itself. Activation is learned subsymbolic
statistics, not BM25 + a coverage contract. No designed honesty gate (silence
is a side effect, not a law), no preposition space, no ledger with
happens-before semantics, no Monte Carlo futures, no audit trail.

(d) **Verdict: OVERLAPPING** — "retrieve, don't generate" is established here;
Mortar's claim must rest on the gate, the graph, and the theory, not on
retrieval per se.

## 4. Blackboard systems (BB1, Hearsay-II)

(a) **What it is:** A shared workspace incrementally updated by independent
knowledge sources, each triggered when its preconditions match the board;
a control shell arbitrates. BB1 adds meta-level reasoning over the solve.

(b) **Overlap:** Incremental assembly of solutions from stored contributions
(assembly, not generation); KS preconditions are an implicit applicability
gate; POIROT stored plan traces (a provenance instinct).

(c) **Difference:** It is a control architecture, not an answer path — no
coverage-style honesty gate (what happens when no KS can contribute is a gap in
the literature itself), no retrieval law, no preposition geometry, no temporal
semantics. Mortar's tiers are fixed and auditable; blackboards are
opportunistic by design.

(d) **Verdict: NOVEL-ADJACENT** — architectural metaphor-level similarity only.

## 5. SOAR / chunking

(a) **What it is:** Cognitive architecture: production memory firing in
parallel over a symbolic graph working memory; impasses spawn substates; and
chunking compiles substate deliberation into new rules.

(b) **Overlap:** Semantic memory (SMEM) retrieval is a lookup by activation,
retrieved structures are added to working memory — retrieval, not generation.
Working memory is literally a symbolic graph. Statistical metadata
(recency/frequency) rides on symbols.

(c) **Difference:** Impasses trigger *more reasoning* (universal subgoaling) —
Soar has no refusal path at all; insufficient knowledge means deliberate
harder, never stay silent. Chunking is learning-by-compilation; Mortar learns
by admission-gated wall patches. No coverage gate, no preposition space, no
ledger/Monte Carlo split.

(d) **Verdict: OVERLAPPING** — retrieval-not-generation and graph memory are
prior art here; the honest-silence contract is the absence that stands out.

## 6. NARS (Non-Axiomatic Reasoning System, Pei Wang)

(a) **What it is:** General-purpose reasoner in term logic over inheritance
statements (S-->P); built-in inference rules derive new tasks from a task +
belief under insufficient knowledge and resources; Narsese is the I/O language.

(b) **Overlap:** Resource-bounded; answers carry truth values (the closest
relative to Mortar's coverage/provenance honesty); prediction demos exist;
"find the best answer according to current beliefs."

(c) **Difference:** Output is *derived* statements, not retrieved walls — NARS
answers by inference, Mortar by lookup + traversal. It reports best-so-far
answers and improves incrementally; no mechanism withholds an answer. No
retrieval gate, no temporal ledger of events, no preposition structure, no
Monte Carlo futures.

(d) **Verdict: NOVEL-ADJACENT** — the "reason under insufficient knowledge"
flagpole is occupied, but by inference, not retrieval.

## 7. kNN-LM / RETRO / Memorizing Transformers (retrieval-augmented generation)

(a) **What they are:** kNN-LM interpolates a kNN distribution over datastore
neighbors with a neural LM's next-token distribution; RETRO conditions
generation on BERT-retrieved corpus chunks via chunked cross-attention;
Memorizing Transformers retrieve cached (key, value) *activations* by kNN at
attention time.

(b) **Overlap:** The retrieval machinery is the same family as Mortar's walls:
a large external store keyed by similarity, queried at answer time, SSD/mmap
scale. kNN-LM is even cited by Mortar's README (the Qwen4 n-gram engram
parallel).

(c) **Difference:** In all three, the retrieved content **feeds a generator** —
output is token-by-token generated, never the retrieved text itself (RETRO:
"predict tokens"; Memorizing: extra attention context; kNN-LM: interpolated
distribution). None has a refusal/coverage gate — retrieval always
contributes; domain control is by swapping the datastore, not by declining.
Mortar's whole point is the inversion: **no generator exists**; the answer IS
the gated retrieved content.

(d) **Verdict: OVERLAPPING** — shared store-and-retrieve machinery; the
no-generation answer path is the differentiator and it is real.

## 8. Case-based reasoning (CBR)

(a) **What it is:** Reasoning by remembering: the 4R cycle — Retrieve prior
cases (problem + solution) by similarity, Reuse the solution (adapting as
needed), Revise after testing, Retain the result as a new case.

(b) **Overlap:** The philosophy is Mortar's: the answer comes from stored,
previously-solved material, not from generation. Retain ≈ wall building;
similarity retrieval ≈ BM25.

(c) **Difference:** The intelligence is in *adaptation* (reuse revises the
solution to fit), which Mortar explicitly refuses to do (facts preserved
exactly). No refusal mechanism when no similar case exists is described in the
literature page. No preposition space, no ledger, no Monte Carlo.

(d) **Verdict: NOVEL-ADJACENT** — "answer from stored cases" is claimed by
CBR; the never-adapt + honest-silence + graph-traversal shape is not.

## 9. Semantic networks / ConceptNet / WordNet

(a) **What they are:** Edge-labeled graphs of meaning. WordNet: synsets with
lexical-semantic relations (hypernym, meronym). ConceptNet: crowdsourced
common-sense assertions from fill-in-the-blank sentence templates over a
natural-language node set. RDF/property graphs are the data-engineering
version (predicate = edge label).

(b) **Overlap:** This is the graph layer's lineage: nodes + typed edges +
traversal. ConceptNet's relations come *from sentence templates* — the
preposition-like, linguistic origin of edge labels is explicit there. WordNet
is even used as evidence by Watson.

(c) **Difference:** They are resources, not engines — they answer nothing
themselves. Edges carry no validity conditions, no provenance, no ledger refs;
nothing refuses to traverse a nonexistent edge; no P→N invariant; no
navigation-mode split (Earth/Sky); no temporal axis on the graph.

(d) **Verdict: OVERLAPPING** — the graph-with-typed-edges is old and public;
Mortar's edge schema (condition + provenance + ledger refs + refusal) and the
preposition-space *theory* are what must carry novelty, not the graph itself.

## 10. Copy-network / pointer-generator, edit-based generation

(a) **What it is:** Seq2seq summarization (See et al., 1704.04368) where the
model, per token, either generates or *copies* a source word via the attention
distribution; explicitly positioned as abstractive, "not restricted to simply
selecting and rearranging passages."

(b) **Overlap:** Copying stored text into the output — the surface gesture of
"retrieved words become the answer."

(c) **Difference:** Generation is central and the copy decision is made by a
learned model inside a generator. No gate, no refusal, no store of pre-verified
answers. It is the mirror image of Mortar: copying *within* a generator, vs
generation-free retrieval.

(d) **Verdict: NOVEL-ADJACENT** — different species; useful as the "what we
are not" exhibit.

---

## Open sweep

*(arXiv API queries: "retrieval only" + QA · "non-parametric" + QA · abstention
+ "selective prediction" + QA · "no language model" + QA · verbatim/hallucination
queries · KG-QA without LM; Crossref: AskMSR, FAQ Finder, FAQ-based QA.)*

### IBM Watson (DeepQA, 2011) — **the closest prior art found**

(a) **What it is:** Parse the clue → generate candidate hypotheses from an
external ~4TB corpus (200M pages, RAM-resident, offline) → score evidence with
hundreds of parallel analysis algorithms → merge and rank → answer. No deep
neural networks, no free-text generation: candidates are phrases and terms
extracted from sources.

(b) **Overlap:** Extractive, no-generation answer path; evidence scoring over
retrieved material; numeric confidence; **confidence-gated silence** — Watson
only buzzes when confidence clears a threshold, so low confidence means not
signaling at all. External corpus, not weights.

(c) **Difference:** Watson's scoring is a large ensemble of learned/statistical
algorithms — there are models everywhere in its answer path, just not a
generator. No coverage law (rank + a query-relative coverage check), no
preposition space or navigation theory, no ledger vs Monte Carlo temporal
split, no audit trail of walls probed and gates fired, no growth loop (appetite
→ teacher), no sub-ms latency regime, and it still answered at low confidence
when the game demanded it (Final Jeopardy "Toronto?????") — confidence gating,
not a hard honesty contract.

(d) **Verdict: CLOSE** — on the core answer path (retrieve → score evidence →
emit stored text or stay silent), Watson is the nearest neighbor. Mortar
cannot claim "first no-generation evidence-scored answer engine." It can claim
the gate is structural rather than a confidence knob, and everything Watson
lacks around that path.

### AskMSR (Brill, Dumais, Banko, 2002)

Web QA by query reformulation, mining answer *patterns* from web snippets, and
voting across redundant evidence — no generation, answers assembled from
retrieved text. Predates everything modern on the "no generation" claim.
**Verdict: OVERLAPPING** (no-generation answering is 20+ years old as an idea).

### Expert systems (MYCIN, DENDRAL era)

Knowledge base + inference engine, deterministic rule chaining, and an
explanation facility that traces back over fired rules (the HOW/WHY ancestor of
Mortar's audit trail). Closed world. **Verdict: OVERLAPPING** — determinism +
explainability are old; but they *infer* conclusions by firing rules, where
Mortar *retrieves and traverses*, and they have no coverage/refusal law.

### Selective prediction / abstention in QA (live research field)

Modern work (VQA abstention, explicit abstention knobs, defer-to-human RL)
formalizes "abstain when uncertain rather than risk errors." **Verdict:
OVERLAPPING** — the goal (honest silence) is an established research agenda;
the difference is mechanism: it is a confidence knob layered on generative
models, where Mortar's refusal is a structural gate on the retrieval itself
(coverage fails → no answer exists to give).

### Conceptual Spaces (Gärdenfors)

Geometric representation theory: **named, semantically interpretable quality
dimensions** (weight, color, temperature) with concepts as convex regions —
the direct precedent for Mortar's "named axes, not learned ones." But it is a
theory of similarity and categorization only: no navigation, no ledger, no
future simulation, no answer engine. **Verdict: NOVEL-ADJACENT** — cite it as
the theory's nearest neighbor, not as a competitor system.

### Modern RAG variants

"Chronological passage assembling for temporal QA," multi-hop fact-grounding
diagnoses, streaming video KV-cache retrieval — the field's answer to
temporal/long-context QA is still retrieval + generation. No verbatim or
no-generation engines surfaced in modern literature; the no-generation lineage
ends with Watson/AskMSR.

---

## THE HONEST VERDICT: Is Mortar a new type of AI?

**Strictly from this evidence: no — not as a novel *type*, if that means every
load-bearing mechanism is unprecedented. Every load-bearing mechanism has
precedent:**

- Retrieval-first architecture with no generation in the retrieval path —
  ACT-R (1983), SOAR, CBR (1980s).
- Retrieval from a large store feeding answers — kNN-LM (2019), RETRO (2021),
  Memorizing Transformers (2022).
- No-generation, evidence-scored answer engines that stay silent when unsure —
  **IBM Watson (2011), AskMSR (2002)**, expert systems before that.
- Edge-labeled graphs of meaning — semantic networks, WordNet (1985),
  ConceptNet (2004+), RDF.
- Named interpretable axes instead of learned latent space — Gärdenfors'
  Conceptual Spaces (2000).
- Refusal under uncertainty — selective prediction/abstention (a live field).

**A judge who knows this literature will say: "this is Watson's answer path
plus a knowledge graph plus Gärdenfors, assembled in 2026." That is the
strongest honest counter-argument, and Mortar's pitch must survive it, not
avoid it.**

**What IS defensible after this sweep — the combination, plus one piece of
theory:**

1. **A complete answer path with zero model components in it.** Not "fewer
   models" — none. Watson needed hundreds of learned scorers; kNN-LM/RETRO
   need the embedding model that defines their keys; ACT-R needs learned
   activation; Mortar's core loop is BM25 + a term-coverage check over
   pre-written walls, with the 4B stitcher optional and fact-preserving. No
   system in the sweep runs its answer path with no learned component at all.
2. **Honest silence as a hard structural guarantee, not a confidence knob.**
   Watson *chose* to stay silent by threshold; selective prediction *tunes* a
   knob. Mortar's coverage gate makes silence the *mechanical outcome* of a
   weak lookup — there is no answer on the wall to give, so there is nothing
   to hedge. That is a design contract (the coverage law), not a calibration.
3. **Preposition-space navigation theory** — prepositions as typed directional
   retrieval operators with the P→N invariant, Earth/Sky as navigation modes
   over one graph, the ledger as trajectory log, Monte Carlo sampling of
   possible regions. Nothing in the sweep models a semantic space whose axes
   *are* the prepositions and whose traversal *is* language. Gärdenfors has the
   named axes but no navigation; FrameNet has the prepositions but as triggers;
   RCC-8 has spatial relations but not as English. This is the genuinely
   unclaimed piece.
4. The temporal split (ledger = remembered reality vs Monte Carlo = imagined
   possibility, never confused), the do-operator promotion law (density is not
   truth), and the appetite/teacher growth loop — not found in the sweep as a
   combined honesty architecture.

**The defensible sentence:** *Mortar is not a new type of AI; it is a new
assembly — a retrieval-native answer engine with no model anywhere in its
answer path, honest silence enforced by a coverage gate rather than a
confidence knob, and a preposition-space navigation theory no prior system
offers — and the pitch should be exactly that, with Watson named as the
closest prior art and the no-generation lineage (AskMSR, expert systems)
acknowledged up front.*

**Residual gaps in this sweep (say so if challenged):** full papers not read
(abstract/page level only); no patent search; commercial answer engines
(Wolfram Alpha, Perplexity's extractive modes) not checked; sunny lane down so
no fleet-corpus search; NARS evidence from the OpenNARS README rather than
Wang's primary texts; SWE-navigation prior art (code-graph navigation) not
swept — Mortar's Tier A/B/C claims need their own sweep before claiming
anything there.

---

# ADDENDUM 12-09 — Near-neighbor systems, second review

**Provenance (honest, same rule as the method note above):** a second
external review swept the object-centric / world-model lineage this first
sweep did not cover. Verdicts below are graded from the review's summaries,
relayed 12-09; **primary sources have NOT been read by this sweep.** Every
verdict here is provisional until the primary pass is done — add it to the
residual-gaps list before any camera-ready novelty claim.

## 11. Object-Centric Learning for Part-Whole Hierarchies (2026-11-30)

(a) **What it is (per review):** recent object-centric learning work on
part-whole hierarchies; reports bottom-up grouping as LESS RELIABLE, and
the hierarchies it learns as inconsistent with true part-whole structure.

(b) **Overlap:** Mortar's bottom-up law (WORLD → AIR → BODIES → LANGUAGE;
e7115f8) is exactly the bottom-up grouping wager this paper reports as
unreliable.

(c) **Difference:** Mortar groups on evidence signatures, prediction lift,
and the do-operator's common-cause control — not latent-feature similarity;
organs split and merge by model selection over observation time (the
dynamic organ law, e1b9b58) and never promote on density (fixation law,
64411d7).

(d) **Verdict: DIRECT BASELINE AND OPENING.** This is the strongest
published evidence against the bottom-up wager, and the ideas-track paper
must open with it, not around it. Mortar's current answer is a designed
control that passed on synthetic data (decoy collapse 0.260 → 0.024,
c0bc932) plus honest refusal on real data (8c4380f) — a wager plus a
passing control, not a demonstrated refutation.

## 12. FOCUS (2025)

(a) Object-centric latent dynamics for robot learning (per review).
(b) **Overlap:** entities with dynamics learned from observation streams —
the WORLD→BODIES shape.
(c) **Difference:** starts object-centric (objects are given by the
representation); no free-organ population; no abstention/provenance gates.
(d) **Verdict: NEIGHBOR** — the object-first vs discovered-object contrast
is the cleanest statement of what Mortar's AIR layer claims.

## 13. Cosmos (ICLR 2024)

(a) Symbolic entities bound to interaction rules; symbols supplied by VLMs,
not emergent (per review).
(b) **Overlap:** entities + interaction rules — structurally the same
world-model target.
(c) **Difference:** symbols are VLM-given; Mortar's organs and bodies are
discovered from observations, with language as the last layer (e7115f8).
(d) **Verdict: NEIGHBOR.**

## 14. GLOM (Hinton, 2021)

(a) The conceptual ancestor of the whole lineage: part-whole hierarchies
via islands of agreement; explicitly an imagined, unbuilt system.
(b) **Overlap:** bottom-up grouping into part-whole structure.
(c) **Difference:** GLOM is a proposal without a running implementation;
Mortar is a small running implementation (92 commits, stdlib-only) without
GLOM's scale of ambition.
(d) **Verdict: ANCESTOR** — cite as the lineage's origin; reviewers will
already know it.

## 15. Active Inference (Friston et al.; Sept 2026 work cited by review)

(a) Sampling for structure discovery + Bayesian model reduction.
(b) **Overlap:** the nearest neighbor of Mortar's Monte Carlo
discovery/evolution/revision processes (WORLD_MODEL.md §THE MC THREE
PROCESSES; P(M|D) update; reversible-jump instincts already named there).
(c) **Difference:** Mortar's projector is discrete ledger sampling with an
external-grading gate (M14, 39a0d4f) and silence as a first-class outcome.
(d) **Verdict: NEIGHBOR** — the Bayesian model-reduction literature is
where Mortar's world-revision should be formally grounded before any
theory-section claim.

## 16. Quick rows (review-level)

- **NARS** — see §6 above (inference under insufficiency; no withholding
  mechanism).
- **OpenCog Hyperon** — symbolic AGI stack (atomspace + PLN); atoms and
  rules given by design, not discovered; no coverage/refusal contract.
- **Sigma** — cognitive architecture, hybrid continuous/symbolic;
  architecture-first, same objection.
- **Slot Attention** — the standard object-centric baseline; fixed-k slots
  driven by features — the direct comparator for the common-cause test
  (see Baselines in flight, below).
- **Capsule Networks** — part-whole via routing-by-agreement; the lineage's
  other ancestor.

## The framing table (from the review; Mortar's column is ours)

| Question | The lineage's common answer | Mortar |
|---|---|---|
| What comes first? | objects/slots/symbols given by the representation | observations → free organs (discovered, e7115f8) |
| What justifies an assembly? | reconstruction loss / feature similarity | held-out lift + causal intervention (do-operator, c0bc932) |
| Where does language live? | a grounding layer on a latent space | points into a discovered world — last layer, not medium |
| How is the past represented? | replay buffers / training data | append-only Ledger, positions not timestamps (84df92b) |
| How is the future represented? | rollouts of a learned latent dynamics model | Monte Carlo over counterfactual ledgers — trajectories as hypotheses, never facts (3712de8) |
| How is uncertainty kept honest? | calibrated confidence | provenance + coverage/admission gates; silence structural (7b11285, eb0334a) |

## The thesis this addendum forces

After both sweeps, the honest statement of the contribution: **THE
CONTRIBUTION IS THE COMBINATION** — unsupervised reusable units +
dynamically formed bodies + causal false-association tests + relational
navigation + ledger reconstruction + probabilistic futures + strict
evidence classes. No single mechanism is new (the first sweep's verdict
stands). In the review's own framing: **"it remains to be demonstrated by
the running implementation and independent experiments"** — that is the
standard we are running to; the README's evidence table is the running
implementation's side of it.

## Baselines in flight

The review's decisive comparison — slot attention and plain bottom-up
grouping on the SAME common-cause test Mortar passes (decoy 0.260 → 0.024
under do-intervention, c0bc932) — is running now. Its table lands as the
experimental section's centerpiece when it does. Until then the paper
claims no victory on the bottom-up wager, only the wager itself plus the
control that passed.
