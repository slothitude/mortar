# THE WORLD MODEL — Mortar's destination architecture

Owner-endorsed (12-08, "Yes") in dialogue with an external review. This is
the north star; everything in the repo is a step toward it.

## The reversal

Traditional: train a network on language, hope a world model emerges.
Mortar: **build the world first. Let language point into it.**

The world model can exist before it has a language interface. English is one
way to access and communicate the structure — not the substance.

## Four fundamentals

| Element | Purpose | Mortar home today |
|---|---|---|
| **Object** | what exists | wall patches keyed by object; anchors |
| **Wall** | everything known about an object | phrase walls (signposts pointing in) |
| **Relationship** | how objects connect | signals, connections between boxes |
| **Ledger** | what happens and in what order | the signal log; happens-before |

Language is the interface that navigates these four. Nothing more.

## Building the world from nothing

1. **An empty world** — no objects, no relationships, no events.
2. **A box around an object** — an object anchor, the words that point to it
   (battery, cell, 12V, power source), and its doings (stores, charges,
   discharges). The box is an addressable region of knowledge; different
   words point to the same object.
3. **The glue between boxes** — relationships (charger *supplies* battery,
   battery *supplies power to* load). The glue words — *the, is, to, from,
   before, because* — are the language of traversing these connections, not
   pointers to objects themselves.
   **Relationships carry validity conditions**: a conceptual relationship
   graph is not a claim that every connection is always valid (charger
   supplies battery — valid when the controller feeds both and no protection
   has cut the circuit). First-class edges = edge + direction + condition.
   **PREPOSITIONS ARE THE EDGE LABELS** (12-08): prepositions are the
   specific edge vocabulary of English, each family an edge class —
   direction (to/from/into/through/across) = traversal edges · time
   (before/after/during/since) = Ledger edges · place (in/on/under/between)
   = position edges · of/with/for/by = possession/companionship. One
   sentence = one traversal: "walked from the house, through the gate,
   across the road, into the shop" is a 4-edge walk read aloud. The edge
   miner scans causal verbs AND preposition patterns; conjunctions are
   meta-edges between statements, verbs are what nodes do.
   **THE SPACE ITSELF IS PREPOSITION SPACE** (owner, 12-08): the world
   model's geometry is a space whose AXES are the prepositions — named
   dimensions, not learned ones. Objects are points located by
   prepositional coordinates; traversal is motion; the Ledger is the
   trajectory log; Monte Carlo samples possible regions. Contrast: an
   LLM's embedding space is learned and opaque (unnamed axes); Mortar's
   preposition space is explicit and walkable — every coordinate has a
   word, every word has a check.
   **CELESTIAL NAVIGATION** (owner, 12-08): "celestial navigation will
   allow reverse mapping so we go spherical." The navigator's upgrade:
   THE STARS = the most-verified wall objects (admission-proven,
   observation-heavy, stable); THE SEXTANT = the coverage/anchor
   measurements every ask already takes against every wall; THE FIX =
   triangulate the ask's position from its ANGLES to N stars, not the
   single nearest wall. Reverse mapping: locate the unknown from its
   bearings to the permanent. THE SPHERE: preposition space gains
   curvature — no privileged origin, bearings instead of neighbors.
   Mechanism value: nearest-neighbor routing produced the mower
   hallucination; triangulation against multiple stars exposes
   positionless asks as honest silence, geometrically.
   **TWO SPHERES, NODE STARS** (owner, 12-08): two preposition spheres —
   the OBSERVED sphere (the Ledger's past, positions earned by evidence)
   and the PROJECTED sphere (Monte Carlo's future, positions sampled).
   The same NODE STARS hold both fixed: the permanent objects sit at
   stable positions in both spheres, and every other position is
   measured against them. The angular difference between the spheres
   at a star = the uncertainty at that object. Real navigation's dual:
   the globe (observed) read against the celestial sphere (projected),
   the fix held against the permanent stars.
   **EARTH AND SKY — THE CORRECTION** (owner-adopted, 12-08): Earth/Sky
   are NOT separate spheres or databases — they are two NAVIGATION MODES
   over ONE graph. EARTH = physical relations (in/on/under/beside/
   between/through/across/around). SKY = abstract relations (about/for/
   with/by/of/from/against/according-to). AIR = nouns + verbs, the
   semantic medium permeating both. Math: one graph G=(V,E); edge types
   partition E_earth ∪ E_sky as OVERLAPPING classifications (some edges
   participate in both — never mutually exclusive); both traversable;
   navigation switches mid-walk ("John built a boat for fishing beside
   the river" = BUILT→BOAT, FOR→FISHING in Sky, BESIDE→RIVER in Earth —
   one sentence, two navigations, one graph). THE PRINCIPLE: the graph
   is the territory; Earth and Sky are ways of navigating the territory.
   **AIR — THE CORRECTION** (owner-adopted, 12-09): the earlier line
   ("AIR = nouns + verbs") named Air too shallowly. AIR is the
   POPULATION OF FREE ORGANS — distinctions discovered from observations
   that exist independently, not yet bound into bodies. The full
   layering: WORLD (observations produce evidence) → AIR (free organs,
   each identified by its evidence signature, floating in the pool) →
   BODIES (organs bound into coherent assemblies by recurring
   interaction, proven by prediction and by the do-operator's
   common-cause control) → LANGUAGE (names and navigational signals
   pointing into the world). Nouns and verbs are therefore LINGUISTIC
   ROLES — words grounded in discovered organs and bodies — not the
   definition of Air. A noun names a body (or an organ); a verb names a
   binding (or a transformation). Language is the last layer, not the
   medium. Implementation: organ_pool.py (Air), organ_binding.py +
   bodies.py (bodies), body_discovery.py (the emergence experiment).
   **AIR — THE REFINEMENT** (owner, 12-09, after the synthetic closed
   loop passed end-to-end — BODIES_EXPERIMENT.md): "stop thinking of
   organs as things we have to define. Think of them as TRANSFORMATIONS
   THAT KEEP REAPPEARING IN OBSERVATIONS." Air is the population of
   discovered transformations; bodies are persistent, causally-supported
   assemblies of those transformations; Earth and Sky are the two
   navigation rotations; language supplies the signposts for navigating
   the resulting structure. The proven reference result: six
   transformation organs discovered blind from raw observations (ARI
   1.000), Earth/Sky identified as the strongest disjoint rotation pair
   (+28.08°/−41.00° vs generated +28/−41), composition RMSE 0.0016 on
   500 unseen states, two causal bodies bound by intervention (target
   activity 36→4% and 41→4%), and the strongest merely-correlated pair
   REFUSED by the same gate.
   ORTHOGONALITY with the temporal split: Earth/Sky (abstractness axis)
   × past/future (time axis) = four quadrants of navigation —
   physical-past (the tyre reconstruction), abstract-future (Monte
   Carlo), and the mixed modes the router must learn. records.py's 9
   operators each gain their Earth/Sky class.
   **THE P→N INVARIANT** (owner, 12-08): a preposition points to a noun.
   Prepositions are DIRECTIONAL RETRIEVAL INSTRUCTIONS — they do not
   merely connect two arbitrary objects; their destination is always a
   noun node, with the verb providing the action context
   (WALK(MAN), THROUGH→GATE). Earth and Sky are therefore SIGNPOST
   FIELDS: navigable fields of noun destinations, not collections of
   labels. CONSEQUENCE — the preposition record v2 schema:
   {type: THROUGH, target: GATE (the destination noun), context:
   WALK_EVENT (the event the signpost serves), domain: EARTH, provenance}
   — records become EXECUTABLE retrieval instructions: executing a chain
   of records reconstructs the meaning of the sentence that created it.
   COMPOUND TARGETS: prepositions can point at noun phrases and clauses —
   targets are typed, not just simple nouns.
   THE INVESTIGATION ANSWER: yes — the sphere-as-field view is what
   traversal already implements (executing an edge = resolving the
   pointer: from subject, follow operator, to destination). v2 makes the
   field explicit and typed per preposition.
   **THE ROTATION EXPERIMENTS** (owner-computed, 12-08 — the mathematics
   tested computationally): (1) rotation navigates between nouns: PASS;
   (2) rotations compose exactly: PASS; (3) ONE-TO-MANY FAILS pure
   rotation — R_beside(B)=JETTY and R_beside(B)=PIER cannot both hold
   (destinations differed by 0.518 units): rotation is underdetermined,
   the missing mechanism is graph destination resolution — THE MOWER
   HALLUCINATION IN GEOMETRIC FORM, and the graph layer is its fix;
   (4) Earth/Sky rotations DO NOT COMMUTE in 3D — navigation order
   changes the result, confirming the measured M7 lesson.
   **THE FAMILY LAW** (owner recommendation, adopted): never assign a
   fixed angle per preposition — each preposition defines a FAMILY of
   rotations R_p(θ, c), context c determining the transformation. The
   Neurion learns the family from ledger histories; the projector
   samples from the learned family. BESIDE points where the situation
   says, not where the dictionary says.
   **THE PROTOTYPE HYPOTHESIS** (next build): nouns are positions,
   prepositions are rotations, verbs are transformations of the
   resulting positions. Candidate algebra: quaternions for the Earth
   sub-layer (physical rotations compose efficiently in 3D); Sky's
   algebra is open (abstract relations may be non-metric). THE KEY MOVE
   for honesty: noun positions are DERIVED FROM THE STARS — a noun's
   vector is its prepositional bearings to the node stars
   (triangulated), never arbitrarily assigned. Positions computed from
   the graph, like a navigator's fix from star bearings.
   **RELATIONSHIP OPERATORS AND RECORDS** (12-08): programming languages
   canonicalized prepositions as operators (of→., to→->, in→in, is→==;
   `car.engine.temperature` is three "of"s in dot notation). Mortar's edge
   schema upgrades to the RELATIONSHIP RECORD: {subject, operator (the
   typed preposition: in/of/to/from/with/for/as/is/between), object,
   valid_when, evidence[], provenance, ledger_refs} — an ADDRESSABLE fact
   with an ID, so audit/compose/traversal/ledger all cite relationships,
   state transitions are record updates (CAT WAS IN BOX → CAT ON MAT), and
   the four record types (word/object/relationship/event) each get their
   own address — the don't-confuse principle, enforced by schema.
   **THE SIX LAYERS** (external review, owner-adopted 12-08): 01 PERCEPTION
   (language/images/observations) → 02 OBJECTS (entities, states,
   identities) → 03 RELATIONSHIPS (typed preposition edges — BUILT:
   records.py) → 04 PATHWAYS (traversal/navigation — BUILT:
   relationships.py/compose.py) → 05 TIME & EVENTS (history, change,
   causality — BUILT: ledger.py/bus.py, partial: event-NODES as first-class
   objects are the next deepening) → 06 INTELLIGENCE (inference,
   prediction, planning — BUILT: mc.py/neurion.py/teacher.py). Direction:
   perception creates observations; observations identify objects;
   relationships connect; pathways expose history; intelligence operates
   over the structure.
   **LANGUAGE IS THE TRANSLATOR** (12-08): a language model's demoted role
   is to translate ambiguous human language into structured graph
   operations — not to hold the world's knowledge in its weights. The
   kangaroo test: "where did the kangaroo drink yesterday?" = identify
   object → identify event → restrict time (ledger positions) → follow
   LOCATION → retrieve the waterhole. Reconstructed from the graph, never
   word-searched.
   **EVENT-NODES** (next deepening): each event becomes a first-class node
   with its own edges (GROWTH_EVENT: CHANGES→tree, OCCURS_AT→time,
   PRODUCES→state) — citable, traversable, connected. Today events are
   ledger positions; this makes them objects.
   **SONGLINE RESONANCE** (12-08, handled with respect): navigational
   knowledge woven into landscape is an architectural inspiration only —
   songline traditions carry cultural, spiritual and custodial dimensions
   no graph database reproduces.
   **THE DYNAMIC ORGAN LAW** (owner, 12-08 — from their independent
   five-part replication): the number of compartments k_n(t) is a
   FUNCTION OF OBSERVATION TIME:
   k_n(t) = argmin_k [prediction_error(k, t) + complexity_penalty(k)]
   A fast observation period may reveal two organs; a longer one may
   reveal a third. Measured: 3 hidden compartments (τ = 0.7/3.0/9.0)
   correctly recovered at full coverage via BIC; at 70% coverage the
   system honestly selected TWO — the slow compartment had not yet
   earned discovery. "The system should not invent an organ just
   because we know one exists." Consequence: organ birth/merge/retire
   re-evaluates as evidence accumulates (appetite's trigger design,
   applied inside nodes); the organ count is never permanent.
   **UNSUPERVISED ACTION DISCOVERY** (owner experiment, 12-08): 1,600
   observations of interacting entities (position/velocity/energy),
   NO action names given. The learner discovered 8 recurring patterns
   from 4 hidden processes: transfer and stop near-perfectly separated,
   approach split into directional subtypes, orbit partially recovered.
   ARI 0.657 · distance-trend 77.2% · prediction RMSE 0.122 vs
   baseline 1.928 (16x better than constant-transition). THE
   ARCHITECTURAL QUESTION IT RAISES: are 8 discovered clusters 8 verbs,
   or 4 verbs with directional parameter compartments? ANSWER PER THE
   DYNAMIC ORGAN LAW: model selection decides — 8 clusters merge into
   4 verbs when 4-verb-with-parameters predicts equally at lower
   complexity; the split/merge is discovered from evidence, never
   assumed from English.
   **THE TEMPORAL EXPERIMENT** (next, owner-specified): continuous
   sequences, not isolated before/after pairs. Discover: which
   entities persist through time, which compartments change, which
   transformations recur, which relationships explain them, which new
   outcomes are predictable, when evidence is insufficient. NEVER
   force the learner toward the verbs English happens to use. The
   Ledger's trajectory logging + the sensor stream are the substrate;
   entity-persistence tracking is the new organ.
   **SKY VERDICT — DIRECTED RELATION ALGEBRA** (owner experiment,
   12-08, provisional): modelled as binary relations between nouns
   (directed sets, not coordinates). Closure PASS · associativity PASS
   (10,000 random tests) · identity PASS · non-commutativity
   INTENTIONAL (4/10 pairs commute) · no universal inverse
   INTENTIONAL (one-to-many, directional, context-dependent relations
   are real and a rotation system cannot represent them) · one-to-many
   PASS (the relation does not invent a unique answer — the graph
   resolves). NOT a metric space (directed matrix asymmetric,
   disconnected): Sky navigates without geometry. Converse ≠ inverse:
   reversing a relation is not undoing an operation.
   **THE DECISIVE EXPERIMENT — DISCOVERY BY COMPOSITION** (specified
   12-08): give Mortar unknown objects and observations WITHOUT the
   relationships. Test: (1) discover relationships from observations;
   (2) compose relationships never directly observed; (3) navigate
   through multiple relationships to a correct destination; (4)
   recognise ambiguity rather than invent certainty; (5) report
   insufficient evidence. The crucial measure: discovery of a NEW
   relationship BY COMPOSITION, not retrieval of one already stored —
   held-out pairs predicted by composition, coincidence controls
   rejecting co-occurrence without a path.
   **COMPOSITION-DISCOVERY RESULT** (owner experiment, 12-08): 25
   withheld T = R∘S relationships recovered — 100% precision, 100%
   recall; under 20–30% missing observations: 17/25 (68% recall),
   100% precision, **0 invented** — the system failed honestly rather
   than fabricating. Ambiguity: 3 destinations reported, not forced.
   THE HONEST LIMITATION: the composition RULE (T = R∘S) was supplied
   — relational inference within a rule, not autonomous rule discovery.
   **THE NEXT SERIOUS TEST — RULE DISCOVERY** (owner-specified): hide
   the observations AND the relationship rules. Can Mortar discover
   WHICH relationships compose, which do not, and when the evidence is
   insufficient — from observations alone? That is hypothesis discovery
   (the actual discovery claim at the heart of Mortar), one level above
   deduction-within-a-rule.
   We are building a SELF-ORGANISING MODEL OF REALITY that learns how to
   represent and navigate what it observes — provisionally a
   geometric-algebraic intelligence architecture. The working hypothesis:

   ┌─────────────────────────────────────────────────────────────┐
   │ REPRESENTATION + NAVIGATION + TRANSFORMATION + TIME         │
   │   + DISCOVERY                                               │
   └─────────────────────────────────────────────────────────────┘

   — rather than making a neural network responsible for everything.
   The four unusual ideas, each measured today: intelligence through
   NAVIGATION (walls/traversal — file-hit 100% delta); through INTERNAL
   DYNAMICS (compartments with different response times — the Neurion's
   two-timescale validation); through TRANSFORMATIONS (rotations and
   operators, order matters — 0.1281 non-commutativity); through
   EXPERIENCE (the Ledger reconstructs trajectories — positions-only
   answers). The kangaroo test is the shape: locate node → inspect
   states → navigate relationships → find the event → follow signposts →
   reconstruct the sequence → cite the supporting observations. The
   language model translates the result; it does not invent the world.
   THE DISTINCTION: not teaching a machine all the words humans know —
   giving it a mathematical structure through which it DISCOVERS what
   those words point to. NOT yet AGI; not yet fully proven (composition
   demonstrated on one world-triple, calibration self-consistent, SWE
   Tier A navigation-only) — but a serious alternative architecture,
   under investigation with measured behavior.
   **THE_BOOK CONNECTION**: build a navigable model of the world from
   which descriptions can be generated — not an encyclopaedia containing
   descriptions. (the_book is its own project; this is the shared
   destination.)
   **M12 — REALITY ENTERS THE GRAPH** (external review, owner-adopted
   12-08): one physical system, one stream of REAL observations, one
   reconstructable history — questions answered entirely from the Ledger
   and traversal. NO synthetic facts. NO language-model guesses. First
   physical system: Lappy itself (CPU, memory, disk, temperature — real,
   instrumented, streaming now, honestly messy: out-of-order, gapped,
   continuously changing).
   THREE ACCEPTANCE TESTS: (1) historical reconstruction — what was true
   at time T, from ledger positions only; (2) causal investigation — what
   changed and what evidence supports the explanation; (3) prediction
   against observation — anticipate a change, verify it later.
   **THE FIVE EVIDENCE CLASSES** (the guardrail — never blend): direct
   observations · recorded facts · derived conclusions · predictions ·
   unknown/unverified. The LLM must never quietly become the source of
   truth: every generated explanation is labeled by which class produced
   it.
4. **Time emerges from doings** — charger connected → charging begins → load
   connected → voltage falls. The Ledger records ordering and relationship.
   Time is structural (event order + causality), not prose.

## The principle that keeps it honest

**Don't confuse a word, an object, a relationship, and an event.**

*Charging* is a word; charging is an action; a particular charging operation
is an event; charger→battery is a connection. Related, never identical. Keep
the distinctions clean and the world model is language-independent.

## Three memories, three operations

| Memory | Component | Remembers |
|---|---|---|
| What is known | walls | verified signposts |
| What happened | ledger | causal order |
| What relates | signals | connections |

**KNOW** (walls) → **UNDERSTAND** (ledger + signals) → **RESPOND**
(stitcher). Responding is the final operation, never the central
intelligence. The ledger also records the system's own cognitive operations —
question, walls searched, evidence selected, gates passed or refused,
conclusion, what remains unknown — so answers are auditable, not opaque.

## The laws (full text in NOTES.md)

Speed law · coverage law · honest silence · time law · sequence ≠ causation ·
the bus orchestrates, the walls answer.

## The formal statement and the three new laws (external synthesis, owner-adopted 12-08)

**THE FORMAL STATEMENT**: We are building a SELF-ORGANISING MODEL OF REALITY
that learns how to represent and navigate what it observes — provisionally a
geometric-algebraic intelligence architecture.

```text
┌───────────────────────────────────────────────────────────────┐
│ REPRESENTATION + NAVIGATION + TRANSFORMATION + TIME           │
│   + DISCOVERY                                                 │
└───────────────────────────────────────────────────────────────┘
```

The four unusual ideas, each measured today: intelligence through
NAVIGATION (walls/traversal — file-hit 100% delta); through INTERNAL
DYNAMICS (compartments with different response times — the Neurion's
two-timescale validation); through TRANSFORMATIONS (rotations and
operators, order matters — 0.1281 non-commutativity); through EXPERIENCE
(the Ledger reconstructs trajectories — positions-only answers). The
kangaroo test is the shape: locate node → inspect states → navigate
relationships → find the event → follow signposts → reconstruct the
sequence → cite the supporting observations. The language model
translates the result; it does not invent the world. THE DISTINCTION:
not teaching a machine all the words humans know — giving it a
mathematical structure through which it DISCOVERS what those words
point to. NOT yet AGI; not yet fully proven — but a serious alternative
architecture, under investigation with measured behavior.

**THE BOTTOM-UP LAW**:

```text
┌───────────────────────────────────────────────────────────────┐
│ WORLD → OBSERVATIONS → ORGANS → BODIES → LANGUAGE             │
└───────────────────────────────────────────────────────────────┘
```

Observations produce distinctions; distinctions reveal regularities;
regularities give birth to organs; relationships between organs give
rise to bodies. Organs carry four properties — STATE, BEHAVIOUR,
DEPENDENCIES, EVIDENCE — plus their history: Mortar must trace why it
created one. Organs SPLIT and MERGE as observations accumulate; neither
operation is permanent. Raw observations are not organs — they are the
material from which organs are discovered. THE AIR IS NOT EMPTY: it is
a continually growing population of discovered possibilities.

**THE MC THREE PROCESSES**: (1) WORLD DISCOVERY — sample possible
organs, relationships and body assemblies; (2) WORLD EVOLUTION —
simulate possible future states; (3) WORLD REVISION — new evidence
updates, splits, merges or discards hypotheses. Bayesian:
P(M|D) = P(D|M)P(M)/P(D); related to particle filtering and sequential
Monte Carlo; variable-size structures may need birth/death or
reversible-jump methods. THE FUTURE BECOMES A DISTRIBUTION: "60%
continues forward, 25% changes direction, 15% stops" — probabilities
that update as observations arrive.

**THE TEMPORAL LAW** (foundational): NEVER CONFUSE REMEMBERED REALITY
WITH IMAGINED POSSIBILITY. The past is the Ledger (what actually
happened). The present is the current world (what the evidence
currently supports — continually reconstructed). The future is the
Monte Carlo simulation (what might happen — P(W_{t+1}|L_t), each
trajectory a HYPOTHESIS, not a fact). The loop: Ledger records → world
reconstructed → MC explores → new observations → predictions compared
→ outcomes enter the Ledger → the world model evolves.

## The grammar hypotheses and the bank experiment (external synthesis, owner-adopted 12-08)

GRAMMAR AS MORTAR FUNCTIONS — hypotheses to test, never rules to hardcode:
nouns = identifiable bodies · verbs = transformations involving bodies ·
prepositions = navigational relationship operators · adjectives = state
distinctions within or between bodies · adverbs = modifiers of
transformations · conjunctions = binding operations between assemblies ·
tense = position in the temporal Ledger.

MEANING BECOMES ASSEMBLY: the word "bank" stores no fixed meaning — Mortar
assembles different bodies depending on context (bank of a river: water,
boundary, land · bank holding money: money, custody, transactions). The
same organ participates in different bodies without duplication. WORDS ARE
NOT THE MEANING — words are the means by which we point towards, assemble
and navigate meaning.

THE CRUCIAL EXPERIMENT (before language-architecture status): give Mortar
observations WITHOUT words. Let organs emerge in the air, let bodies
assemble, then introduce words as labels and signals. Test: can it learn
that different sentences point to the same assembled meaning, and that the
same word can point to different bodies? If it succeeds: language is
GENERATED from the world model, rather than the world model being
constructed out of language — language becomes the voice of the assembled
world, not the container in which the world has to live.

## The drives and the fixation law (owner pattern "ThoughtFormCloud", 12-08)

Mortar has two motivational drives, legally separated from truth:
HUNGER (the appetite — missing walls demand building) and FIXATION
(recurring attention on one idea — a dense thought-form demanding
resolution). Both PRIORITIZE behavior (what to ask, what to grow,
what to project); NEITHER validates anything.

THE FIXATION LAW (foundational): DENSITY IS NOT TRUTH. Attention and
evidence are different currencies. The cloud pattern (density
accumulation → threshold → autonomous heartbeat → self-feeding at
higher intensity) is real and dangerous: its demo self-feeds its own
output — a rumination amplifier with no evidence gate. A self-feeding
loop may grow forever as a SPECULATION cloud (every self-generated
thought labeled INFERENCE/SIMULATED), but promotion from speculation
to fact requires the do-operator or the admission law — NEVER density.
THE ATTRACTOR'S ANTIDOTE: the Neurion's confound discrimination — a
fixation must survive forced variation, a question self-feeding never
asks. An intelligence with drives but no evidence gate is exactly the
rumination loop; an intelligence with evidence but no drives never
acts. Mortar keeps both, legally separated.

   **THE LEARNING LOOP** (owner, 12-09): WORLD — observations →
   AIR — discover organs → BODIES — assemble relationships →
   PREDICT — simulate possibilities → TEST — compare with reality →
   REVISE — split, merge, strengthen or dissolve structures on
   evidence → REMEMBER — the Ledger preserves what actually happened.
   Repeat. The system changes its own internal REPRESENTATION, not
   merely its answers or its weights. The decisive demonstration:
   a world whose rules change halfway — Mortar must notice via its own
   failing predictions, revise its bodies, learn the new rules, and
   PRESERVE the useful old knowledge — repeatedly, on unfamiliar data,
   with no human specifying the structures. Distinct from general
   intelligence; substantial as a research result.
