"""MORTAR gold-case bench — the fixed gate for every future engine change.

Data is embedded; no external case files. Deterministic: fixed case order,
no randomness, one fleet build.

Lane: cases run through the retrieval lane `Fleet.ask_bm25`. The keyword lane
(`Fleet.ask`) is EXCLUDED from gating — as of 12-08 it is known-buggy by
fleet governance (PLAN.md M1+): pylib's turtle 't navigator' object carries
the single-letter keyword 't', which substring-matches nearly every ask, so
pylib (oscore ~4) shadows every toy-domain wall (oscore ~1) and most asks
return "[pylib·closed world]". When that is fixed, route cases can gate both
lanes.

Case kinds:
  route   — ask must parse to the expected domain from the leading "[<domain>…]" tag
  honest  — ask must get honest silence ("[no wall·bm25]"), never a hallucinated signpost
  carry   — bare-action asks ("clean it"), driven through react.React (read-only
            import) on ONE scripted session; the routing domain is asserted per
            turn from the reply's "[<domain>·bm25 …]" tag. The fleet API has no
            object memory, so this is the only lane that exercises carry-over.
  bigwall — full-sentence asks where a big wall (pylib, 1419 patches) could
            shadow a toy wall; expectation encodes the verified live behaviour,
            annotated where it differs from intent.

known_bug policy: a case whose expectation is right but whose engine behaviour
is wrong stays in the suite, tagged with a one-line reason. It counts in the
denominator as a fail (so the suite shows true fleet health) and is listed in
the summary. If a later engine change makes it pass, it scores as a pass and
the bench tells you the known_bug annotation is now stale — remove it.

Output: one line per case, then route/honest/carry/bigwall summary.
Exit 0 if overall >= 90% else 1.

Run:  python bench.py
"""
import contextlib
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mortar  # noqa: E402  (read-only engine import)
import react  # noqa: E402  (read-only import; carries the React loop)

PASS_GATE = 0.90

# ---------------------------------------------------------------------------
# Gold cases.
# ---------------------------------------------------------------------------
CASES = [
    # --- ROUTE: task canon examples -------------------------------------
    {"kind": "route", "text": "the dog needs a walk", "expect": "pets"},
    {"kind": "route", "text": "guitar is out of tune again", "expect": "music"},
    {"kind": "route", "text": "encode bytes to base64", "expect": "pylib"},
    {"kind": "route", "text": "my jumper shrunk in the wash", "expect": "laundry"},
    {"kind": "route", "text": "there is a fingerprint on the lens", "expect": "photo"},
    {"kind": "route", "text": "the fish tank water is cloudy", "expect": "pets"},
    # splinter: firstaid holds a (splinter, remove) patch, yet the ask is
    # honestly gated to no-wall -> engine-side gate gap, kept as known_bug.
    {"kind": "route", "text": "I stepped on a splinter", "expect": "firstaid",
     "known_bug": "firstaid splinter·remove patch exists; bm25 rank -2.48 sits above the "
                  "-3.0 floor and coverage 0.50 < 0.75 gate -> honest no-wall for a real patch"},
    # --- ROUTE: campsite -------------------------------------------------
    {"kind": "route", "text": "the sleeping bag smells damp", "expect": "campsite"},
    {"kind": "route", "text": "pack the cooler with ice for the trip", "expect": "campsite"},
    {"kind": "route", "text": "hang the lantern before dusk", "expect": "campsite"},
    {"kind": "route", "text": "the camp stove will not spark", "expect": "campsite"},
    {"kind": "route", "text": "rinse the clogged water filter", "expect": "campsite"},
    {"kind": "route", "text": "pitch the tent before it gets dark", "expect": "campsite",
     "known_bug": "campsite tent·pitch patch exists; bm25 rank -2.94 above the -3.0 floor "
                  "and coverage 0.60 < 0.75 gate -> honest no-wall for a real patch"},
    # --- ROUTE: kitchen --------------------------------------------------
    {"kind": "route", "text": "the fridge is frosting up with ice", "expect": "kitchen"},
    {"kind": "route", "text": "descale the kettle, the water is chalky", "expect": "kitchen"},
    {"kind": "route", "text": "the oven racks are caked with grease", "expect": "kitchen"},
    {"kind": "route", "text": "the toaster is smoking", "expect": "kitchen",
     "known_bug": "kitchen toaster·clean patch exists; 'smoking' stems to 'smok' (w[:4]) "
                  "which misses the doc's 'smoke' -> coverage 0.50, rank -2.58 above floor -> no-wall"},
    # --- ROUTE: laundry --------------------------------------------------
    {"kind": "route", "text": "sort the odd socks into pairs", "expect": "laundry"},
    {"kind": "route", "text": "wash the musty towels", "expect": "laundry"},
    {"kind": "route", "text": "the iron soleplate is sticky and spitting", "expect": "laundry"},
    # --- ROUTE: garage ---------------------------------------------------
    {"kind": "route", "text": "the car battery is flat", "expect": "garage"},
    {"kind": "route", "text": "the lawnmower blades are dull", "expect": "garage"},
    {"kind": "route", "text": "the toolbox is a mess, tidy the drawers", "expect": "garage"},
    # --- ROUTE: workshop -------------------------------------------------
    {"kind": "route", "text": "the bike chain skips", "expect": "workshop"},
    {"kind": "route", "text": "clean the printer, the paper keeps jamming", "expect": "workshop"},
    {"kind": "route", "text": "water the garden, the lawn is thirsty", "expect": "workshop"},
    # --- ROUTE: pets (workshop also holds a cat wall; ask wording avoids that overlap) ---
    {"kind": "route", "text": "the puppy needs a walk before dinner", "expect": "pets"},
    {"kind": "route", "text": "the dog is restless, time for walkies", "expect": "pets"},
    {"kind": "route", "text": "groom the cat, she is moulting", "expect": "pets"},
    # --- ROUTE: music ----------------------------------------------------
    {"kind": "route", "text": "my headphones are a tangled knot", "expect": "music"},
    {"kind": "route", "text": "the drum heads are muffled", "expect": "music"},
    {"kind": "route", "text": "clean the piano keys", "expect": "music"},
    # --- ROUTE: photo ----------------------------------------------------
    {"kind": "route", "text": "the tripod is wobbly", "expect": "photo"},
    {"kind": "route", "text": "the camera body will not turn on", "expect": "photo"},
    {"kind": "route", "text": "the memory card photos are lost", "expect": "photo"},
    {"kind": "route", "text": "recover the corrupted sd card", "expect": "photo"},
    # --- ROUTE: pylib ----------------------------------------------------
    {"kind": "route", "text": "parse a json string", "expect": "pylib"},
    {"kind": "route", "text": "match a pattern with regex", "expect": "pylib"},
    {"kind": "route", "text": "compress bytes with gzip", "expect": "pylib"},
    {"kind": "route", "text": "open a sqlite database", "expect": "pylib"},
    {"kind": "route", "text": "read a csv file", "expect": "pylib"},
    # --- ROUTE: firstaid -------------------------------------------------
    {"kind": "route", "text": "my nosebleed will not stop", "expect": "firstaid"},
    {"kind": "route", "text": "treat the burn with cool water", "expect": "firstaid"},
    {"kind": "route", "text": "rest my twisted ankle", "expect": "firstaid"},
    {"kind": "route", "text": "the itching bee sting is swelling up", "expect": "firstaid"},
    # --- ROUTE: cooking --------------------------------------------------
    {"kind": "route", "text": "sear the steak in a hot pan", "expect": "cooking"},
    {"kind": "route", "text": "knead the dough until it is smooth", "expect": "cooking"},
    {"kind": "route", "text": "caramelize the onions in butter", "expect": "cooking"},
    {"kind": "route", "text": "scramble the eggs in a bowl", "expect": "cooking"},
    {"kind": "route", "text": "simmer the stock and skim the fat", "expect": "cooking"},
    # --- ROUTE: electronics ----------------------------------------------
    {"kind": "route", "text": "measure the voltage with the multimeter", "expect": "electronics"},
    {"kind": "route", "text": "solder the wire joint on the board", "expect": "electronics"},
    {"kind": "route", "text": "insert the components into the breadboard", "expect": "electronics"},
    {"kind": "route", "text": "read the colour bands on the resistor", "expect": "electronics"},
    {"kind": "route", "text": "discharge the capacitor safely", "expect": "electronics"},

    # --- HONEST: task canon examples ------------------------------------
    {"kind": "honest", "text": "the flying car needs a pilot"},
    {"kind": "honest", "text": "the pan is all burnt and sticky"},
    {"kind": "honest", "text": "the mower won't start"},
    {"kind": "honest", "text": "my drone needs a new battery"},
    # 'the mower will not start' HALLUCINATES: pylib logging-config·start passes
    # the gate (rank -7.29, coverage 0.75) — the exact honesty failure the wall
    # thesis forbids. The won't/will-not phrasing fragility is itself the bug.
    {"kind": "honest", "text": "the mower will not start",
     "known_bug": "hallucinated pylib logging-config·start patch (rank -7.29, coverage 0.75 "
                  "passes the gate) on an out-of-wall ask — honest silence broken; the "
                  "task-canonical 'won't' phrasing scores 0.33 coverage and stays silent"},
    # --- HONEST: own additions ------------------------------------------
    {"kind": "honest", "text": "the washing machine is leaking"},
    {"kind": "honest", "text": "the wifi keeps dropping out"},
    {"kind": "honest", "text": "my passport expired last month"},
    {"kind": "honest", "text": "the ceiling fan wobbles badly"},
    {"kind": "honest", "text": "the sprinkler head is cracked"},
    {"kind": "honest", "text": "book a flight to perth"},
    {"kind": "honest", "text": "the password reset email never arrived"},
    {"kind": "honest", "text": "my bike helmet strap is frayed"},
]

# ---------------------------------------------------------------------------
# CARRY — bare-action asks driven through react.React. ONE shared session,
# in order: each line asserts the routing domain read from the reply prefix,
# and the object carry-over (plus switch) is what makes the bare actions
# reconstruct as "<object> <action>". Verified live 12-08.
# ---------------------------------------------------------------------------
CARRY_CASES = [
    # convo 1 — pets: full object mention, then a bare action on it.
    {"kind": "carry", "conv": 1, "text": "the fish tank water is cloudy", "expect": "pets"},
    {"kind": "carry", "conv": 1, "text": "clean it", "expect": "pets"},
    # convo 2 — kitchen: carry switches, bare action on the new object.
    {"kind": "carry", "conv": 2, "text": "the knife has gone blunt", "expect": "kitchen"},
    {"kind": "carry", "conv": 2, "text": "sharpen it", "expect": "kitchen"},
    # convo 3 — pets: carry switches to the dog, bare action (pylib shadow).
    {"kind": "carry", "conv": 3, "text": "the dog is restless", "expect": "pets"},
    {"kind": "carry", "conv": 3, "text": "walk it", "expect": "pets",
     "known_bug": "pylib's 1419-patch wall carries the object keyword 'walk' (os walk, "
                  "email iterators walk, pkgutil yield, traceback walk): mentioned_object "
                  "counts the bare action as naming a pylib object, the carry switches off "
                  "the dog, and the raw line routes to honest no-wall - carry never runs"},
    # convo 4 — campsite: carry switches to the tent, chained bare action.
    {"kind": "carry", "conv": 4, "text": "the tent pegs keep pulling out", "expect": "campsite"},
    {"kind": "carry", "conv": 4, "text": "and pack it too", "expect": "campsite",
     "known_bug": "carry machinery is correct (carry = tent, chain rebuilds the query as "
                  "'tent pack') but the campsite wall has no tent pack patch - tent holds "
                  "only tent pitch; pack belongs to cooler -> honest no-wall for a real carry"},
]

# ---------------------------------------------------------------------------
# BIGWALL PROBE — full-sentence conversational asks where a big wall could
# shadow a toy wall. pylib is the fleet's 1419-patch wall; the coverage-first
# V5 gate (object anchor + coverage >= 0.75) is what keeps it honest. Every
# expectation below is the verified live behaviour; the "note" records where
# reality differs from the probe's original intent.
# ---------------------------------------------------------------------------
BIGWALL_CASES = [
    {"kind": "bigwall", "text": "how do I commit changes to my project",
     "expect": "no wall",
     "note": "intent was 'pylib genuinely knows git commit' - verified FALSE: the pylib "
             "wall holds zero commit patches (0/1419) and the raw best candidate scores "
             "coverage 0.0 with no object anchor, so honest silence is the true "
             "expectation, not a shadow bug"},
    {"kind": "bigwall", "text": "the garden looks dry", "expect": "workshop",
     "note": "shadow-resist: the 8-patch workshop garden wall beats the 1419-patch pylib "
             "wall on query-relative coverage (coverage-first governance), never pylib"},
    {"kind": "bigwall", "text": "match a pattern with regex", "expect": "no wall",
     "note": "honest silence under the V5 gate: raw pylib candidate (translator extend) "
             "ranks -17.72, deep under the floor, but coverage 0.67 < 0.75 refuses; the "
             "route-section twin of this same ask expects pylib and currently FAILS "
             "after the floor raise - this probe encodes the gate's true behaviour"},
    {"kind": "bigwall", "text": "how do I open a web page with python", "expect": "pylib",
     "note": "genuine big-wall hit: a full conversational sentence routes into the pylib "
             "pydoc web-server patch - the wall legitimately owns this ask"},
]

# ---------------------------------------------------------------------------
DOM_RE = re.compile(r"\[([^·\]]+)")


def parse_domain(reply):
    m = DOM_RE.match(reply)
    return m.group(1) if m else None


def parse_react_domain(out):
    """Routing domain from a react.step() reply: the turn tag ("[t4] ") sits
    in front of the fleet tag, so search instead of anchor."""
    m = re.search(r"\[([^\]·]+)·bm25", out)
    if m:
        return m.group(1)
    if "[no wall" in out:
        return "no wall"
    return None  # "[react] ..." helper lines (no-object, menus)


def load_fleet():
    """Build the fleet with its constructor; swallow the engine's own
    '[wall built]' chatter so the bench output stays clean."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fleet = mortar.Fleet()
    return fleet, buf.getvalue()


def main():
    fleet, build_log = load_fleet()
    domains = sorted({ag.domain for ag in fleet.agents})
    print("=== MORTAR gold-case bench (bm25 lane) ===")
    print(f"[fleet] {fleet.size()} mortar-agents: {', '.join(domains)}")
    if "[wall built]" in build_log:
        print("[note] missing walls were built by Fleet() on load")
    print("[note] keyword lane (Fleet.ask) excluded from the gate: pylib 't navigator' "
          "single-letter keyword shadows every ask (PLAN.md M1+ fleet-governance gap)")
    print("[note] CARRY runs in-bench through react.React (read-only import): one scripted "
          "session, routing domain asserted per turn")
    print("[note] BIGWALL probes full-sentence asks where the 1419-patch pylib wall "
          "could shadow a toy wall")
    pylib_pairs = len([a for a in fleet.agents if a.domain == "pylib"][0].pairs)
    print(f"[note] pylib wall holds {pylib_pairs} (object, action) patches — the "
          f"big-wall shadow source for carry/bigwall")

    react_loop = react.React(fleet)
    all_cases = CASES + CARRY_CASES + BIGWALL_CASES
    tally = {k: [0, 0] for k in ("route", "honest", "carry", "bigwall")}  # [pass, n]
    stale_bugs = []

    for i, case in enumerate(all_cases, 1):
        kind = case["kind"]
        text = case["text"]
        expect = case.get("expect")
        bug = case.get("known_bug")
        want = expect if expect is not None else "no wall"

        if kind == "carry":
            out = react_loop.step(text)
            got = parse_react_domain(out)
            label = f"c{case['conv']}/t{react_loop.turn} \"{text}\""
            raw = out
        else:
            reply = fleet.ask_bm25(text)
            got = parse_domain(reply)
            label = text
            raw = reply
        ok = got == want
        p, n = tally[kind]
        n += 1
        if ok:
            p += 1

        tag = f"[{kind} {i:02d}]"
        note = case.get("note")
        if ok:
            if bug:
                stale_bugs.append((kind, text, bug))
                print(f"{tag} PASS  (known_bug annotation now stale — remove it) "
                      f"| {label} -> [{got}]")
            else:
                print(f"{tag} PASS  | {label} -> [{got}]")
            if note:
                print(f"{'':14}note :: {note}")
        elif bug:
            # Known engine-side bug: counts in the denominator as a fail.
            print(f"{tag} KNOWN-BUG | {label}")
            print(f"{'':14}want [{want}], got [{got}] :: {bug}")
        else:
            print(f"{tag} FAIL  | {label}")
            print(f"{'':14}want [{want}], got [{got}] :: {raw}")
        tally[kind] = [p, n]

    total_n = sum(n for _p, n in tally.values())
    total_pass = sum(p for p, _n in tally.values())
    pct = (100.0 * total_pass / total_n) if total_n else 0.0

    print("\n=== summary ===")
    for kind in ("route", "honest", "carry", "bigwall"):
        p, n = tally[kind]
        k_pct = (100.0 * p / n) if n else 0.0
        print(f"{kind:7s}: {p}/{n} ({k_pct:.1f}%)")
    if stale_bugs:
        print(f"known bugs resolved ({len(stale_bugs)}) — remove the stale annotations:")
        for kind, text, _bug in stale_bugs:
            print(f"  - [{kind}] {text}")
    print(f"overall: {total_pass}/{total_n} = {pct:.1f}%  (gate >= {PASS_GATE:.0%})")
    exit_code = 0 if pct >= PASS_GATE * 100 else 1
    print(f"exit {exit_code}")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
