"""compose.py — MORTAR M7b: the compositional answerer v0 (honest, retrieval-only).

Some questions need more than one wall: "why does my solar battery stop
charging when I connect another appliance?" lives across solar (appliance
priority), circuits (parallel share) and battery (charge current). The routing
lane fleet.ask_bm25 returns ONE patch from ONE wall — the composition gap.
compose() assembles evidence from every wall that honestly clears a bar.

v0 rules (no fake reasoning, no generation beyond the shared stitcher):
  1. Content words are pulled from the ask (engine's own definition).
  2. Every wall is probed once with mortar.bm25_search (the same probe the
     engine's ask_bm25 loop uses). A candidate is admitted if it passes the
     engine's gate (coverage >= 0.75, or rank <= BM25_FLOOR with cov >= 0.5)
     OR the wider composition net: coverage >= 0.60 AND the ask anchors the
     candidate's OBJECT region. THE NET IS WIDER THAN THE ROUTING GATE BY
     DESIGN — stated here, not hidden. A contributing wall must additionally
     be anchored by a core noun, not just any content word.
  3. Core nouns are DERIVED, not hand-listed: a content word is a noun iff it
     anchors at least one wall's object region somewhere in the fleet.
  4. Verdicts: >= 2 contributing domains -> "composed"; exactly 1 domain that
     covers every core noun -> "single"; anything else -> "insufficient".
  5. Fragments are stitched wall text only (mortar.stitch), joined with "; ".
     MISSING is derived: each core noun no admitted fragment covers lists the
     walls that anchor it and why their probe failed the net. A wall whose
     probe matched only glue words cannot honestly be named as missing — v0
     states the gap structurally instead.

Run:
  python compose.py    # three cases: target (vs baseline), single, nonsense
"""
import json
import re

import mortar

# The composition net: coverage bar below the routing gate (0.75), above the
# engine's hybrid floor companion (0.5). Wider on purpose — composition is
# recall-hungry; the object-anchor keeps it from leaking.
NET_COVERAGE = 0.60


def content_words(text):
    """Engine-consistent content words (ask_bm25's own definition)."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w for w in words if len(w) > 2 and w not in mortar.STOPWORDS]


def word_forms(w):
    """The engine's match forms: exact, de-pluralised, 4-char stem."""
    return {w, w.rstrip("s"), w[:4]}


def object_region(agent, obj, act):
    """The engine's V5 object region: object keywords that don't name the
    action, plus the object's own words (replicated from Fleet.ask_bm25)."""
    region = {k.lower() for k in agent.object_keywords.get(obj, [])
              if not (act and act in k.lower())}
    region.update(obj.lower().split())
    return region


def region_anchors(region, word):
    return bool(word_forms(word) & region)


def wall_anchors(agent, word):
    """Does ANY patch region on this wall anchor the word? (noun derivation)"""
    for obj, act in agent.pairs:
        if region_anchors(object_region(agent, obj, act), word):
            return True
    return False


def candidate_hits(agent, obj, act, words):
    """Content words that hit one candidate's doc (engine's forms, engine's
    own ft doc — the same text bm25_search scored)."""
    row = agent.wall().execute(
        "SELECT doc FROM ft WHERE object=? AND action=?", (obj, act)).fetchone()
    if not row:
        return set()
    doc_words = set(row[0].lower().split())
    return {w for w in words if word_forms(w) & doc_words}


def compose(question, fleet=None):
    """Assemble multi-wall evidence for one question. Returns:

      {"verdict": "composed"|"single"|"insufficient",
       "fragments": [{"domain", "object", "action", "stitched"}, ...],
       "missing": [derived gap strings]}
    """
    if fleet is None:
        fleet = mortar.Fleet()
    content = content_words(question)
    probe = " ".join(content)

    # Probe EVERY wall — one bm25_search each, exactly the engine's loop.
    probe_res = {ag.domain: mortar.bm25_search(ag.wall(), probe)
                 for ag in fleet.agents}

    # Core nouns are wall-derived: a content word is a noun iff some wall's
    # object region anchors it. No hand-written noun list.
    nouns = {w: sorted(ag.domain for ag in fleet.agents
                       if wall_anchors(ag, w))
             for w in content}
    noun_words = {w for w, ds in nouns.items() if ds}

    # Admission: engine gate OR wider net (net demands an object anchor).
    # Then step-3 discipline: a contributing wall must be noun-anchored.
    fragments = []
    admitted_regions = {}   # domain -> region of the admitted patch
    for ag in fleet.agents:
        r = probe_res[ag.domain]
        if not r:
            continue
        obj, act, rank, cov = r
        strict = cov >= mortar.COVERAGE_GATE or (
            rank <= mortar.BM25_FLOOR and cov >= 0.5)
        region = object_region(ag, obj, act)
        net = cov >= NET_COVERAGE and any(
            region_anchors(region, w) for w in content)
        if not (strict or net):
            continue
        if not any(region_anchors(region, w) for w in noun_words):
            continue  # step 3: core nouns must anchor the contributing wall
        stitched = mortar.stitch(ag.wall(), obj, act)
        if stitched is None:
            continue
        fragments.append({"domain": ag.domain, "object": obj,
                          "action": act, "stitched": stitched})
        admitted_regions[ag.domain] = region

    domains = sorted(admitted_regions)
    covered = {w for w in noun_words
               if any(region_anchors(admitted_regions[d], w) for d in domains)}

    if not domains:
        verdict = "insufficient"
    elif len(domains) >= 2:
        verdict = "composed"
    elif noun_words <= covered:
        verdict = "single"
    else:
        verdict = "insufficient"

    # MISSING — derived only: core nouns no admitted fragment covers, with
    # the walls that anchor them and their probe verdicts. Glue-word-only
    # matches name no wall (stated structurally in the gap line).
    missing = []
    uncovered = sorted(noun_words - covered)
    for w in uncovered:
        parts = []
        for d in nouns[w]:
            r = probe_res.get(d)
            if d in admitted_regions:
                parts.append(f"{d} (answered, other patch)")
            elif r:
                parts.append(f"{d} rank {r[2]:.2f} cov {r[3]:.2f} below net")
            else:
                parts.append(f"{d} no probe hit")
        missing.append(f"'{w}': anchored by {', '.join(parts)}; unassembled")
    if not probe:
        missing.append("no content words in the ask — nothing to probe")
    elif verdict == "insufficient" and domains:
        # Walls whose probe matched ONLY glue words (no core noun) can't be
        # honestly named as missing — the ask never reached their subject.
        noun_hit_walls = set()
        for ag in fleet.agents:
            r = probe_res[ag.domain]
            if not r or ag.domain in admitted_regions:
                continue
            if candidate_hits(ag, r[0], r[1], content) & noun_words:
                noun_hit_walls.add(ag.domain)
        glue_only = sorted(d for d, r in probe_res.items()
                           if r and d not in admitted_regions
                           and d not in noun_hit_walls)
        missing.append(
            f"composition gap: {len(domains)} wall(s) assembled "
            f"({', '.join(domains)}), {len(uncovered)} core noun(s) "
            f"unassembled ({', '.join(uncovered) or 'none'}); "
            f"{len(glue_only)} other wall(s) matched only glue words "
            f"({', '.join(glue_only) or 'none'}) and cannot honestly be "
            f"named from this ask")

    return {"verdict": verdict, "fragments": fragments, "missing": missing}


def main():
    fleet = mortar.Fleet()
    target = "why does my solar battery stop charging when I connect another appliance?"

    print("=== M7b compose — case 1: target (baseline vs composed) ===")
    print(f"ask:      {target}")
    print(f"baseline: {fleet.ask_bm25(target)}")
    result = compose(target, fleet)
    print(f"composed: " + " ; ".join(f["stitched"] for f in result["fragments"]))
    print(json.dumps(result, indent=2))
    print(f">>> TARGET VERDICT: {result['verdict']} "
          f"({', '.join(sorted({f['domain'] for f in result['fragments']})) or 'no walls'})")

    for label, q in [("case 2: single-wall question",
                      "the kettle is slow to boil"),
                     ("case 3: nonsense question",
                      "the flying car needs a pilot")]:
        print(f"\n=== M7b compose — {label} ===")
        print(f"ask: {q}")
        result = compose(q, fleet)
        joined = " ; ".join(f["stitched"] for f in result["fragments"])
        print(joined if joined else "[no fragments admitted — honest silence]")
        print(json.dumps(result, indent=2))
        print(f">>> VERDICT: {result['verdict']}")


if __name__ == "__main__":
    main()
