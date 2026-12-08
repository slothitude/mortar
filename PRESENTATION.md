# MORTAR — "Attention is the semantic search."

Talk track and receipts for presenting Mortar. Everything below is measured,
not asserted; sources are NOTES.md, PLAN.md, and the code in this folder.

---

## 1. The thesis

A transformer's attention is a soft semantic lookup. The query scores every
key in memory, the scores become weights, the weights pick which values reach
the output. That is the mechanism. Mortar claims the mechanism does not need
matrices — it needs lookup, gating, and assembly. Mortar is the same shape
built from discrete parts, with softmax swapped for retrieval. The result is
inspectable (you can read the wall), sub-millisecond, and honest: when the
lookup is weak, it says nothing instead of guessing.

**The mapping, one for one:**

| Transformer attention | Mortar | Implementation |
|---|---|---|
| query | the ask | the user's text, tokenised |
| Q·K score | BM25 rank | SQLite FTS5, one doc per patch, `bm25()` |
| weight gate (softmax) | coverage gate | term-coverage ≥ 0.75, rank floor −3.0 |
| key-value memory | the phrase wall | SQLite `signposts(object, action, phrase, order_idx)` on SSD, `PRAGMA mmap_size` |
| output projection | the stitcher | reads the wall's signposts in order, joins clauses; optional 4B smoothing pass |

Same computation, different substrate. Qwen4 already conceded the point in
hardware: its 35B-A3B ships a 20B-parameter n-gram engram that lives on SSD
behind mmap (`--load-mode mmap --lazy-mode on --ple <engram>`), 18 GB RAM +
20 GB on disk. Mortar is that pattern taken to its conclusion — if attention's
memory is a keyed table, build the whole answer path out of keyed tables.

---

## 2. The evidence

**Fleet — 12 mortar-agents.** campsite, cooking, electronics, firstaid, garage,
kitchen, laundry, music, pets, photo, pylib, workshop. One wall per domain,
one ask routed across all of them. The pylib wall alone carries 1,419 patches
over 701 objects, mined from stdlib docstrings with zero hand-authoring
(deterministic, sha256-verified).

**Bench — 94.1% over 68 gold cases.** Deterministic, exit-gated at 90%.
The 6 misses are catalogued, not hand-waved: 3 gate-strictness recall misses
(rank −2.48 to −2.94, coverage 0.50–0.60 on real patches) and 1 true
hallucination path (phrasing fragility: "will not start" passes pylib logging
at exactly 0.75 coverage). Those 4 hard cases are the trained tev1's first
assignment.

**Coverage separates where rank saturates.** At scale (a 50,000-patch dense
wall, where every ask shares vocabulary), the raw BM25 rank floor was a coin
flip — 50% balanced. The coverage gate (threshold 0.75) scores 96.7% balanced.
True lookups land at coverage 1.00/0.75; nonexistent lookups sit at 0.50. Rank
is a wall-size-relative number; coverage is query-relative, so it stays
comparable across walls — which is also why fleet governance is
coverage-first, rank breaks ties.

**Speed.** The reply already exists on the wall before you ask. Measured M0
chain: decider microseconds + keyed wall read 33.9 µs + stitch microseconds →
a full reply under 1 ms, unstitched. The 4B smoothing pass, when wanted, costs
~0.7 s warm — and only on replies that need it.

**Disk.** 0.21 KB per patch. Ten million patches ≈ 2 GB — a working
conversational memory that fits on any SSD, held open through the OS page
cache exactly the way the engram is.

**Build rate.** 265,000 patches per second. Walls grow from real text at a
rate that makes "rebuild everything" cheaper than "incrementally patch."

**The trained tier is banked.** tev1 dataset done: 7,200 lines — 6,000 train /
1,200 val (gold 4,200/840, wrong_action 900/180, no_wall 900/180), md5-verified
zero overlap, byte-identical reruns, foreign-object contamination
substring-verified clean. Training starts on the owner's word; the recipe is
fleet-known (smartrout lineage).

---

## 3. The laws

**The speed law.** Mortar pays at wall-build time, never at answer time. Every
addition — trained tev1, stitcher-LM — may add latency only on the parts it
actually runs, and never regresses to generating every word. A system that
answers from a pre-built wall cannot get slower by growing; it can only get
more complete.

**The coverage law.** BM25 rank saturates on dense walls: when every ask shares
vocabulary with everything, rank stops separating right from wrong — out-of-wall
probes scored *better* than in-wall ones in the scale test. Coverage does not
saturate, because it asks a different question: not "who ranks highest" but
"did the wall's own words answer this ask." That is why coverage gates and
rank only ranks.

**Honest silence.** The empirical floor: correct BM25 hits scored −3.29 or
stronger; wrong hits scored −2.76 or weaker. Floor at −3.0. Below the floor or
under the coverage gate means no answer — "[no wall]" — never a guessed
signpost. A retrieval system that can refuse is the only kind that can be
trusted; the refusal is a feature with a measured boundary, and the raw scorecard
proved it: 9/9 correct-or-honest once the floor was in.

---

## 4. Live demo — every command, no edits needed

```bash
cd /c/Users/aaron/mortar

# Fleet demo: 12 agents answer toy-domain asks, then a keyed-read bench
python mortar.py

# One routed ask, keyword lane
python mortar.py ask "the pan is all burnt and sticky"

# The canon lane: pure BM25 + coverage, no keyword dictionaries in the loop
python mortar.py bm25 "the sleeping bag smells damp"     # a hit the keywords missed
python mortar.py bm25 "tent pegs keep pulling out"       # routed across agents
python mortar.py bm25 "explain quantum tunnelling"       # honest silence, no guess
python mortar.py bm25                                     # full 9-ask scorecard vs keyword lane

# Instruct -> react loop with object carry-over ("clean it" -> last object)
python react.py demo                                      # scripted 6-turn transcript, exits 0

# The 68-case bench, exit-gated at 90%
python bench.py

# Rebuild every wall from seed JSON
python mortar.py rebuild

# HTTP lane: fleet-wide, stdlib-only, port 8765
python serve.py
```

Then, from a second terminal:

```bash
curl http://localhost:8765/health
# {"ok": true, "agents": 12, "domains": [...]}

curl http://localhost:8765/agents

curl -X POST http://localhost:8765/ask \
  -H "Content-Type: application/json" \
  -d '{"text": "the mower will not start"}'
# {"domain": "garage", "reply": "[garage·bm25 -3.xx] ...", "stitched": null}

curl -X POST http://localhost:8765/ask \
  -H "Content-Type: application/json" \
  -d '{"text": "encode bytes with base64", "stitch": true}'
# adds "stitched": <smoothed reply>, "stitch_seconds": ~0.7 warm
```

The last one needs the fleet's resident 4B on Lappy (:8180, qwen35-4b); every
other command runs on this machine alone, offline, with no model loaded.

---

## 5. The boundary — what Mortar is not

**No generation.** Mortar does not write. The wall holds what was mined or
authored; the stitcher assembles it; the only model in the loop smooths joints
under a contract — same facts, no new facts, technical terms untouched. If it
is not on the wall, Mortar cannot say it, and says so.

**Closed world.** Vocabulary is scoped per domain. That is the mitigation, not
a bug: domain-scoped bots have genuinely closed vocabularies, and the honest
"[no wall]" reply is what a closed world owes its user.

**pylib answers are still rough.** Docstring fragments stitched raw read like
docstring fragments. The stitcher-LM pass fixes flow and is M1+ work.

**What the trained tev1 adds when walls go dense.** Today the gates are fixed
thresholds chosen by measurement. The tev1 verifier's job is lookup
verification, not routing: (ask, top-k patches, rank, coverage) →
verify / verify-floor / none. It is the trained version of the coverage law —
it learns where the floor sits instead of being told, it owns the 4 bench
known_bugs as its first hard cases, and it keeps every law intact: the wall
stays recall, BM25 stays routing, and silence stays silence. The same rule the
speed law sets for it holds for everything after it: it may add latency only
where it runs.
