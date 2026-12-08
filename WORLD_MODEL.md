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
