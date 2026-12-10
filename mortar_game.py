"""MORTAR game — a textual SCUMM running on Mortar's own architecture.

THE WORLD IS MORTAR: a pirate-island wall seed (data/pirate_island.seed.json)
built and read through the same wall machinery as every other mortar wall
(mortar.build_agent_wall + mortar.MortarAgent + mortar.stitch). NOUNS are
wall objects; every object's descriptions are signposts on that wall, cited
when asked (provenance per mortar.provenance_for, rank from mortar's BM25).

VERBS ARE EARTH AND SKY (the records.py OPERATOR_CLASS split): earth verbs
navigate the physical graph (go, take, use X with Y, open, look at X,
give X to Y, push, pull); sky verbs navigate the wall abstractly
(talk to X about Y, ask X about Y — a real BM25 ask over the wall,
rank-cited like Fleet.ask_bm25, anchored on the noun it was aimed at).

THE BODIES ARE THE PUZZLES: "use X with Y" is the do-operator binding test.
It succeeds ONLY where the seed defines causal support (the iron key BINDS
the lock; the banana BINDS the monkey's want; root beer BINDS the ghost
pirate's thirst). Each success births AND binds a real Body in bodies.py's
BodyRegistry — the player builds the world by solving it. A failed binding
is the honest refusal ("that doesn't work here") plus a structural hint
read from the target's own wall signs — never a fake success.

THE LEDGER IS THE JOURNAL: every player action (verb + nouns + result +
episode number) is appended position-ordered in the bus.Signal shape, no
clocks (the time law, ledger.py). Player location, inventory and world
flags are DERIVED from the journal and the bodies registry — there is no
other game-state dict. Unknown verb/object combos get the classic dry
refusal, and only when the walls genuinely don't support the action.

THE QUEST: take the map, unlock the dock's chest with the iron key, give
the root beer inside to the ghost pirate guarding the ship, board, sail.
The win births the escape body — the assembly of every binding the player
made, plus ship and sea.

Run:
  python mortar_game.py            # the REPL
  python mortar_game.py --demo     # self-test: the whole quest, played
"""
import json
import os
import re
import sys
import threading

import mortar    # the wall machinery: build_agent_wall, MortarAgent, stitch, bm25
import bodies    # the bodies registry: successful bindings become real Bodies
from ledger import Ledger  # position-ordered queries — the temporal law, reused

HERE = os.path.dirname(os.path.abspath(__file__))
SEED_PATH = os.path.join(HERE, "data", "pirate_island.seed.json")

GAME_DOMAIN = "game"                # the journal's channel (bus.Signal shape)
GO_ACTS = ("go", "board", "sail")   # journal acts that move the player
EARTH_VERBS = ("go", "take", "use", "unlock", "open", "look", "give", "push",
               "pull", "board", "sail")     # records.py OPERATOR_CLASS: earth
SKY_VERBS = ("talk", "ask")                 # records.py OPERATOR_CLASS: sky
TWO_NOUN_SEPS = {"use": " with ", "unlock": " with ", "give": " to ",
                 "talk": " about ", "ask": " about "}
FILLER = {"the", "a", "an", "at", "to", "about", "with", "up", "on", "my",
          "some", "of", "out", "off", "in", "into", "over", "there"}
VERB_WORDS = {
    "go": "go", "walk": "go", "enter": "go", "head": "go", "move": "go",
    "board": "board",
    "take": "take", "get": "take", "grab": "take", "pick": "take",
    "use": "use", "unlock": "unlock",
    "open": "open", "push": "push", "pull": "pull",
    "look": "look", "examine": "look", "inspect": "look", "read": "look",
    "give": "give", "hand": "give", "offer": "give", "feed": "give",
    "talk": "talk", "speak": "talk", "ask": "ask", "sail": "sail",
    "insult": "talk", "fight": "use", "drink": "use",
    "inventory": "inventory", "inv": "inventory",
    "journal": "journal", "log": "journal",
    "bodies": "bodies", "help": "help", "quit": "quit", "exit": "quit",
}


# ---------------------------------------------------------------------------
class JournalSignal:
    """bus.Signal shape without the clock: (domain, obj, act, payload) + seq.
    Order is position in the journal — ledger.py's time law. The payload
    carries the verb's nouns, the honest result and the episode number."""

    __slots__ = ("seq", "domain", "obj", "act", "payload")

    def __init__(self, seq, obj, act, payload=None):
        self.seq, self.obj, self.act = seq, obj, act
        self.domain = GAME_DOMAIN
        self.payload = dict(payload or {})

    def matches(self, pattern):
        return all(v is None or getattr(self, k) == v
                   for k, v in pattern.items())


class Journal:
    """THE LEDGER IS THE JOURNAL: append-only, position-ordered, no clocks.
    ledger.py's Ledger is reused verbatim for the ordered queries."""

    def __init__(self):
        self.log = []
        self._ledger = Ledger(self.log)

    def append(self, obj, act, payload):
        sig = JournalSignal(len(self.log), obj, act, payload)
        self.log.append(sig)
        return sig

    def __len__(self):
        return len(self.log)

    def history(self, pattern=None):
        return self._ledger.history(pattern)

    def happens_before(self, a, b):
        return self._ledger.happens_before(a, b)

    def lines(self):
        return ["  #%d  e%-3d %-8s %-14s -> %s" %
                (s.seq, s.payload.get("episode", 0), s.act, s.obj,
                 s.payload.get("result", "?"))
                for s in self.log]

    def assert_no_clocks(self):
        for s in self.log:
            if "ts" in s.payload or "time" in s.payload:
                raise ValueError("clock leaked into the game journal")


# ---------------------------------------------------------------------------
class Game:
    """One pirate island: one wall, one bodies registry, one journal."""

    def __init__(self, seed_path=SEED_PATH):
        # the wall: the same build + keyed-read machinery as every other wall
        wall = os.path.splitext(seed_path)[0] + ".sqlite"
        if (not os.path.exists(wall)
                or os.path.getmtime(wall) < os.path.getmtime(seed_path)):
            mortar.build_agent_wall(seed_path)
        self.agent = mortar.MortarAgent(seed_path)
        with open(seed_path, encoding="utf-8") as f:
            self.seed = json.load(f)
        self.world = self.seed.get("world", {})
        self.bodies_reg = bodies.BodyRegistry()  # successful bindings live here
        self.journal = Journal()
        self._lock = threading.Lock()            # the serve lane is threaded
        self._verdict = "refused"                # the command's honest outcome
        # noun table: longest keyword first, resolved on word boundaries —
        # so "iron key" wins over "key", and \bkey\b never bites inside "monkey"
        nouns = []
        for obj, kws in self.agent.object_keywords.items():
            nouns.extend((k.lower(), obj) for k in set(list(kws) + [obj]))
        self._nouns = sorted(set(nouns), key=lambda p: (-len(p[0]), p[1]))

    # -- wall reads -----------------------------------------------------------
    def _stitch(self, obj, act):
        """Keyed wall read: the patch's signposts, stitched by mortar.stitch."""
        return mortar.stitch(self.agent.wall(), obj, act)

    def _cite(self, obj, act, query=None):
        """The citation: wall provenance, plus the BM25 rank when retrieval
        actually returns this exact pair for the ask (honest, never invented)."""
        prov = self.agent.provenance(obj, act)
        rank = ""
        if query:
            r = mortar.bm25_search(self.agent.wall(), query)
            if r and r[0] == obj and r[1] == act:
                rank = "bm25 %.2f·" % r[2]
        return "[%s·%s%s/%s] " % (self.agent.domain, rank,
                                  prov["source"], prov["confidence"])

    def _hint(self, target):
        """The structural hint for a blocked move or failed binding: the
        target's own look signs from the wall — describe, never fake."""
        if (target, "look") in self.agent.pairs:
            return self._stitch(target, "look")
        for act in self.world.get("hint_acts", ()):
            if (target, act) in self.agent.pairs:
                return self._stitch(target, act)
        return ""

    # -- derived state: nothing stored here, all of it is read back ----------
    def location(self):
        for _, s in reversed(self.journal.history()):
            if s.act in GO_ACTS and s.payload.get("result") == "done":
                return s.obj
        return self.world.get("start", "dock")

    def inventory(self):
        carried = []
        for _, s in self.journal.history({"act": "take"}):
            if s.payload.get("result") == "done" and s.obj not in carried:
                carried.append(s.obj)
        for _, s in self.journal.history({"act": "give"}):
            if s.payload.get("result") == "done" and s.obj in carried:
                carried.remove(s.obj)
        return carried

    def _organ(self, obj, act):
        return "org[%s:%s*%s]" % (self.agent.domain, obj, act)

    def _binding_row(self, x, y):
        for row in self.world.get("bindings", []):
            if ((row["instrument"] == x and row["target"] == y)
                    or (row["instrument"] == y and row["target"] == x)):
                return row
        return None

    def _members(self, row):
        return sorted([self._organ(row["instrument"], "give"),
                       self._organ(row["target"], row["act"])])

    def binding_done(self, instrument, target):
        row = self._binding_row(instrument, target)
        if row is None:
            return False
        body = self.bodies_reg.get(bodies.body_id_for(self._members(row)))
        return body is not None and body.alive

    # -- the loop -------------------------------------------------------------
    def handle(self, command):
        with self._lock:
            episode = len(self.journal) + 1
            self._verdict = "refused"  # honest until a success says otherwise
            verb, nouns, narration = self._dispatch(str(command).strip())
            self.journal.append(nouns.get("obj") or self.location(),
                                verb or "unknown",
                                {"text": str(command).strip(), "nouns": nouns,
                                 "result": self._verdict, "episode": episode})
            return {"narration": narration,
                    "journal_entries": len(self.journal),
                    "bodies": [b.to_dict()
                               for b in self.bodies_reg.bodies.values()
                               if b.alive]}

    def _dispatch(self, text):
        verb, nouns = self._parse(text)
        routes = {
            "go": lambda: self._go(nouns), "board": lambda: self._board(nouns),
            "take": lambda: self._take(nouns), "use": lambda: self._use(nouns),
            "unlock": lambda: self._use(nouns), "give": lambda: self._give(nouns),
            "open": lambda: self._open(nouns), "push": lambda: self._open(nouns),
            "pull": lambda: self._open(nouns),
            "look": lambda: self._look(nouns, text),
            "talk": lambda: self._talk(nouns, text),
            "ask": lambda: self._talk(nouns, text),
            "sail": lambda: self._sail(nouns),
            "inventory": lambda: self._inventory(),
            "journal": lambda: self._journal_cmd(),
            "bodies": lambda: self._bodies_cmd(),
            "help": lambda: self._help(),
            "quit": lambda: "There is no leaving this island — except by sailing.",
        }
        route = routes.get(verb)
        if route is None:
            return verb, nouns, ("That's not a verb these walls hold. "
                                 "(earth: %s — sky: talk to X about Y)"
                                 % ", ".join(EARTH_VERBS))
        return verb, nouns, route()

    def _parse(self, text):
        """(verb, nouns) — nouns resolved on word boundaries, longest first."""
        low = " ".join(re.findall(r"[a-z']+", str(text).lower()))
        verb = next((VERB_WORDS[t] for t in low.split() if t in VERB_WORDS), None)
        sep = TWO_NOUN_SEPS.get(verb)
        parts = [p.strip() for p in low.split(sep, 1)] if sep and sep in low else [low]

        def clean(fragment):
            return " ".join(w for w in fragment.split()
                            if w not in FILLER and w not in VERB_WORDS)

        nouns = {"obj": None, "target": None, "topic": None}
        nouns["obj"] = self._resolve(clean(parts[0]))
        if len(parts) > 1:
            key = "topic" if verb in SKY_VERBS else "target"
            nouns[key] = self._resolve(clean(parts[1]))
        return verb, nouns

    def _resolve(self, fragment):
        if not fragment:
            return None
        for keyword, obj in self._nouns:
            if re.search(r"\b%s\b" % re.escape(keyword), fragment):
                return obj
        return None

    # -- visibility: honest walls only describe what is actually there --------
    def _visible(self, obj):
        here = self.location()
        return (obj == here
                or self.world.get("item_at", {}).get(obj) == here
                or obj in self.world.get("horizon", {}).get(here, []))

    # -- earth verbs ----------------------------------------------------------
    def _look(self, n, text):
        obj = n["obj"]
        if obj is None:  # plain look: the room's own signposts
            here = self.location()
            self._verdict = "done"
            return self._cite(here, "look", "look at the %s" % here) + (
                self._stitch(here, "look")
                or "[no wall] The wall for '%s' holds no look signs." % here)
        if not self._visible(obj):
            return ("The %s isn't in sight from the %s — the walls won't "
                    "describe what isn't there." % (obj, self.location()))
        if (obj, "look") not in self.agent.pairs:
            return ("[%s·closed world] The wall for '%s' has no 'look' signs."
                    % (self.agent.domain, obj))
        self._verdict = "done"
        return self._cite(obj, "look", text) + self._stitch(obj, "look")

    def _go(self, n):
        place = n["obj"]
        if place is None:
            return "Go where? The island has places; name one."
        place = self.world.get("aliases", {}).get(place, place)
        here = self.location()
        if place == "sea":
            return "The sea isn't reached by walking — from a deck, sail."
        if place not in self.world.get("locations", {}):
            return "There is no way to '%s' on this island's walls." % place
        if place == here:
            return "You are already standing in the %s." % here
        exits = self.world.get("locations", {}).get(here, {}).get("exits", [])
        if place not in exits:
            return ("You can't go to the %s from the %s. The %s admits: %s."
                    % (place, here, here, ", ".join(exits) or "nowhere"))
        gate = self.world.get("move_gates", {}).get(place)
        if gate:
            blocked, why = self._gate_blocked(gate)
            if blocked:
                return ("The way to the %s is barred — %s. %s"
                        % (place, why, self._hint(gate["binding"][1])
                        if "binding" in gate else ""))
        self._verdict = "done"
        return (self._cite(place, "go", "go to the %s" % place)
                + self._stitch(place, "go"))

    def _board(self, n):
        if n["obj"] != "ship":
            return "Board what? The only ship rides at the dock's end."
        n["obj"] = self.world.get("aliases", {}).get("ship", "deck")
        return self._go(n)

    def _gate_blocked(self, gate):
        if "binding" in gate:
            a, b = gate["binding"]
            if not self.binding_done(a, b):
                return True, gate.get("needs", "unbound")
        if "journal" in gate:
            pat = gate["journal"]
            if not any(s.payload.get("result") == "done"
                       for _, s in self.journal.history(
                           {"act": pat["act"], "obj": pat["obj"]})):
                return True, gate.get("needs", "not yet done")
        return False, None

    def _take(self, n):
        item = n["obj"]
        if item is None:
            return "Take what?"
        if item in self.inventory():
            return "You already carry the %s." % item
        if item not in self.world.get("takeable", []):
            return ("The %s is not the kind of thing this island lets you "
                    "pick up." % item)
        if not self._visible(item):
            return "The %s isn't here with you." % item
        gate = self.world.get("take_gates", {}).get(item)
        if gate:
            a, b = gate["binding"]
            if not self.binding_done(a, b):
                held = gate.get("held_by") or gate.get("inside")
                return ("The %s is not yours to take yet — the %s holds it. %s"
                        % (item, held, self._hint(held)))
        self._verdict = "done"
        return (self._cite(item, "take", "take the %s" % item)
                + self._stitch(item, "take"))

    def _use(self, n):
        if n["obj"] is None:
            return "Use what?"
        if n["target"] is None:
            return "Use it with what?"
        return self._binding(n["obj"], n["target"], verb="use")

    def _give(self, n):
        if n["obj"] is None or n["target"] is None:
            return "Give what to whom?"
        return self._binding(n["obj"], n["target"], verb="give")

    # -- THE DO-OPERATOR BINDING TEST -----------------------------------------
    def _binding(self, x, y, verb):
        row = self._binding_row(x, y)
        if row is None:
            return ("That doesn't work here — the walls hold no binding "
                    "between the %s and the %s. %s" % (x, y, self._hint(y)))
        instrument, target = row["instrument"], row["target"]
        if verb == "give" and instrument != x:
            return ("That doesn't work here — the %s is not what the %s "
                    "wants. %s" % (x, y, self._hint(y)))
        if self.binding_done(instrument, target):
            bid = bodies.body_id_for(self._members(row))
            return ("Already bound: the %s binds the %s (%s) — body %s stands."
                    % (instrument, target, row["act"], bid))
        if instrument not in self.inventory():
            return "You aren't holding the %s." % instrument
        if not self._visible(target):
            return "The %s isn't here with you." % target
        # causal support holds: birth + bind a real Body (bodies.py law)
        members = self._members(row)
        episode = len(self.journal) + 1
        proposal = "proposal[%s->%s.%s]@e%d" % (instrument, target,
                                                row["act"], episode)
        validity = [row.get("support", "causal support declared in the seed"),
                    "player held the %s within sight of the %s"
                    % (instrument, target)]
        body, _ = self.bodies_reg.birth(members, proposal, validity, "e%d" % episode)
        self.bodies_reg.bind(body, proposal,
                             "do-operator held: %s binds %s.%s"
                             % (instrument, target, row["act"]))
        self._verdict = "done"
        return (self._cite(target, row["act"]) + self._stitch(target, row["act"])
                + "  [body %s born+bound — %s]" % (body.body_id, ", ".join(members)))

    def _open(self, n):
        obj = n["obj"]
        if obj is None:
            return ("Open what? (things that open here: %s)"
                    % ", ".join(o for o in sorted(self.agent.object_keywords)
                                if (o, "open") in self.agent.pairs
                                or (o, "unlock") in self.agent.pairs))
        if (obj, "open") in self.agent.pairs:
            self._verdict = "done"
            return (self._cite(obj, "open", "open the %s" % obj)
                    + self._stitch(obj, "open"))
        if (obj, "unlock") in self.agent.pairs:
            row = self._binding_row("key", obj)
            if row and "key" in self.inventory():
                return self._binding("key", obj, verb="use")
            return ("The %s is locked — it wants the key that fits. %s"
                    % (obj, self._hint(obj)))
        return ("[%s·closed world] The wall for '%s' has no 'open' signs."
                % (self.agent.domain, obj))

    def _sail(self, n):
        here = self.location()
        if here != "deck":
            return "You'd have to be aboard to sail — the ship is at the dock."
        self._verdict = "done"
        n["obj"] = "sea"  # the journal's position now reads: at sea
        # THE WIN: assemble the escape body from every binding the player made
        spec = self.world.get("escape", {})
        members = [self._organ(o, a) for o, a in
                   spec.get("members", [["ship", "board"], ["sea", "sail"]])]
        if spec.get("with_bindings", True):
            for row in self.world.get("bindings", []):
                members.extend(self._members(row))
        members = sorted(set(members))
        episode = len(self.journal) + 1
        proposal = spec.get("proposal", "proposal[escape]") + "@e%d" % episode
        validity = ["%s binds %s (%s)" % (r["instrument"], r["target"], r["act"])
                    for r in self.world.get("bindings", [])]
        body, _ = self.bodies_reg.birth(members, proposal, validity, "e%d" % episode)
        self.bodies_reg.bind(body, proposal, "do-operator held: the island let go")
        return (self._cite("sea", "sail", "sail") + self._stitch("sea", "sail")
                + "  [escape body %s born+bound — %d organs]"
                % (body.body_id, len(members)))

    # -- sky verbs ------------------------------------------------------------
    def _talk(self, n, text):
        npc = n["obj"]
        if npc is None:
            return "Talk to whom?"
        if not self._visible(npc):
            return "The %s isn't here to talk to." % npc
        if (npc, "talk") not in self.agent.pairs:
            return ("[%s·closed world] The wall for '%s' has no 'talk' signs."
                    % (self.agent.domain, npc))
        topic = n.get("topic")
        query = text if topic else "talk to the %s" % npc
        # the real retrieval ask: BM25 ranks the wall; the pair must anchor the npc
        r = mortar.bm25_search(self.agent.wall(), query)
        if r and r[0] == npc and r[1] == "talk":
            self._verdict = "done"
            return self._cite(npc, "talk", query) + self._stitch(npc, "talk")
        return ("[%s·closed world on '%s'] The wall has no talk signs there — "
                "what the %s says anyway: %s" % (self.agent.domain,
                                                 topic or "that", npc,
                                                 self._stitch(npc, "talk")))

    # -- UI verbs (still journaled: every player action happened) -------------
    def _inventory(self):
        self._verdict = "done"
        carried = self.inventory()
        if not carried:
            return "Your pockets are empty — the journal holds no takes outstanding."
        return "The journal says you carry: %s." % ", ".join(carried)

    def _journal_cmd(self):
        self._verdict = "done"
        return ("The journal — what has actually happened, position-ordered:\n"
                + "\n".join(self.journal.lines()))

    def _bodies_cmd(self):
        self._verdict = "done"
        if not self.bodies_reg.bodies:
            return "No bodies yet — the world is unbound; solve something."
        lines = ["  %s  [%s]  %s" % (bid, b.state, ", ".join(b.members))
                 for bid, b in sorted(self.bodies_reg.bodies.items())]
        return ("Bodies — every binding you made, on the structure channel:\n"
                + "\n".join(lines))

    def _help(self):
        self._verdict = "done"
        return "\n".join([
            "EARTH verbs: go <place>, take <thing>, look at <thing>,",
            "  open/push/pull <thing>, use <thing> with <thing>,",
            "  give <thing> to <someone>, board the ship, sail.",
            "SKY verbs: talk to <someone> about <thing>, ask <someone> about <thing>.",
            "Also: inventory, journal, bodies, quit.",
            "THE QUEST: the monkey has the map; the chest wants a key;",
            "the ghost wants root beer; the ship wants sailing.",
        ])


# ---------------------------------------------------------------------------
WORLDS = {}  # name -> one persistent world per name (the serve lane reuses it)


def world(name="pirate"):
    """THE WORLD SELECTOR: pirate (this file's island) | monkey_island
    (Melee Island — the owner's homage) | cultivation (cultivation.py's
    xianxia layer — same bones, storms instead of tides)."""
    if name not in WORLDS:
        if name == "cultivation":
            import cultivation
            WORLDS[name] = cultivation.CultivationWorld()
        elif name == "monkey_island":
            WORLDS[name] = Game(os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "data", "monkey_island.seed.json"))
        else:
            WORLDS[name] = Game()
    return WORLDS[name]


def repl():
    name = (sys.argv[sys.argv.index("--world") + 1] if "--world" in sys.argv
            else "pirate")
    game = world(name)
    print("=" * 64)
    print(getattr(game, "TITLE",
                  "PIRATE ISLAND — a textual SCUMM on Mortar's earth/sky/noun-bodies"))
    print("=" * 64)
    print(getattr(game, "INTRO",
                  "You wash ashore at the dock with an empty coat and a strong opinion."))
    print("Type help for verbs; look to see where you stand; quit to leave.")
    while True:
        try:
            line = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n[sail away] — the journal keeps what happened.")
            return 0
        if not line:
            continue
        if line.lower() in ("quit", "exit"):
            print("You step off the island in your mind. The journal stands.")
            return 0
        print(game.handle(line)["narration"])


QUEST = [
    "look",
    "take grog",
    "take sword",
    "use sword with ghost pirate",     # the WRONG binding — refused honestly
    "go jungle",
    "take banana",
    "give banana to monkey",           # binding 1 — the map released
    "take map",
    "look at map",
    "open door",
    "go mansion",
    "give grog to governor",           # binding 2 — the key released
    "take key",
    "go jungle",
    "go dock",
    "use key with treasure chest",     # binding 3 — the chest opens
    "take root beer",
    "give root beer to ghost pirate",  # binding 4 — the gangplank clears
    "board ship",
    "sail",                            # the escape body — the win
]


def demo():
    """Self-test: play the ENTIRE quest, prove the honest refusal, prove the
    journal and the bodies record the journey."""
    game = Game()
    taken = {}
    print("=== MORTAR GAME — self-test: the whole quest, played ===")
    for cmd in QUEST:
        out = game.handle(cmd)
        taken[cmd] = out
        print("\n> %s" % cmd)
        print(out["narration"])

    checks = []

    def check(label, cond, detail=""):
        checks.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", label,
                               (" - " + detail) if detail else ""))

    print("\n=== the proofs ===")
    wrong = taken["use sword with ghost pirate"]["narration"]
    check("a WRONG binding refuses honestly (sword vs ghost pirate)",
          "doesn't work here" in wrong and "thirsty" in wrong,
          wrong[:76] + "...")
    check("each successful binding is a real Body (bodies.py): 4 bindings + escape",
          len([b for b in game.bodies_reg.bodies.values() if b.alive]) == 5,
          ", ".join(sorted(game.bodies_reg.bodies)))
    win = taken["sail"]["narration"]
    check("the win narration comes from the sea's wall signs",
          "thumbprint" in win and "escape body" in win)
    check("the journal recorded the whole journey (one entry per command)",
          len(game.journal) == len(QUEST), "%d entries" % len(game.journal))
    game.journal.assert_no_clocks()
    check("the journal is position-ordered and clock-free (the time law)",
          all(s.seq == i for i, s in enumerate(game.journal.log)))
    check("ledger.happens_before: take map BEFORE give root beer",
          game.journal.happens_before(
              game.journal.history({"act": "take", "obj": "map"})[0][1],
              game.journal.history({"act": "give", "obj": "root beer"})[0][1]))
    check("inventory derived from the journal at the win",
          game.inventory() == ["sword", "map", "key"], str(game.inventory()))
    check("the player sailed: location derived from the journal",
          game.location() == "sea", game.location())

    print("\nfinal narration:\n%s" % taken["sail"]["narration"])
    print("\njournal at win (%d entries):" % len(game.journal))
    print("\n".join(game.journal.lines()))
    print("\nbodies at win:")
    for bid, b in sorted(game.bodies_reg.bodies.items()):
        print("  %s [%s] %d organs" % (bid, b.state, len(b.members)))
    print("\n%s (%d/%d)" % ("ALL CHECKS PASS" if all(checks) else "FAILURES PRESENT",
                            sum(checks), len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(demo() if "--demo" in sys.argv else repl())
