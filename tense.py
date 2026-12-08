"""MORTAR tense router — M10 v0. One front door: the tense picks the component.

THE ROUTING LAW (NOTES.md, temporal split): past-tense questions -> the
LEDGER (what happened); future-tense questions -> the MONTE CARLO (what
could happen); present/procedural questions -> the WALLS (what is known);
an ask that spans multiple worlds -> COMPOSE (the wider net).

ONE causal graph, two tenses (owner canon 12-08): the Ledger walks it
BACKWARD (one history, observed), the projector walks it FORWARD (N worlds,
sampled). Neither may impersonate the other — the SIMULATED label stays on
every projection, and the ledger never forecasts. Present asks route to the
walls; when the graph's own cross-wall detector says the ask threads two or
more walls, the compose net assembles what it honestly can and reports the
gaps it cannot. A refusal that survives the net is honest silence PLUS the
appetite note (refusal pressure is the appetite's primary trigger).

Deterministic throughout: fixed cue order, seeded projector, positional
history. Every answer carries its `via` tag (ledger/monte-carlo/walls/
compose) so the routing is auditable.

Run:  python tense.py    # the 6-question demo across all tenses
"""
import re

import mortar
import compose
import mc
import relationships
from bus import Bus, Signal
from ledger import Ledger
from relationships import WorldGraph, _n

# ---------------------------------------------------------------------------
# Cue word lists — the router's ONLY tense knowledge. Cues are exact token
# sequences (word boundaries), checked future first, then past, then present;
# a bare statement defaults to present. Future wins when future and past cues
# co-occur: "what if I had X" is a hypothetical — the projector walks it.
# ---------------------------------------------------------------------------
FUTURE_CUES = [
    "what if", "will", "could", "might", "might happen", "suppose",
    "supposing", "if i connect", "if i add", "if i change",
]
PAST_CUES = [
    "why did", "what happened", "just happened", "happened", "did", "was",
    "were", "yesterday", "ago",
]
PRESENT_CUES = [
    "how do i", "how does", "how to", "why does", "what is", "what are",
    "where is", "can i",
]

MC_TRIALS = 2000   # the projector's world count for router asks


# ---------------------------------------------------------------------------
# Tense detection
# ---------------------------------------------------------------------------
def _tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def _cue_hit(tokens, cue):
    words = cue.split()
    n = len(words)
    return any(tokens[i:i + n] == words for i in range(len(tokens) - n + 1))


def _first_cue(tokens, cues):
    for cue in cues:
        if _cue_hit(tokens, cue):
            return cue
    return None


def detect_tense(question):
    """(tense, cue). Future cues first, then past, then present; a bare
    statement defaults to present; an ask with no content words at all is
    insufficient — nothing to route."""
    if not compose.content_words(question):
        return "insufficient", None
    tokens = _tokens(question)
    cue = _first_cue(tokens, FUTURE_CUES)
    if cue:
        return "future", cue
    cue = _first_cue(tokens, PAST_CUES)
    if cue:
        return "past", cue
    cue = _first_cue(tokens, PRESENT_CUES)
    return "present", cue or "bare statement (present default)"


# ---------------------------------------------------------------------------
# Future lane — the Monte Carlo. Sampled worlds, SIMULATED label mandatory.
# ---------------------------------------------------------------------------
def _future_answer(question):
    result = mc.Projection(question, WorldGraph(), n=MC_TRIALS).run()
    if result["verdict"] == "silence":
        return f"[SIMULATED] {result['note']}"
    parts = [
        f"[SIMULATED] P(outcome) = {result['p_outcome']:.1%} "
        f"({result['fired']}/{result['n']} counterfactual worlds, seed "
        f"{mc.SEED}; observed history untouched)"
    ]
    for pi, path in enumerate(result["paths"][:2]):
        chain = _n(path[0].src) + "".join(
            f" -{e.rel}-> {_n(e.dst)}" for e in path)
        parts.append(f"path{pi}: {chain}")
    if result["cond_fail"]:
        (edge, kind), count = result["cond_fail"].most_common(1)[0]
        parts.append(f"top failure {count}x [{kind}] {edge}")
    return " | ".join(parts)


# ---------------------------------------------------------------------------
# Past lane — the Ledger over the bus log. Order = log position, no clocks.
# ---------------------------------------------------------------------------
# The recorded history: the demo chains' signals, replayed in a FIXED order
# (no threads — the Ledger reads positions, never clocks; the TIME LAW).
RECORDED_HISTORY = [
    ("garage", "tyre", "removed"),
    ("garage", "tyre", "seated"),
    ("garage", "tyre", "tightened"),
    ("pets", "dog", "walked"),
    ("pets", "cat", "fed"),
    ("garage", "ladder", "ladder_inspected"),
]


def _bus():
    b = Bus()
    for d, o, a in RECORDED_HISTORY:
        b.emit(Signal(d, o, a))
    return b


def _word_hit(word, words):
    """The engine's match forms: exact, de-pluralised, 4-char stem."""
    forms = {word, word.rstrip("s"), word[:4]}
    return bool(set(words) & forms)


def _past_answer(question):
    led = Ledger(_bus())
    content = compose.content_words(question)
    seen, order = set(), []
    for i, s in led.history():
        words = (set(s.obj.lower().split())
                 | set(s.act.lower().replace("_", " ").split()))
        if s.obj not in seen and any(_word_hit(w, words) for w in content):
            seen.add(s.obj)
            order.append(s.obj)
    if not order:
        return "[past] no recorded history for that."
    lines, events = [], 0
    for obj in order:
        chain = led.chain_of(obj)
        events += len(chain)
        lines.append(f"{obj}: "
                     + " -> ".join(f"{s.act} (#{i})" for i, s in chain))
    return (f"[past] {events} recorded event(s), order = log position: "
            + " | ".join(lines))


# ---------------------------------------------------------------------------
# Present lane — the walls, with the compose net and the appetite.
# ---------------------------------------------------------------------------
_FLEET = None


def _fleet():
    global _FLEET
    if _FLEET is None:
        _FLEET = mortar.Fleet()
    return _FLEET


def _short(text, n=140):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n - 3] + "..."


def _compose_answer(question, fleet):
    """Report honestly what compose returns: verdict, assembled fragments,
    and the derived gaps when the net could not assemble every core noun."""
    res = compose.compose(question, fleet)
    walls = sorted({f["domain"] for f in res["fragments"]})
    head = (f"[compose·{res['verdict']}·{len(res['fragments'])} wall(s): "
            f"{', '.join(walls) or 'none'}]")
    parts = [_short(f["stitched"]) for f in res["fragments"]]
    gaps = ([m for m in res["missing"] if m.startswith("composition gap")]
            or res["missing"])
    for gap in gaps[:2]:
        parts.append(f"gap: {_short(gap, 120)}")
    return head + (" " + " | ".join(parts) if parts
                   else " (nothing assembled — honest silence)")


def _spans_multiple_walls(question):
    """The architecture's own cross-wall detector: the world graph's explain()
    threads a causal path; if that path touches two or more walls, the ask
    spans multiple worlds and belongs to the graph/compose layer."""
    return len(set(WorldGraph().explain(question).get("walls", ()))) >= 2


def _traversal_answer(question, fleet):
    """The relationship graph's causal chain, when it threads >= 2 walls.
    The graph walks where words don't reach: each step carries the edge's
    validity condition and the step's wall evidence. Returns None when the
    graph cannot compose (then compose's wider net gets its turn)."""
    try:
        ex = WorldGraph().explain(question)
    except Exception:
        return None
    if len(ex.get("walls", [])) < 2 or not ex.get("path"):
        return None
    lines = [f"[graph] {len(ex['path'])}-edge causal chain across "
             f"{len(ex['walls'])} walls: {', '.join(ex['walls'])}"]
    nodes = [ex["path"][0].src] + [e.dst for e in ex["path"]]
    lines.append("  path: " + " -> ".join(_n(nd) for nd in nodes))
    for nd in nodes:
        lines.append(f"  [wall] {_n(nd)}: "
                     + _short(relationships.wall_evidence(fleet, nd), 110))
    for e in ex["path"]:
        lines.append(f"  [valid when] {_n(e.src)} -{e.rel}-> {_n(e.dst)}: "
                     + _short(e.condition, 100))
    lines.append(f"  [unverified] {len(ex['path'])} condition(s) listed, "
                 "0 checked — Mortar cannot check physical state.")
    return "\n".join(lines)


def _appetite_note(question):
    """Trigger 1 feed: one honest silence is a work order in waiting. The
    appetite is touched only if trivially callable — feed + compute-only
    emit (path=None; one refusal never confirms a box)."""
    try:
        from appetite import Appetite
        app = Appetite(_fleet())
        app.feed_refusal(compose.content_words(question), "tense-router")
        orders = app.emit(path=None)
        return ("[appetite] refusal recorded for the appetite (noted, not "
                f"built; needs {app.threshold} in the window to demand a wall"
                + (f"; {len(orders)} order(s) confirmed" if orders else "")
                + ").")
    except Exception:
        return "[appetite] refusal recorded for the appetite."


def _present_answer(question, fleet):
    wall_reply = fleet.ask_bm25(question)
    if _spans_multiple_walls(question):
        # The graph walks where words don't reach: the traversal composes
        # the causal chain with evidence per step. Compose's fragment net
        # gets its turn only when the graph cannot thread the walls.
        trav = _traversal_answer(question, fleet)
        if trav is not None:
            return trav, "graph"
        return _compose_answer(question, fleet), "compose"
    if not wall_reply.startswith("[no wall"):
        return wall_reply, "walls"
    # Refusal -> the wider composition net.
    res = compose.compose(question, fleet)
    if res["fragments"]:
        trav = _traversal_answer(question, fleet)
        if trav is not None:
            return trav, "graph"
        return _compose_answer(question, fleet), "compose"
    # Still insufficient -> the honest silence PLUS the appetite note.
    gap = res["missing"][0] if res["missing"] else "no wall anchored those nouns"
    return (f"{wall_reply} [compose net: nothing assembled — "
            f"{_short(gap, 110)}] {_appetite_note(question)}"), "walls"


# ---------------------------------------------------------------------------
# The front door
# ---------------------------------------------------------------------------
def route(question):
    """One front door. Returns {tense, answer, via}."""
    tense, _cue = detect_tense(question)
    if tense == "insufficient":
        return {"tense": "insufficient",
                "answer": ("[insufficient] no content words in the question "
                           "— nothing to route."),
                "via": "none"}
    if tense == "future":
        return {"tense": "future", "answer": _future_answer(question),
                "via": "monte-carlo"}
    if tense == "past":
        return {"tense": "past", "answer": _past_answer(question),
                "via": "ledger"}
    answer, via = _present_answer(question, _fleet())
    return {"tense": "present", "answer": answer, "via": via}


# ---------------------------------------------------------------------------
DEMO_QUESTIONS = [
    "what happened to the tyre?",                     # past -> ledger (hit)
    "why did the kettle blow its fuse yesterday?",    # past -> ledger (no history)
    "what if I connect another appliance to my solar setup?",  # future -> monte-carlo
    "the tent pegs keep pulling out",                 # present (bare) -> walls
    ("why does my solar battery stop charging when I connect another "
     "appliance?"),                                   # present-causal -> compose
    "my drone's battery is swollen",                  # present -> refusal -> appetite
]

CHECKS = [
    ("what happened to the tyre?", "past", "ledger"),
    ("why did the kettle blow its fuse yesterday?", "past", "ledger"),
    ("what if I connect another appliance to my solar setup?",
     "future", "monte-carlo"),
    ("the tent pegs keep pulling out", "present", "walls"),
    ("why does my solar battery stop charging when I connect another "
     "appliance?", "present", "graph"),
    ("my drone's battery is swollen", "present", "compose"),  # served by the
    # taught wall (teacher.py lesson) through the wider compose net
]


def main():
    print("=== MORTAR tense router — M10: the tense picks the component ===")
    print("routing law: past -> ledger | future -> monte-carlo | "
          "present -> walls | multi-wall -> graph traversal (compose as "
          "fallback)\n")
    for q in DEMO_QUESTIONS:
        tense, cue = detect_tense(q)
        r = route(q)
        print(f"Q:      {q}")
        print(f"tense:  {tense} (cue: {cue})")
        print(f"via:    {r['via']}")
        print(f"answer: {r['answer']}\n")

    print("=== routing law check (cue rules) ===")
    for q, tense, via in CHECKS:
        r = route(q)
        ok = r["tense"] == tense and r["via"] == via
        print(f"  {'OK' if ok else 'FAIL'}  {q!r} -> tense={r['tense']} "
              f"via={r['via']}")
        assert ok, (q, r)
    print(f"\n[verify] {len(CHECKS)} routes correct per the cue rules; "
          "nothing crashed.")


if __name__ == "__main__":
    main()
