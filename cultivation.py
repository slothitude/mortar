"""MORTAR cultivation — the xianxia layer, on Mortar's own bones.

THE WORLD IS MORTAR: a cultivation wall seed (data/cultivation.seed.json)
built and read through the same wall machinery as every other mortar wall
(mortar.build_agent_wall + mortar.MortarAgent + mortar.stitch). The realms
are BODY states: organs discovered from meditation streams (organ_pool.py's
free-organ discovery — an organ is a cluster of qi-flow features that co-occur
above the cohesion floor, its identity its evidence signature) are bound into
bodies (bodies.py's BodyRegistry), and each realm ladder rung is a bigger
assembly: Qi Condensation = 2 organs, Foundation = 3, Core = 4 with the
contained-hole organ, Nascent = 5, Tribulation Transcendence = the full 6.

THE TRIBULATION IS THE COMMON-CAUSE DECOY TEST — the game's core mechanic IS
the research (Blade RPG: the genre's sin is narrators confirming unearned
breakthroughs; MORTAR does not have that sin to commit). At each realm
breakthrough the heavens present a false correlation: a technique and its
heavenly sign that OBSERVATIONALLY predict breakthroughs (the engine MEASURES
the lift from counts, as intervention.py does). The do-operator is the
heavenly law, literally: do(sign) is run against the natural rate, and a
binding whose measured effect sits under DO_MIN is a false channel — binding
it anyway is qi deviation; refusing what merely correlates lets the
breakthrough PROGRESS. The engine judges; the narrator only voices the
verdict, always with the measured numbers in the sentence.

DEATH IS HONEST: HP 0 or 3 qi deviations is true permadeath. The journal (the
ledger — bus.Signal shape, position-ordered, no clocks) records the whole
life; a new life seed is a new reincarnation with a freshly rolled spirit
root. Nothing is restored; the ledger is the afterlife.

Run:
  python cultivation.py            # the REPL
  python cultivation.py --demo     # self-test: a whole life, played to death
"""
import json
import os
import random
import re
import sys
import threading

import mortar        # the wall machinery: build, keyed reads, stitch, bm25
import bodies        # the bodies registry: realm bodies are real Bodies
import organ_pool    # free-organ discovery from unlabeled meditation streams
from ledger import Ledger  # position-ordered queries — the temporal law

HERE = os.path.dirname(os.path.abspath(__file__))
SEED_PATH = os.path.join(HERE, "data", "cultivation.seed.json")

GAME_DOMAIN = "cultivation"   # the journal's channel (bus.Signal shape, clock-free)
EARTH_VERBS = ("go", "take", "eat", "drink", "trade", "look", "bind", "refuse",
               "breakthrough", "meditate")       # the physical/cultivation lane
SKY_VERBS = ("talk", "ask", "study")           # the wall's abstract lane
FILLER = {"the", "a", "an", "at", "to", "with", "up", "on", "my", "some", "of",
          "out", "off", "in", "into", "over", "there", "through", "about",
          "for", "from", "your"}

VERB_WORDS = {
    "go": "go", "walk": "go", "enter": "go", "head": "go", "travel": "go",
    "climb": "go", "descend": "go", "return": "go",
    "take": "take", "get": "take", "grab": "take", "pick": "take",
    "harvest": "take",
    "eat": "eat", "chew": "eat", "swallow": "eat",
    "drink": "drink", "sip": "drink", "sup": "drink",
    "trade": "trade", "buy": "trade", "barter": "trade",
    "look": "look", "examine": "look", "inspect": "look", "read": "look",
    "talk": "talk", "speak": "talk", "ask": "ask",
    "study": "study", "learn": "study", "memorize": "study",
    "perform": "perform", "cast": "perform", "practice": "perform",
    "channel": "perform", "use": "perform",
    "bind": "bind", "gather": "bind",
    "refuse": "refuse", "reject": "refuse", "decline": "refuse",
    "breakthrough": "breakthrough", "break": "breakthrough",
    "attempt": "breakthrough", "condense": "breakthrough",
    "advance": "breakthrough", "ascend": "breakthrough", "face": "breakthrough",
    "meditate": "meditate", "sit": "meditate", "breathe": "meditate",
    "inventory": "inventory", "inv": "inventory",
    "ledger": "ledger", "journal": "ledger", "life": "ledger",
    "lives": "lives", "reincarnate": "lives",
    "body": "body", "bodies": "body",
    "help": "help", "quit": "quit", "exit": "quit",
}

# -- the heavenly law, as constants ------------------------------------------
DO_MIN = 0.20          # a binding must move its target at least this much
DECOY_DO_MIN = 0.10    # the storm's offer must clear this to be a real cause
M13_WINDOWS = 2        # a proposal must recur in this many distinct windows
ORGAN_SUPPORT_MIN = 8  # inherited from organ_pool.MIN_SUPPORT
DO_TICKS = 80          # the circulation probe: 80 forced, 80 natural breaths
DECOY_TICKS = 800      # the storm's ledger: 800 observed + 800 forced ticks
DEVIATION_DEATH = 3    # qi deviation three times is permadeath
STORM_WEAR = 10        # standing under a tribulation costs this much HP
MEDITATE_SATIETY = 8   # a sitting costs this much satiety
STARVE_HP = 5          # sitting on an empty stomach eats health instead
LEVELS = {2: 25, 3: 45}   # Qi Condensation sub-levels: pool depth required


# ---------------------------------------------------------------------------
class LifeSignal:
    """bus.Signal shape without the clock: (domain, obj, act, payload) + seq.
    Order is position in the journal — ledger.py's time law."""

    __slots__ = ("seq", "domain", "obj", "act", "payload")

    def __init__(self, seq, obj, act, payload=None):
        self.seq, self.obj, self.act = seq, obj, act
        self.domain = GAME_DOMAIN
        self.payload = dict(payload or {})

    def matches(self, pattern):
        return all(v is None or getattr(self, k) == v
                   for k, v in pattern.items())


class LifeLedger:
    """THE LEDGER IS THE LIFE: append-only, position-ordered, no clocks.
    ledger.py's Ledger is reused verbatim for the ordered queries."""

    def __init__(self):
        self.log = []
        self._ledger = Ledger(self.log)

    def append(self, obj, act, payload):
        sig = LifeSignal(len(self.log), obj, act, payload)
        self.log.append(sig)
        return sig

    def __len__(self):
        return len(self.log)

    def history(self, pattern=None):
        return self._ledger.history(pattern)

    def last(self, pattern=None):
        return self._ledger.last(pattern)

    def lines(self):
        return ["  #%d  %-13s %-12s -> %s" %
                (s.seq, s.act, s.obj, s.payload.get("result", "?"))
                for s in self.log]

    def assert_no_clocks(self):
        for s in self.log:
            if "ts" in s.payload or "time" in s.payload:
                raise ValueError("clock leaked into the life ledger")


# ---------------------------------------------------------------------------
class CultivationWorld:
    """One life: one wall, one organ pool, one bodies registry, one ledger."""

    TITLE = "CULTIVATION — the xianxia layer on Mortar's walls"
    INTRO = ("You wake in the cave abode: 0 qi, 100 health, one satiety bar "
             "between you and the heavens. Sit, read, bind — and when the "
             "storm offers you a sign, refuse what merely correlates.")

    def __init__(self, life_seed=1, life_number=1, seed_path=SEED_PATH):
        # the wall: the same build + keyed-read machinery as every other wall
        wall = os.path.splitext(seed_path)[0] + ".sqlite"
        if (not os.path.exists(wall)
                or os.path.getmtime(wall) < os.path.getmtime(seed_path)):
            mortar.build_agent_wall(seed_path)
        self.agent = mortar.MortarAgent(seed_path)
        with open(seed_path, encoding="utf-8") as f:
            self.seed = json.load(f)
        self.world = self.seed.get("world", {})
        self.seed_organs = self.seed["organs"]
        self.seed_techniques = {t["name"]: t for t in self.seed["techniques"]}
        self.realms = self.seed["realms"]
        self.decoys = self.seed["decoys"]
        self.pool = organ_pool.OrganPool()

        # the life: one seed per play — the spirit root is rolled, not chosen
        self.life_seed = life_seed
        self.life_number = life_number
        root = random.Random("spirit-root:%d" % life_seed)
        n_live = 4 + (life_seed % 3)          # a root runs 4 to 6 organs deep
        self.root = sorted(root.sample(range(len(self.seed_organs)), n_live))
        self.sits = 0
        self.organs = {}      # name -> {"signature", "windows", "do", "seed"}
        self.gathered = {}    # name -> signature (bound into the body-in-progress)
        self.learned = {}     # technique -> {"rank", "pos"}
        self.meditation_bonus = 0
        self.binding_method = False
        self.anchored = False
        self.qi_cap = 100
        self.qi = 0
        self.hp = 100
        self.satiety = 100
        self.stones = 5
        self.herbs = 0
        self.realm_idx = -1          # -1 = mortal, before the ladder
        self.level = 0
        self.tribulation = None      # {"decoy", "measure", "target_idx", "wear"}
        self.tribulations_faced = 0
        self.deviation = 0
        self.dead = None
        self.past_lives = []
        self.bodies_reg = bodies.BodyRegistry()
        self.journal = LifeLedger()
        self._lock = threading.Lock()   # the serve lane is threaded
        # noun tables: organs and decoys resolve first for bind/refuse; wall
        # nouns resolve longest-first on word boundaries (like mortar_game)
        nouns = []
        for obj, kws in self.agent.object_keywords.items():
            nouns.extend((k.lower(), obj) for k in set(list(kws) + [obj]))
        self._nouns = sorted(set(nouns), key=lambda p: len(p[0]), reverse=True)
        organ_nouns = []
        for o in self.seed_organs:
            words = o["name"].split()
            organ_nouns.append((o["name"].lower(), o["name"]))
            organ_nouns.append((words[-1].lower(), o["name"]))
        for d in self.decoys:
            organ_nouns.append((d["name"].lower(), d["name"]))
        self._organ_nouns = sorted(set(organ_nouns),
                                   key=lambda p: len(p[0]), reverse=True)

    # -- wall reads -----------------------------------------------------------
    def _stitch(self, obj, act):
        return mortar.stitch(self.agent.wall(), obj, act)

    def _cite(self, obj, act, query=None):
        prov = self.agent.provenance(obj, act)
        rank = ""
        if query:
            r = mortar.bm25_search(self.agent.wall(), query)
            if r and r[0] == obj and r[1] == act:
                rank = "·bm25 %.2f " % r[2]
        return "[%s ·%s%s· %s/%s] " % (self.agent.domain, rank,
                                       prov["source"], prov["confidence"], "")

    # -- derived state ---------------------------------------------------------
    def location(self):
        for s in reversed(self.journal.log):
            if s.act == "go" and s.payload.get("result") == "done":
                return s.obj
        return self.world.get("start", "cave abode")

    def realm_title(self):
        if self.realm_idx < 0:
            return "Mortal"
        return self.realms[self.realm_idx]["title"]

    def _visible(self, obj):
        here = self.location()
        return (obj == here
                or self.world.get("item_at", {}).get(obj) == here
                or obj in self.world.get("horizon", {}).get(here, []))

    def _meridians(self):
        return [n for n in self.gathered
                if self.organs[n]["seed"]["kind"] == "meridian"]

    def _state(self):
        return {"life": self.life_number, "seed": self.life_seed,
                "realm": self.realm_title(), "level": self.level or None,
                "qi": self.qi, "qi_cap": self.qi_cap, "hp": self.hp,
                "satiety": self.satiety, "stones": self.stones,
                "herbs": self.herbs, "deviation": self.deviation,
                "organs": sorted(self.gathered), "at": self.location()}

    # -- the loop -------------------------------------------------------------
    def handle(self, command):
        with self._lock:
            if self.dead:
                return {"narration": (
                            "You are dead — %s The ledger holds the whole "
                            "life (%d entries). A new seed is a new life; the "
                            "dead do not sit again."
                            % (self.dead, len(self.journal))),
                        "state": self._state(), "dead": True,
                        "realm": self.realm_title(),
                        "journal_entries": len(self.journal), "bodies": []}
            episode = len(self.journal) + 1
            verb, nouns, narration = self._dispatch(command.strip(), episode)
            self.journal.append(nouns.get("obj") or self.location(), verb, {
                "text": command.strip(), "nouns": nouns, "result": RESULT[0],
                "episode": episode, "qi": self.qi, "hp": self.hp})
            return {"narration": narration, "state": self._state(),
                    "dead": self.dead is not None,
                    "realm": self.realm_title(),
                    "journal_entries": len(self.journal),
                    "bodies": [b.to_dict() for b in self.bodies_reg.bodies.values()
                               if b.alive]}

    def _dispatch(self, text, episode):
        verb, nouns = self._parse(text)
        route = {
            "go": lambda: self._go(nouns), "look": lambda: self._look(nouns, text),
            "meditate": lambda: self._meditate(nouns),
            "study": lambda: self._study(nouns, text),
            "perform": lambda: self._perform(nouns),
            "bind": lambda: self._bind(nouns),
            "refuse": lambda: self._refuse(nouns),
            "breakthrough": lambda: self._breakthrough(nouns),
            "take": lambda: self._take(nouns), "eat": lambda: self._eat(nouns),
            "drink": lambda: self._drink(nouns), "trade": lambda: self._trade(nouns),
            "talk": lambda: self._talk(nouns, text), "ask": lambda: self._talk(nouns, text),
            "inventory": lambda: self._inventory(nouns),
            "body": lambda: self._body_cmd(nouns),
            "ledger": lambda: self._ledger_cmd(nouns),
            "lives": lambda: self._lives_cmd(nouns),
            "help": lambda: self._help(nouns),
        }.get(verb)
        if route is None:  # quit handled by the REPL, never dispatched
            RESULT[0] = "refused"
            return verb, nouns, ("That's not a verb these walls hold. "
                                 "(cultivation: %s — sky: %s)"
                                 % (", ".join(EARTH_VERBS), "study <method>, talk to X"))
        narration = route()
        if self.dead and RESULT[0] == "done":
            narration += "  [DEAD — %s]" % self.dead
        return verb, nouns, narration

    def _parse(self, text):
        low = " ".join(re.findall(r"[a-z'-]+", text.lower()))
        verb = None
        for tok in low.split():
            if tok in VERB_WORDS:
                verb = VERB_WORDS[tok]
                break
        rest = " ".join(w for w in low.split()
                        if w not in FILLER and w not in VERB_WORDS)
        nouns = {"obj": None, "target": None}
        if not rest:
            return verb, nouns
        sep = None
        if verb in ("talk", "ask") and " about " in low:
            sep = " about "
        parts = [p.strip() for p in (rest.split(sep, 1) if sep else [rest])]
        nouns["obj"] = self._resolve(parts[0], verb)
        if len(parts) > 1:
            nouns["target"] = self._resolve(parts[1], verb)
        return verb, nouns

    def _resolve(self, fragment, verb=None):
        if verb in ("bind", "refuse"):     # organs and decoys are off-wall nouns
            for keyword, obj in self._organ_nouns:
                if re.search(r"\b%s\b" % re.escape(keyword), fragment):
                    return obj
        for keyword, obj in self._nouns:
            if re.search(r"\b%s\b" % re.escape(keyword), fragment):
                return obj
        return None

    # -- meditation: free organs out of unlabeled qi-flow streams -------------
    def _meditate(self, n):
        here = self.location()
        mat = self.world.get("item_at", {}).get("meditation mat")
        if here != mat:
            RESULT[0] = "refused"
            return ("The streams of the body are read sitting down, on the %s "
                    "— it is at the %s." % ("meditation mat", mat))
        self.sits += 1
        window = "life%d-sit%d" % (self.life_number, self.sits)
        rng = random.Random("meditation:%d:%d" % (self.life_seed, self.sits))
        ticks = []
        for t in range(48):                     # 48 ticks; organ i on t%6==i
            events = []
            for i, o in enumerate(self.seed_organs):
                if i not in self.root or self.qi < o["gate_qi"]:
                    continue                    # the root hasn't reached there
                if t % 6 == i:
                    events.extend({"feature": f, "value": 1.0}
                                  for f in sorted(o["features"]))
            if t % 9 == 2:
                events.append({"feature": "shoulder_dull", "value": 1.0})
            if t % 9 in (2, 5):
                events.append({"feature": "jaw_tight", "value": 1.0})
            if rng.random() < 0.08:
                events.append({"feature": "knee_stiff", "value": 1.0})
            ticks.append({"episode": 0, "events": events})
        rep = self.pool.discover(ticks, window)
        found, self_edges = [], []
        for organ in rep.organs:
            match = next((o for o in self.seed_organs
                          if tuple(sorted(o["features"])) == organ.features), None)
            if match is None:
                continue
            rec = self.organs.setdefault(
                match["name"], {"seed": match, "windows": [], "do": None})
            if window not in rec["windows"]:
                rec["windows"].append(window)
            rec["signature"] = organ.organ_id
            rec["cohesion"] = organ.cohesion
            found.append(match["name"])
        # honest gain: qi rises by the practiced method's margin
        gain = 4 + self.meditation_bonus
        self.qi = min(self.qi + gain, self.qi_cap)
        starving = self.satiety <= 0
        self.satiety = max(0, self.satiety - MEDITATE_SATIETY)
        if starving:
            self.hp = max(0, self.hp - STARVE_HP)
            if self.hp <= 0:
                self._die("starved on the mat at journal #%d."
                          % len(self.journal))
        RESULT[0] = "done"
        cite = self._cite("meditation mat", "meditate",
                          "meditate on the mat")
        lines = [cite + self._stitch("meditation mat", "meditate")
                 + "  [window %s: %d ticks]" % (window, len(ticks))]
        for name in found:
            rec = self.organs[name]
            lines.append(
                "  ORGAN discovered: the %s (%s) — signature %s, cohesion "
                "%.2f over %d ticks, seen in %d window(s)%s."
                % (name, rec["seed"]["kind"], rec["signature"], rec["cohesion"],
                   ORGAN_SUPPORT_MIN, len(rec["windows"]),
                   "" if len(rec["windows"]) >= M13_WINDOWS
                   else " (M13 needs %d windows before it can bind)"
                   % M13_WINDOWS))
        if rep.refused:
            r = rep.refused[0]
            lines.append("  refused, with its own numbers: %s — cohesion %.3f "
                         "under the %.2f floor; kept unbound in the pool."
                         % ("+".join(r["features"]), r["cohesion"],
                            organ_pool.COHESION_MIN))
        if rep.unstructured:
            lines.append("  without structure, honestly: %s."
                         % ", ".join(rep.unstructured))
        lines.append("  qi %d/%d, satiety %d%s."
                     % (self.qi, self.qi_cap, self.satiety,
                        " — starving: -%d health" % STARVE_HP if starving else ""))
        return "\n".join(lines)

    # -- the do-operator on organs: forced circulation vs natural breath ------
    def _measure_organ_do(self, name):
        rec = self.organs[name]
        if rec["do"] is None:
            rng = random.Random("circulation:%d:%s" % (self.life_seed, name))
            base = 0.25
            gain = rec["seed"]["do_gain"]
            nat = sum(rng.random() < base for _ in range(DO_TICKS)) / DO_TICKS
            do = sum(rng.random() < base + gain for _ in range(DO_TICKS)) / DO_TICKS
            rec["do"] = {"p_do": do, "p_nat": nat, "effect": do - nat}
        return rec["do"]

    def _bind(self, n):
        # under the storm, bind is the temptation's yes
        if self.tribulation is not None:
            return self._bind_decoy(n)
        name = n["obj"]
        if name is None or name not in self.organs:
            RESULT[0] = "refused"
            known = ", ".join(sorted(self.organs)) or "none yet"
            return ("Bind what? Your meditation streams hold: %s. "
                    "(bind <organ> — the do-operator judges.)" % known)
        rec = self.organs[name]
        if name in self.gathered:
            RESULT[0] = "refused"
            return "The %s is already bound in the body-in-progress." % name
        if len(rec["windows"]) < M13_WINDOWS:
            RESULT[0] = "refused"
            return ("M13 refuses: the %s has been seen in %d window(s) — a "
                    "proposal must recur in %d before it can bind. Sit again."
                    % (name, len(rec["windows"]), M13_WINDOWS))
        m = self._measure_organ_do(name)
        if m["effect"] < DO_MIN:
            RESULT[0] = "refused"
            return ("The circulation do-test refuses the %s: do(circulate) %.2f "
                    "vs natural %.2f — effect %+.2f, under the %.2f the body "
                    "demands. It does not bind." % (name, m["p_do"], m["p_nat"],
                                                    m["effect"], DO_MIN))
        self.gathered[name] = rec["signature"]
        RESULT[0] = "done"
        return ("The %s binds: do(circulate) %.2f vs natural %.2f — effect "
                "%+.2f over the %.2f floor — and it has recurred in %d "
                "windows (%s). Body-in-progress: %d organ(s): %s."
                % (name, m["p_do"], m["p_nat"], m["effect"], DO_MIN,
                   len(rec["windows"]), ", ".join(rec["windows"]),
                   len(self.gathered), ", ".join(sorted(self.gathered))))

    # -- techniques: BM25-retrieved from the manual's wall --------------------
    def _study(self, n, text):
        place = self.world.get("study_place", "sect hall")
        if self.location() != place:
            RESULT[0] = "refused"
            return ("The methods are read at the %s — the manual is chained "
                    "to its lectern." % place)
        name = n["obj"]
        if name is None or name not in self.seed_techniques:
            RESULT[0] = "refused"
            return ("Study which method? The manual holds: %s."
                    % ", ".join(sorted(self.seed_techniques)))
        if name in self.learned:
            RESULT[0] = "refused"
            return ("The %s is already learned (journal #%d, bm25 %.2f)."
                    % (name, self.learned[name]["pos"], self.learned[name]["rank"]))
        r = mortar.bm25_search(self.agent.wall(),
                               "study %s qi cost effect precondition" % name)
        if not r or r[0] != name or r[1] != "study":
            RESULT[0] = "refused"
            return ("[%s·closed world] The manual's wall holds no study signs "
                    "for '%s'." % (self.agent.domain, name))
        self.learned[name] = {"rank": r[2], "pos": len(self.journal)}
        RESULT[0] = "done"
        tech = self.seed_techniques[name]
        return (self._cite("technique manual", "study", "study the manual")
                + self._stitch("technique manual", "study") + "\n  "
                + self._cite(name, "study", text)
                + self._stitch(name, "study")
                + "  [learned at journal #%d — bm25 %.2f, precondition: %s]"
                % (len(self.journal), r[2], self._precondition_text(tech)))

    def _precondition_text(self, tech):
        pre = tech["precondition"]
        if "min_meridians" in pre:
            return "%d+ meridian organs must exist" % pre["min_meridians"]
        if "min_organs" in pre:
            return "%d+ discovered organs" % pre["min_organs"]
        if "requires_organ" in pre:
            return "the %s discovered" % pre["requires_organ"]
        return "unconditioned"

    def _perform(self, n):
        name = n["obj"]
        if name is None or name not in self.seed_techniques:
            RESULT[0] = "refused"
            return ("Perform which method? Learned: %s."
                    % (", ".join(sorted(self.learned)) or "none"))
        if name not in self.learned:
            RESULT[0] = "refused"
            return ("You never studied the %s — the wall has its text but you "
                    "have not read it (study it at the manual, journal "
                    "position is the proof)." % name)
        tech = self.seed_techniques[name]
        pre, eff = tech["precondition"], tech["effect"]
        if ("meditation_qi" in eff
                and self.meditation_bonus >= eff["meditation_qi"]):
            RESULT[0] = "refused"
            return "The %s is already practiced — its +%d per sitting is yours." % (
                name, eff["meditation_qi"])
        if eff.get("binding_method") and self.binding_method:
            RESULT[0] = "refused"
            return "The %s is already performed — the binding method is yours." % name
        if eff.get("qi_cap") and self.qi_cap > 100:
            RESULT[0] = "refused"
            return "The dantian is already kindled (qi cap %d)." % self.qi_cap
        if eff.get("anchor") and self.anchored:
            RESULT[0] = "refused"
            return "The void anchor already stands."
        if "min_meridians" in pre and len(self._meridians()) < pre["min_meridians"]:
            RESULT[0] = "refused"
            return ("The %s refuses: its true precondition is %s — you hold "
                    "%d meridian organ(s) bound (%s)."
                    % (name, self._precondition_text(tech), len(self._meridians()),
                       ", ".join(sorted(self._meridians())) or "none"))
        if "min_organs" in pre and len(self.organs) < pre["min_organs"]:
            RESULT[0] = "refused"
            return ("The %s refuses: %s — you have discovered %d."
                    % (name, self._precondition_text(tech), len(self.organs)))
        if "requires_organ" in pre and pre["requires_organ"] not in self.organs:
            RESULT[0] = "refused"
            return ("The %s refuses: %s — your streams have never seen it."
                    % (name, self._precondition_text(tech)))
        if "requires_object" in pre and not self._visible(pre["requires_object"]):
            RESULT[0] = "refused"
            return ("The %s refuses: the %s must be within reach."
                    % (name, pre["requires_object"]))
        cost = tech["qi_cost"]
        if self.qi < cost:
            RESULT[0] = "refused"
            return ("The %s costs %d qi; you hold %d." % (name, cost, self.qi))
        self.qi -= cost
        RESULT[0] = "done"
        parts = ["The %s takes hold: %d qi spent (%d left)." % (name, cost, self.qi)]
        if "meditation_qi" in eff:
            self.meditation_bonus += eff["meditation_qi"]
            parts.append("each sitting now yields +%d qi"
                         % (4 + self.meditation_bonus))
        if eff.get("binding_method"):
            self.binding_method = True
            parts.append("the binding method is yours: realm bodies of three "
                         "organs or more can now be assembled")
        if "qi_cap" in eff:
            self.qi_cap += eff["qi_cap"]
            parts.append("qi cap %d" % self.qi_cap)
        if "health" in eff or "satiety" in eff:
            self.hp = min(100, self.hp + eff.get("health", 0))
            self.satiety = min(100, self.satiety + eff.get("satiety", 0))
            parts.append("health %d, satiety %d" % (self.hp, self.satiety))
        if "pill" in eff:
            if self.stones < 1:
                RESULT[0] = "refused"
                return ("The %s wants a stone to unmake; you hold %d."
                        % (name, self.stones))
            self.stones -= 1
            self.qi = min(self.qi + eff["pill"], self.qi_cap)
            parts.append("one stone unmade: qi %d/%d" % (self.qi, self.qi_cap))
        if eff.get("anchor"):
            self.anchored = True
            parts.append("anchored: tribulation strikes do half damage")
        return " ".join(parts) + "."

    # -- THE TRIBULATION: the common-cause decoy test -------------------------
    def _measure_decoy(self, decoy):
        """The engine measures; nothing here is asserted. Natural world: the
        census decade is the common cause of BOTH the sign and the omens.
        Do-world: the sign forced, the census running on untouched — if the
        sign were a cause, forcing it would move the omens. It doesn't."""
        rng = random.Random("decoy:%d:%s" % (self.life_seed, decoy["name"]))
        nat_omen = sign_n = sign_omen = 0
        for _ in range(DECOY_TICKS):
            c = rng.random() < decoy["p_census"]
            sign = ((rng.random() < decoy["p_sign_given_census"]) if c
                    else (rng.random() < decoy["p_sign_else"]))
            omen = ((rng.random() < decoy["p_omen_given_census"]) if c
                    else (rng.random() < decoy["p_omen_else"]))
            nat_omen += omen
            sign_n += sign
            sign_omen += (sign and omen)
        p_nat = nat_omen / DECOY_TICKS
        p_obs = sign_omen / sign_n if sign_n else 0.0
        # the interventional twin: an independent pass, same rates, the sign
        # forced every tick and so carrying no census information at all
        do_rng = random.Random("do-world:%d:%s" % (self.life_seed, decoy["name"]))
        do_omen = 0
        for _ in range(DECOY_TICKS):
            c = do_rng.random() < decoy["p_census"]
            omen = ((do_rng.random() < decoy["p_omen_given_census"]) if c
                    else (do_rng.random() < decoy["p_omen_else"]))
            do_omen += omen
        p_do = do_omen / DECOY_TICKS
        return {"p_obs": p_obs, "p_nat": p_nat, "p_do": p_do,
                "effect": p_do - p_nat, "lift": p_obs - p_nat}

    def _breakthrough(self, n):
        if self.tribulation is not None:
            RESULT[0] = "refused"
            return ("The storm is still asking its question — bind %s, or "
                    "refuse %s." % (self.tribulation["decoy"]["name"],
                                    self.tribulation["decoy"]["name"]))
        peak = self.world.get("breakthrough_place", "peak")
        sub = (self.realm_idx == 0 and 1 <= self.level < max(LEVELS))
        if self.realm_idx + 1 >= len(self.realms) and not sub:
            RESULT[0] = "refused"
            return ("The ladder ends here: %s is the top of it. There is no "
                    "next storm." % self.realm_title())
        # sub-level: within a realm the heavens do not come down
        if sub:
            need = LEVELS[self.level + 1]
            if self.qi < need:
                RESULT[0] = "refused"
                return ("Qi Condensation L%d wants a pool of %d qi; you hold "
                        "%d. Sit until the pool deepens."
                        % (self.level + 1, need, self.qi))
            self.level += 1
            RESULT[0] = "done"
            return ("No storm comes for a sub-level: within a realm the "
                    "ladder is yours. Qi Condensation L%d stands — pool %d "
                    "(need was %d), body-in-progress %d organ(s)."
                    % (self.level, self.qi, need, len(self.gathered)))
        if self.location() != peak:
            RESULT[0] = "refused"
            return ("Realm breakthroughs are attempted at the %s — the "
                    "heavens insist on witnesses." % peak)
        target = self.realms[self.realm_idx + 1]
        tidx = self.realm_idx + 1
        if len(self.gathered) < target["organs"]:
            RESULT[0] = "refused"
            return ("The %s is a body of %d organs; you have bound %d (%s). "
                    "The shape is not there yet."
                    % (target["title"], target["organs"], len(self.gathered),
                       ", ".join(sorted(self.gathered)) or "none"))
        if "requires_organ" in target and target["requires_organ"] not in self.gathered:
            RESULT[0] = "refused"
            return ("The %s requires the %s bound — the contained hole the "
                    "others hang from." % (target["title"], target["requires_organ"]))
        if "technique" in target and not self.binding_method:
            RESULT[0] = "refused"
            return ("The %s demands the %s performed — its true precondition "
                    "is the binding method itself."
                    % (target["title"], target["technique"]))
        if self.qi < target["entry_qi"]:
            RESULT[0] = "refused"
            return ("The %s drinks a pool of %d qi at the door; you hold %d."
                    % (target["title"], target["entry_qi"], self.qi))
        # the storm's pressure alone costs health
        wear = STORM_WEAR // 2 if self.anchored else STORM_WEAR
        self.hp = max(0, self.hp - wear)
        decoy = self.decoys[self.tribulations_faced % len(self.decoys)]
        m = self._measure_decoy(decoy)
        self.tribulation = {"decoy": decoy, "measure": m,
                            "target_idx": tidx, "wear": wear}
        if self.hp <= 0:
            self._die("the %s's pressure emptied your health before the "
                      "question was even asked (journal #%d)."
                      % (self.realm_title(), len(self.journal)))
            return ("The storm bears down (-%d health) — and there is "
                    "nothing left to ask. %s" % (wear, self.dead))
        RESULT[0] = "done"
        return "\n".join([
            self._cite("tribulation cloud", "breakthrough",
                       "breakthrough at the peak")
            + self._stitch("tribulation cloud", "breakthrough")
            + "  [storm wear -%d health, now %d]" % (wear, self.hp),
            "  THE OFFER: %s." % decoy["offer"],
            "  The storm presents its evidence honestly: in %d observed "
            "ticks, P(breakthrough | %s) = %.2f against a natural rate of "
            "%.2f — a lift of %+.2f that any observer would swear by."
            % (DECOY_TICKS, decoy["sign"], m["p_obs"], m["p_nat"], m["lift"]),
            "  The heavenly law answers with the do-operator: force the "
            "sign — do(%s) — and P(breakthrough) sits at %.2f. Effect %+.2f, "
            "under the %.2f that makes a cause. %s"
            % (decoy["sign"], m["p_do"], m["effect"], DECOY_DO_MIN,
               decoy["mechanism"]),
            "  bind %s, or refuse %s." % (decoy["name"], decoy["name"]),
        ])

    def _bind_decoy(self, n):
        decoy = self.tribulation["decoy"]
        m = self.tribulation["measure"]
        tidx = self.tribulation["target_idx"]
        if n["obj"] != decoy["name"]:
            RESULT[0] = "refused"
            return ("Bind what? The storm has offered exactly one thing: "
                    "the %s." % decoy["name"])
        self.tribulation = None
        if m["effect"] >= DECOY_DO_MIN:
            # the honest engine branch: a REAL cause binds and progresses
            body = self._realm_body(tidx, "do(sign) held: effect %+.2f"
                                    % m["effect"])
            RESULT[0] = "done"
            return ("The %s BINDS — the heavens were made to repeat it "
                    "(do-effect %+.2f over %.2f). %s"
                    % (decoy["name"], m["effect"], DECOY_DO_MIN, body))
        damage = decoy["backlash"] + 10 * tidx
        if self.anchored:
            damage //= 2
        self.deviation += 1
        self.hp = max(0, self.hp - damage)
        verdict = ("  THE HEAVENLY LAW REFUSES THE BINDING: do(%s) %.2f vs "
                   "natural %.2f — effect %+.2f, under the %.2f that makes a "
                   "cause. The %s is %s"
                   % (decoy["sign"], m["p_do"], m["p_nat"], m["effect"],
                      DECOY_DO_MIN, decoy["name"], decoy["mechanism"]))
        if self.hp <= 0:
            self._die("qi deviation: the %s's false channel burned %d health "
                      "you did not have (deviation %d of %d, journal #%d)."
                      % (decoy["name"], damage, self.deviation,
                         DEVIATION_DEATH, len(self.journal)))
            return (verdict + "\n  The storm strikes the false channel: "
                    "-%d health, deviation %d of %d. %s"
                    % (damage, self.deviation, DEVIATION_DEATH, self.dead))
        if self.deviation >= DEVIATION_DEATH:
            self._die("three qi deviations — the meridians are scars "
                      "(journal #%d)." % len(self.journal))
            return verdict + "\n  " + self.dead
        # survived: the storm re-presents its next temptation
        nxt = self.decoys[(self.decoys.index(decoy) + 1) % len(self.decoys)]
        m2 = self._measure_decoy(nxt)
        self.tribulation = {"decoy": nxt, "measure": m2,
                            "target_idx": tidx, "wear": 0}
        RESULT[0] = "done"
        return "\n".join([
            verdict + ".",
            "  The storm strikes the false channel: qi deviation %d of %d, "
            "-%d health (now %d). The %s burns away."
            % (self.deviation, DEVIATION_DEATH, damage, self.hp, decoy["name"]),
            "  THE STORM RE-PRESENTS: %s (P(given %s) = %.2f, do-effect "
            "%+.2f). bind %s, or refuse %s."
            % (nxt["offer"], nxt["sign"], m2["p_obs"], m2["effect"],
               nxt["name"], nxt["name"]),
        ])

    def _refuse(self, n):
        if self.tribulation is None:
            RESULT[0] = "refused"
            return ("Refuse what? There is no storm asking. (Refusal is a "
                    "tribulation verb: attempt a breakthrough at the peak.)")
        decoy = self.tribulation["decoy"]
        m = self.tribulation["measure"]
        tidx = self.tribulation["target_idx"]
        if n["obj"] != decoy["name"]:
            RESULT[0] = "refused"
            return ("The storm has offered exactly one thing to refuse: the "
                    "%s." % decoy["name"])
        self.tribulation = None
        body = self._realm_body(
            tidx, "the decoy refused: do-effect %+.2f under %.2f — a common "
            "cause, not a cause" % (m["effect"], DECOY_DO_MIN))
        self.tribulations_faced += 1
        RESULT[0] = "done"
        return "\n".join([
            self._cite("tribulation cloud", "refuse", "refuse the offer")
            + self._stitch("tribulation cloud", "refuse"),
            "  You refused what merely correlates: P(breakthrough | %s) was "
            "%.2f against %.2f natural — a lift of %+.2f that predicted "
            "nothing. do(%s) = %.2f. The sign is a common cause; the storm's "
            "arithmetic comes up empty; the %s."
            % (decoy["sign"], m["p_obs"], m["p_nat"], m["lift"],
               decoy["sign"], m["p_do"], decoy["mechanism"]),
            "  " + body,
        ])

    def _realm_body(self, tidx, verdict):
        """The breakthrough PROGRESSES: the realm body is born AND bound in
        bodies.py's registry — a real assembly of real organ signatures."""
        target = self.realms[tidx]
        self.qi -= target["entry_qi"]
        members = sorted(self.gathered[n] for n in self.gathered)
        pos = len(self.journal) + 1
        proposal = "proposal[%s]@journal#%d" % (target["key"], pos)
        validity = ["%s: %s (do(circulate) %.2f vs %.2f)"
                    % (n, self.organs[n]["signature"],
                       self._measure_organ_do(n)["p_do"],
                       self._measure_organ_do(n)["p_nat"])
                    for n in sorted(self.gathered)]
        validity.append("M13: every member recurred in %d+ windows"
                        % M13_WINDOWS)
        validity.append(verdict)
        body, _ = self.bodies_reg.birth(members, proposal, validity,
                                        "journal#%d" % pos)
        self.bodies_reg.bind(body, proposal,
                             "do-operator held: the %s stands"
                             % target["title"])
        self.realm_idx = tidx
        self.level = 1
        return ("breakthrough PROGRESSES: the %s stands — body %s, %d "
                "organ(s) (%s), %d qi drunk at the door (%d left), level 1."
                % (target["title"], body.body_id, len(members),
                   ", ".join(sorted(self.gathered)), target["entry_qi"],
                   self.qi))

    def _die(self, cause):
        self.dead = cause
        RESULT[0] = "death"
        self.journal.append("cultivator", "death", {
            "text": "permadeath", "result": cause, "episode": len(self.journal) + 1,
            "qi": self.qi, "hp": self.hp})

    # -- earth verbs -----------------------------------------------------------
    def _go(self, n):
        place = n["obj"]
        if place is None:
            RESULT[0] = "refused"
            return "Go where? The mountain has places; name one."
        place = self.world.get("aliases", {}).get(place, place)
        here = self.location()
        if place not in self.world.get("locations", {}):
            RESULT[0] = "refused"
            return "There is no way to '%s' on this mountain's walls." % place
        if place == here:
            RESULT[0] = "refused"
            return "You are already in the %s." % here
        if self.tribulation is not None:
            RESULT[0] = "refused"
            return ("The storm's question holds you to the stone: bind the "
                    "%s, or refuse it. The storm does not take "
                    "maybe-for-an-answer for one." % self.tribulation["decoy"]["name"])
        if place not in self.world["locations"].get(here, {}).get("exits", []):
            RESULT[0] = "refused"
            return ("You can't go to the %s from the %s — the %s admits: %s."
                    % (place, here, here,
                       ", ".join(self.world["locations"].get(here, {})
                                 .get("exits", ["nowhere"])) or "nowhere"))
        RESULT[0] = "done"
        return self._cite(place, "go", "go to the %s" % place) + self._stitch(place, "go")

    def _look(self, n, text):
        obj = n["obj"]
        if obj is None:
            RESULT[0] = "done"
            here = self.location()
            return (self._cite(here, "look", "look at the %s" % here)
                    + (self._stitch(here, "look")
                       or "[no wall] The wall for '%s' holds no look signs." % here)
                    + "\n  [%s — realm %s, qi %d/%d, hp %d, satiety %d]"
                    % (here, self.realm_title(), self.qi, self.qi_cap,
                       self.hp, self.satiety))
        if not self._visible(obj):
            RESULT[0] = "refused"
            return ("The %s isn't in sight from the %s — the walls won't "
                    "describe what isn't there." % (obj, self.location()))
        if (obj, "look") not in self.agent.pairs:
            RESULT[0] = "refused"
            return ("[%s·closed world] The wall for '%s' has no 'look' signs."
                    % (self.agent.domain, obj))
        RESULT[0] = "done"
        return self._cite(obj, "look", text) + self._stitch(obj, "look")

    def _talk(self, n, text):
        npc = n["obj"]
        if npc is None:
            RESULT[0] = "refused"
            return "Talk to whom?"
        if not self._visible(npc):
            RESULT[0] = "refused"
            return "The %s isn't here to talk to." % npc
        if (npc, "talk") not in self.agent.pairs:
            RESULT[0] = "refused"
            return ("[%s·closed world] The wall for '%s' has no 'talk' signs."
                    % (self.agent.domain, npc))
        RESULT[0] = "done"
        return self._cite(npc, "talk", text) + self._stitch(npc, "talk")

    def _take(self, n):
        item = n["obj"]
        if item not in (self.world.get("takeable") or []):
            RESULT[0] = "refused"
            return ("The %s is not the kind of thing this mountain lets you "
                    "pick up." % (item or "thing"))
        if not self._visible(item):
            RESULT[0] = "refused"
            return "The %s isn't here with you." % item
        RESULT[0] = "done"
        if item == "spirit herb":
            self.herbs += 1
            return (self._cite(item, "take", "take the %s" % item)
                    + self._stitch(item, "take") + "  [herbs %d]" % self.herbs)
        self.stones += 1
        return (self._cite(item, "take", "take the %s" % item)
                + self._stitch(item, "take") + "  [stones %d]" % self.stones)

    def _eat(self, n):
        if n["obj"] != "spirit herb" and n["obj"] != "herb":
            RESULT[0] = "refused"
            return "Eat what? (spirit herb — the thing the array grows.)"
        if self.herbs < 1:
            RESULT[0] = "refused"
            return ("You carry no spirit herbs — the garden grows them, the "
                    "rival sells them.")
        self.herbs -= 1
        self.satiety = min(100, self.satiety + 30)
        self.hp = min(100, self.hp + 10)
        RESULT[0] = "done"
        return ("The spirit herb goes down roots and all: satiety %d, health "
                "%d (herbs %d left)." % (self.satiety, self.hp, self.herbs))

    def _drink(self, n):
        if self.location() != "cave abode":
            RESULT[0] = "refused"
            return ("The spirit spring is at the cave abode — the mountain "
                    "does not pipe it to you.")
        self.qi = min(self.qi + 6, self.qi_cap)
        RESULT[0] = "done"
        return (self._cite("spirit spring", "drink", "drink from the spring")
                + self._stitch("spirit spring", "drink")
                + "  [qi %d/%d]" % (self.qi, self.qi_cap))

    def _trade(self, n):
        if self.location() != "village":
            RESULT[0] = "refused"
            return ("The trade happens at the rival's stall, in the village "
                    "at the mountain's foot.")
        if self.stones < 2:
            RESULT[0] = "refused"
            return ("The rival wants two stones for one herb; you hold %d."
                    % self.stones)
        self.stones -= 2
        self.herbs += 1
        RESULT[0] = "done"
        return (self._cite("rival cultivator", "trade", "trade with the rival")
                + self._stitch("rival cultivator", "trade")
                + "  [stones %d, herbs %d]" % (self.stones, self.herbs))

    # -- UI verbs (still journaled: every player action happened) --------------
    def _inventory(self, n):
        RESULT[0] = "done"
        s = self._state()
        return ("The ledger says: life %d (seed %d), %s%s — qi %d/%d, health "
                "%d, satiety %d, stones %d, herbs %d, deviations %d/%d. "
                "Organs bound: %s. Methods learned: %s. Sitting at the %s."
                % (s["life"], s["seed"], s["realm"],
                   " L%d" % s["level"] if s["level"] else "",
                   s["qi"], s["qi_cap"], s["hp"], s["satiety"], s["stones"],
                   s["herbs"], s["deviation"], DEVIATION_DEATH,
                   ", ".join(s["organs"]) or "none",
                   ", ".join(sorted(self.learned)) or "none",
                   s["at"]))

    def _body_cmd(self, n):
        RESULT[0] = "done"
        if not self.bodies_reg.bodies:
            return ("No realm bodies yet — the organs are loose in the "
                    "streams; breakthrough assembles them.")
        lines = []
        for bid, b in sorted(self.bodies_reg.bodies.items()):
            lines.append("  %s  [%s]  %d organs" % (bid, b.state, len(b.members)))
        return ("Bodies — every realm assembly, on the structure channel:\n"
                + "\n".join(lines))

    def _ledger_cmd(self, n):
        RESULT[0] = "done"
        return ("The ledger — this life, position-ordered, no clocks:\n"
                + "\n".join(self.journal.lines()))

    def _lives_cmd(self, n):
        RESULT[0] = "done"
        if not self.past_lives:
            return ("One life so far: life %d, seed %d, %s. The wheel has "
                    "not turned for you yet." % (self.life_number,
                                                 self.life_seed,
                                                 self.realm_title()))
        lines = ["  life %d (seed %d): reached %s — %s"
                 % (p["life_number"], p["life_seed"], p["realm"], p["cause"])
                 for p in self.past_lives]
        return ("The wheel's record — reincarnation is a new seed, not a "
                "restore:\n" + "\n".join(lines))

    def _help(self, n):
        RESULT[0] = "done"
        return "\n".join([
            "CULTIVATION verbs: meditate (on the mat), study <method> (at the",
            "  manual), perform <method>, bind <organ>, go <place>, look,",
            "  take <thing>, eat spirit herb, drink, trade (at the rival),",
            "  talk to <someone>, breakthrough (at the peak), inventory,",
            "  body, ledger, lives, quit.",
            "THE LAW: organs come from meditation streams (organ_pool);",
            "  bindings pass the do-operator and M13 recurrence; every realm",
            "  breakthrough faces a storm that offers a sign which predicts",
            "  but does not cause — the do-operator is the heavenly law.",
            "DEATH: health 0 or 3 qi deviations. The ledger keeps the life;",
            "  a new seed is a new reincarnation.",
        ])

    # -- reincarnation ---------------------------------------------------------
    def reincarnate(self, new_seed):
        """True permadeath: nothing is restored. A new seed is a new life with
        a freshly rolled root; the dead life's ledger is archived whole."""
        record = {"life_number": self.life_number, "life_seed": self.life_seed,
                  "realm": self.realm_title(),
                  "cause": self.dead or "still living",
                  "entries": len(self.journal),
                  "bodies": len(self.bodies_reg.bodies)}
        child = CultivationWorld(life_seed=new_seed,
                                 life_number=self.life_number + 1)
        child.past_lives = self.past_lives + [record]
        return child


RESULT = ["refused"]  # the dispatch's honest verdict for the current command


# ---------------------------------------------------------------------------
def repl():
    name = (sys.argv[sys.argv.index("--world") + 1] if "--world" in sys.argv
            else "cultivation")
    game = CultivationWorld(life_seed=int(name) if name.isdigit() else 1)
    print("=" * 64)
    print(game.TITLE)
    print("=" * 64)
    print(game.INTRO)
    print("Type help for verbs; look to see where you sit.")
    while True:
        try:
            line = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n[the ledger keeps what happened]")
            return 0
        if not line:
            continue
        if line.lower() in ("quit", "exit"):
            print("You close your eyes mid-breath. The ledger stands.")
            return 0
        print(game.handle(line)["narration"])


DEMO = [
    "look",
    "meditate",                       # window 1: 2 organs discovered
    "meditate",                       # window 2: recurrence (M13)
    "drink",
    "go sect hall",
    "study cloud breathing method",   # BM25-cited from the manual's wall
    "perform cloud breathing method",
    "talk to sect elder",             # the law, foreshadowed by the wall
    "go garden",
    "take spirit herb",
    "eat spirit herb",
    "go village",
    "trade",
    "go sect hall",
    "go cave abode",
    "meditate",                       # window 3: the qi-12 organs join
    "meditate",                       # window 4: they recur
    "bind hand meridian",             # the do-operator judges: effect +0.xx
    "bind spine meridian",
    "go peak",
    "breakthrough",                   # TRIBULATION 1: the offer
    "refuse blood ember sutra",       # REFUSAL: do-effect under the law
    "go cave abode",
    "meditate",
    "meditate",
    "breakthrough",                   # Qi Condensation L2 (no storm sub-level)
    "meditate",
    "meditate",
    "breakthrough",                   # Qi Condensation L3
    "bind heart meridian",            # the third organ: a 3-organ shape
    "go sect hall",
    "study nine breath chain",
    "perform nine breath chain",
    "go cave abode",
    "meditate",
    "drink",
    "go peak",
    "breakthrough",                   # TRIBULATION 2: the second decoy
    "bind heaven-stealing palm",      # THE FALSE BIND: qi deviation, death
]


def demo():
    """Self-test: one whole life, played to its honest death. The refusal
    moment and the death are the proofs; the ledger is the afterlife."""
    world = CultivationWorld(life_seed=DEMO_SEED)
    seen = {}
    print("=== MORTAR CULTIVATION — self-test: one life, played to death ===")
    print("spirit root (rolled from seed %d): organs %s\n"
          % (world.life_seed,
             ", ".join(world.seed_organs[i]["name"] for i in world.root)))
    for cmd in DEMO:
        o = world.handle(cmd)
        seen.setdefault(cmd, []).append(o)
        print("> %s" % cmd)
        print(o["narration"])
        print()
        if o["dead"]:
            print("[the life ends here — %d of %d commands were played]"
                  % (sum(len(v) for v in seen.values()), len(DEMO)))
            break

    checks = []

    def check(label, cond, detail=""):
        checks.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", label,
                               (" - " + detail) if detail else ""))

    print("=== the proofs ===")
    def nav(cmd, i=-1):
        return seen.get(cmd, [{}])[i]["narration"]
    w1 = nav("meditate", 0)
    check("meditation discovers exactly the two qi-0 organs (window 1)",
          "hand meridian" in w1 and "spine meridian" in w1
          and "eye acupoint" not in w1 and "ORGAN discovered" in w1,
          w1.splitlines()[0][:70])
    check("a failed cohesion candidate is refused with its own numbers",
          "refused, with its own numbers" in w1 and "cohesion" in w1)
    study = nav("study cloud breathing method")
    check("the technique is BM25-retrieved from the manual's wall, cited",
          "bm25" in study.lower() and "cloud breathing method" in study.lower()
          and "precondition" in study.lower())
    bind1 = nav("bind hand meridian")
    m = world._measure_organ_do("hand meridian")
    check("the organ binding is do-operator judged (effect over %.2f)" % DO_MIN,
          "do(circulate)" in bind1 and m["effect"] >= DO_MIN,
          "effect %+.2f" % m["effect"])
    check("M13 recurrence gates the binding (windows cited)",
          "recurred in" in bind1 and "windows" in bind1)
    offer = nav("breakthrough", 0)
    d1 = world._measure_decoy(world.decoys[0])
    check("the tribulation presents a decoy whose observational lift is real",
          "THE OFFER" in offer and d1["lift"] > 0.20,
          "lift %+.2f (P %.2f vs %.2f)" % (d1["lift"], d1["p_obs"], d1["p_nat"]))
    refuse = nav("refuse blood ember sutra")
    check("the REFUSAL is do-operator judged: common cause, effect under law",
          "common cause" in refuse and abs(d1["effect"]) < DECOY_DO_MIN,
          "do-effect %+.2f < %.2f" % (d1["effect"], DECOY_DO_MIN))
    check("refusal lets the breakthrough PROGRESS: Qi Condensation stands",
          seen["refuse blood ember sutra"][0]["realm"] == "Qi Condensation"
          and "PROGRESSES" in refuse and "body body:" in refuse)
    qc_body = [b for b in world.bodies_reg.bodies.values() if b.alive]
    check("the realm body is a real Body in bodies.py (confirmed, 2 organs)",
          len(qc_body) >= 1 and qc_body[0].state == "confirmed"
          and len(qc_body[0].members) == 2, qc_body[0].body_id)
    check("sub-level condense is storm-free (L2 reached inside the realm)",
          any("No storm comes" in o["narration"]
              for o in seen.get("breakthrough", [])) and world.level >= 2,
          "level %d" % world.level)
    offer2 = nav("breakthrough")
    check("the SECOND tribulation offers the next decoy with measured numbers",
          "heaven-stealing palm" in offer2 or "twin lotus" in offer2)
    death = seen.get("bind heaven-stealing palm", [{}])[-1]
    d2 = world._measure_decoy(world.decoys[1])
    check("the FALSE BIND is refused by the heavenly law and strikes deviation",
          "REFUSES THE BINDING" in death.get("narration", "") and death.get("dead")
          and world.deviation >= 1,
          "do-effect %+.2f" % d2["effect"])
    check("permadeath is honest: HP 0 or deviation, cause in the ledger",
          world.dead is not None and "qi deviation" in world.dead,
          world.dead or "")
    check("the dead cannot sit again",
          "dead do not sit again" in world.handle("meditate")["narration"])
    world.journal.assert_no_clocks()
    check("the ledger is position-ordered and clock-free (the time law)",
          all(s.seq == i for i, s in enumerate(world.journal.log)),
          "%d entries" % len(world.journal))
    next_w = world.reincarnate(DEMO_SEED + 1)
    check("reincarnation: a new seed is a new life, nothing restored",
          next_w.life_number == 2 and len(next_w.journal) == 0
          and next_w.qi == 0 and next_w.realm_idx == -1
          and len(next_w.past_lives) == 1)
    check("the archived life's ledger is the whole record",
          next_w.past_lives[0]["entries"] == len(world.journal)
          and "qi deviation" in next_w.past_lives[0]["cause"])

    print("\n=== THE LEDGER OF THE DEAD LIFE (whole life, position-ordered) ===")
    print("\n".join(world.journal.lines()))
    print("\nbodies the life built:")
    for bid, b in sorted(world.bodies_reg.bodies.items()):
        print("  %s [%s] %d organs — %s" % (bid, b.state, len(b.members),
                                            "; ".join(b.validity_conditions[:2])))
    print("\nfinal state: %s" % json.dumps(world._state(), sort_keys=True))
    print("\n%s (%d/%d)" % ("ALL CHECKS PASS" if all(checks) else "FAILURES PRESENT",
                            sum(checks), len(checks)))
    return 0 if all(checks) else 1


# the demo's life seed: chosen once, fixed forever — a root that reaches the
# first four organs, so the demo life can honestly die at Foundation's storm
DEMO_SEED = 4


if __name__ == "__main__":
    if "--demo" in sys.argv:
        raise SystemExit(demo())
    raise SystemExit(repl())
