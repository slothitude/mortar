# PREPOSITION STARS — navigation as graph traversal (12-09, owner-run experiment)

## The test

Prepositions represented as INTERMEDIATE STAR NODES in the graph — not
labels on edges. Navigation = noun → preposition star → noun → star → …
The graph was supplied with synthetic relationships: this tests NAVIGATION,
not autonomous discovery.

## Results

| Test | Result |
|---|---|
| Prepositions as explicit graph nodes | **Passed** |
| Earth multi-step navigation | **Passed** — Reservoir → FROM → Pump → THROUGH → Filter → THROUGH → Pipe → PAST → Valve → INTO → Tank (full route recovered) |
| Sky multi-step navigation | **Passed** — Observation → INTO → Evidence → FOR → Hypothesis → ABOUT → Theory (the same mechanism in an abstract knowledge space) |
| Ambiguous destinations | **Both retained** — TO from Reservoir returned Tank AND River; the navigator did not pretend there was one answer |
| Inventing a missing relationship | Not demonstrated |
| Discovering preposition stars from raw language | Not tested |

## The dual-entry principle (owner, 12-09)

Language and drawing are TWO INSTRUMENTS FOR NAVIGATING THE SAME WORLD,
not two separate knowledge systems:

- L(x) → G : language interpretation activates noun, verb and preposition
  organs (WATER → THROUGH → PIPE → INTO → TANK)
- D(x) → G : drawing interpretation activates the SAME structures from
  shapes, positions, paths and visual relationships (a drawn arrow passing
  through a pipe suggests THROUGH)

Both entries converge on the same organs, bodies and preposition stars —
each retaining the provenance of how the relationship was discovered.
When both agree, confidence increases. When they disagree, Mortar
preserves the ambiguity rather than forcing a match.

Drawing must NOT be converted to words first: drawing expresses what
language doesn't easily carry — spatial geometry, direction, distance,
enclosure, overlap, topology, multiple simultaneous relationships.
Converting through language would discard exactly that information.

(The ARC grids are already drawing-entry data: arc_adapter.py converts
drawn grids into preposition records — the D(x)→G path exists in the
codebase.)

## The next question (owner-directed)

**Can Mortar learn what a preposition star means from the journeys that
pass through it, rather than being told its definition?**

If yes: a route to grounding language through navigation rather than
memorising definitions.
