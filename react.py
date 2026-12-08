"""MORTAR-INSTRUCT-REACT — the driven form of a mortar-agent.

Instruction in -> reaction out. A multi-turn REPL on top of the fleet:
each turn routes through the wall engine's own decider (fleet.ask_bm25),
and LAST OBJECT is carried across turns so bare actions ("clean it")
reconstruct as "<object> <action>" instead of hallucinating a patch.

Two memory layers ride on the carry:
  - CHAIN MEMORY: successful reactions are remembered as (turn, object,
    action), so "and clean it too" routes to the carried object and shows
    the prior action as context: "[pets·bm25 ...] (after scoop) ...".
  - BARE FOLLOW-UPS: "what else?" / "more" / "and now?" re-emit the owning
    wall's (object, action) menu straight from the agent — never a guess.

Run:
  python react.py        # interactive REPL
  python react.py demo   # scripted 8-turn transcript, exits 0 (no stdin)
"""
import os
import re
import sys

for _stream in (sys.stdout, sys.stderr):
    try:  # the engine's glyphs (·, —) are not on every console codepage
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import mortar  # read-only engine import

DEMO = [
    "the fish tank is cloudy",     # names an object -> carry = fish tank
    "clean it",                    # bare action -> "fish tank clean"
    "the knife has gone blunt",    # switch -> carry = knife
    "sharpen it",                  # bare action -> "knife sharpen"
    "the litter tray is overflowing",  # switch -> carry = litter tray
    "the flying car needs a pilot",    # unknown to every wall -> honest no-wall
    "and clean it too",                # chain action -> "litter tray clean", prior scoop as context
    "what else?",                      # bare follow-up -> the pets wall's pair menu
]

# Filler words dropped when rebuilding a bare action into "<object> <action>":
# pronouns and pure connectives, never content words.
FILLER = {"it", "that", "them", "this", "one", "so", "now", "then", "please", "and"}

# A line starting with one of these is a chained action on the carried object
# ("and clean it too", "also walk it"); the trailing "too" is filler as well.
CHAIN_PREFIXES = {"and", "also"}
CHAIN_FILLER = FILLER | {"too"}

# Bare follow-ups: re-emit the carried object's wall menu instead of guessing.
# The line stays compact even over a big wall: pairs past the cap fold into a
# "+N more on the wall" tail instead of one endless line.
MENU_INPUTS = {"what else", "more", "and now"}
MENU_CAP = 12

NO_OBJECT = "[react] What object should I look at?"
NO_WALL_MENU = "[react] No wall holds '{obj}' — nothing else to show yet."


def mentioned_object(fleet, text):
    """The wall object the line names, if any — or None for a bare action.

    Word-boundary match on seed object_keywords of length >= 3: stricter than
    the engine's raw-substring scorer, so filler words and bare actions
    ("clean it") never count as naming an object even when a dense wall owns
    the same words. Score is (keywords matched, longest keyword) so a specific
    name beats a passing word, and fleet order breaks exact ties.
    """
    t = text.lower()
    obj, score = None, (0, 0)
    for ag in fleet.agents:
        for o, kws in ag.object_keywords.items():
            hits = [k for k in kws if len(k) >= 3 and re.search(r"\b" + re.escape(k) + r"\b", t)]
            if hits:
                s = (len(hits), max(len(k) for k in hits))
                if s > score:
                    obj, score = o, s
    return obj


class React:
    """MORTAR-INSTRUCT-REACT loop: instruction in, reaction out, object carried."""

    def __init__(self, fleet):
        self.fleet = fleet
        self.turn = 0
        self.last_object = None
        # CHAIN MEMORY — per-session list of (turn, object, action) for every
        # successful wall reaction, in turn order. Most recent wins on lookup.
        self.chain = []

    def _owning_agent(self, obj):
        """The agent whose wall knows obj as one of its objects, or None."""
        for ag in self.fleet.agents:
            if obj in ag.object_keywords:
                return ag
        return None

    def _last_action(self, obj):
        """The most recent chained action recorded for obj, or None."""
        for _turn, o, a in reversed(self.chain):
            if o == obj:
                return a
        return None

    def _remember(self, query, resp):
        """Record a successful reaction into chain memory. The (object, action)
        comes from the wall the response itself came from — re-running that
        one agent's BM25 on the same query — never from text guessing."""
        if resp.startswith("[no wall"):
            return
        m = re.match(r"^\[([^\]·]+)·bm25", resp)
        ag = next((a for a in self.fleet.agents if a.domain == m.group(1)), None) if m else None
        if ag is None:
            return
        r = mortar.bm25_search(ag.wall(), query)
        if r:
            self.chain.append((self.turn, r[0], r[1]))

    def _menu(self, obj):
        """The owning wall's (object, action) pairs, as one compact menu line."""
        ag = self._owning_agent(obj)
        if ag is None:
            return NO_WALL_MENU.format(obj=obj)
        seen, pairs = set(), []
        for p in ag.seed["patches"]:
            pair = (p["object"], p["action"])
            if pair not in seen:
                seen.add(pair)
                pairs.append(pair)
        line = f"[react] {ag.domain} also knows: " + ", ".join(f"{o}·{a}" for o, a in pairs[:MENU_CAP])
        if len(pairs) > MENU_CAP:
            line += f", … +{len(pairs) - MENU_CAP} more on the wall"
        return line

    def _reaction(self, text):
        """Route one instruction, updating carry state. Returns the reaction."""
        carry = self.last_object
        bare = re.sub(r"[?.!,]+$", "", text.lower()).strip()
        if carry is not None and bare in MENU_INPUTS:
            # Bare follow-up: re-emit the carried object's wall menu, no answer
            # invented, carry unchanged, nothing recorded into chain memory.
            return self._menu(carry)
        chained = False
        mentioned = mentioned_object(self.fleet, text)
        first = text.split()[0].lower().strip("?.!,") if text.split() else ""
        if carry is not None and first in CHAIN_PREFIXES:
            # Chained action ("and clean it too"): it acts on the carried object
            # by definition, so a stray object-name hit (walls hold generic
            # keywords like "and") never steals the route.
            mentioned = None
            chained = True
        if mentioned is not None:
            # The line names an object: it becomes the carried object (re-ask or
            # switch), whatever the floor then says about the wall's answer.
            self.last_object = mentioned
            query = text
        elif carry is not None:
            # Bare action: reconstruct "<object> <action>" over the carried object.
            words = text.split()
            if chained:
                words = words[1:]
            words = [w for w in words if w.lower().strip("?.!,") not in CHAIN_FILLER]
            action = " ".join(words)
            self.last_object = carry  # still looking at the same object
            query = f"{carry} {action}".strip()
        else:
            return NO_OBJECT
        prior = self._last_action(self.last_object)
        resp = self.fleet.ask_bm25(query)
        self._remember(query, resp)
        if chained and prior is not None:
            # Chained action: the prior action on this object rides as context,
            # right after the wall tag: "[pets·bm25 ...] (after scoop) ...".
            end = resp.find("] ")
            if end != -1:
                return resp[:end + 2] + f"(after {prior}) " + resp[end + 2:]
        return resp

    def step(self, text):
        """One instruction line -> one turn-numbered reaction."""
        line = text.strip()
        if not line:
            return None
        self.turn += 1
        tag = f"[t{self.turn}]"
        if line in ("quit", "exit"):
            return tag + " [react] done."
        if line == "agents":
            domains = ", ".join(ag.domain for ag in self.fleet.agents)
            return f"{tag} fleet walls: {domains} ({self.fleet.size()} domains)"
        return f"{tag} {self._reaction(line)}"


def run_demo(react):
    print(f"=== MORTAR-INSTRUCT-REACT demo — {len(DEMO)} turns ===\n")
    for text in DEMO:
        print(f"user: {text}")
        print(react.step(text))
        print()
    carried = react.last_object
    print(f"[demo done] {react.turn} turns, last object carried: {carried or 'none'}")


def run_repl(react):
    print(f"=== MORTAR-INSTRUCT-REACT — {react.fleet.size()} domains on the wall ===")
    print("(instruction in, reaction out; commands: agents | quit | exit)")
    while True:
        try:
            line = input("in> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        out = react.step(line)
        if out is None:
            continue
        print(out)
        if out.endswith("[react] done."):
            break


def main():
    fleet = mortar.Fleet()
    react = React(fleet)
    if "demo" in sys.argv:
        run_demo(react)
        return 0
    run_repl(react)
    return 0


if __name__ == "__main__":
    sys.exit(main())
