"""MORTAR-INSTRUCT-REACT — the driven form of a mortar-agent.

Instruction in -> reaction out. A multi-turn REPL on top of the fleet, now
running under CARRY-ANCHOR GOVERNANCE (validated in governance.py, applied
2026-12-08 so the quarantined git wall could rejoin the fleet as agent 13).

THE LAW this enforces (measured, not guessed):
  - THE CARRY IS TRUSTED SESSION STATE. It is never re-derived by scanning
    wall object_keywords — git's 686 objects carry generic-English keyword
    bags ("the", "is", "clean", "walk", "keep") and out-score every real
    mention (measured: a bare "walk it" scores 13 hits on git's "my first
    object walk"). The carry changes only via a SUCCESSFUL REACTION: the
    (object, domain) the answering wall itself proved under the V5 anchor.
  - CARRY TURNS PROBE THE CARRYING AGENT'S WALL FIRST, and only it. A carry
    turn is a line whose object slot is the carried object: a chained action
    ("and clean it too" — bound to the carry by definition), a bare action
    ("clean it"), or a pronoun action ("walk it"). The probe reconstructs
    "<object> <action>" with chain fillers AND stopwords stripped and tokens
    de-duplicated (duplicate query terms skew BM25 rank and coverage), gates
    on the V5 object-anchor + strict coverage >= 0.75, and allows the
    rank-floor hybrid branch ONLY on walls of <= BIG_WALL_PATCH_CAP patches
    (BM25 rank is corpus-scale-dependent; a floor calibrated on toy walls
    must not admit candidates on git's 3227-patch wall — measured: "git
    stash + and defrost it too" passes the naive hybrid, is rejected here).
    No passing candidate -> honest silence. A bystander wall never answers a
    carry turn: on the 13-agent plain lane "and pack it too" alone falls to
    git's "Pack heads and tags" — exactly the theft this closes.
  - FULL SENTENCES go to the plain fleet lane (fleet.ask_bm25), denoised:
    the ask's stopword tokens ("how", "do", "i", "the") are stripped before
    ranking, because bm25's OR-terms otherwise drag git's phrase-named
    objects ("how to separate topic branches") to top-1 and break the V5
    anchor — "how do I commit changes" ranked pylib raw and git denoised,
    where git's own "Record changes to the repository" patch is the true
    owner. Coverage math already ignored stopwords; this only cleans rank.

Known-bug re-verification after this integration (bench annotations live in
bench.py, read-only here — re-check them before editing anything):
  - c3 "walk it" — FIXED. The carry-theft fix (pronoun carry turns probe the
    carry wall, never re-scan keywords) routes it pets via "dog walk"; the
    bench's pylib-'walk' annotation is now stale.
  - c4 "and pack it too" — now answers campsite via the validated small-wall
    hybrid (campsite bm25("tent pack") -> cooler·pack, rank -2.26, cov 0.50,
    8-patch wall under the cap); the "no tent pack patch" annotation is
    stale. Semantics note: the patch that answers is the cooler's — the wall
    legitimately owns the domain, the patch is its nearest "pack" signpost.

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

# Filler words dropped when rebuilding a carry turn into "<object> <action>":
# pronouns and pure connectives, never content words.
FILLER = {"it", "that", "them", "this", "one", "so", "now", "then", "please", "and"}

# A line starting with one of these is a chained action on the carried object
# ("and clean it too", "also walk it"); the trailing "too" is filler as well.
CHAIN_PREFIXES = {"and", "also"}
CHAIN_FILLER = FILLER | {"too"}

# Pronouns whose object slot IS the carried object ("walk it", "sharpen it").
# A line ending in one is a carry turn even when it also carries a verb, so a
# bystander wall's keyword bag can never steal it (bench c3: pylib's os.walk
# keyword bag used to switch the carry off the dog before the wall was probed).
# The pronoun must sit in the OBJECT SLOT — the line's last two tokens. A
# subordinate-clause "it" ("pitch the tent before it gets dark") is mid-line
# and the line stays a full sentence.
CARRY_PRONOUNS = {"it", "that", "them", "this", "one"}

# Bare follow-ups: re-emit the carried object's wall menu instead of guessing.
# The line stays compact even over a big wall: pairs past the cap fold into a
# "+N more on the wall" tail instead of one endless line.
MENU_INPUTS = {"what else", "more", "and now"}
MENU_CAP = 12

# BM25 rank is corpus-scale-dependent: deeper negative ranks on bigger walls.
# The rank-floor hybrid (rank <= BM25_FLOOR AND cov >= 0.5) was calibrated on
# the toy fleet, so it is trusted only at or below this patch count. git
# (3227) and pylib (1419) sit above it; every toy wall (7-9 patches) below.
BIG_WALL_PATCH_CAP = 500

NO_OBJECT = "[react] What object should I look at?"
NO_WALL_MENU = "[react] No wall holds '{obj}' — nothing else to show yet."


def mentioned_object(fleet, text):
    """The wall object the line names, if any — or None for a bare action.

    Word-boundary match on seed object_keywords of length >= 3: stricter than
    the engine's raw-substring scorer, so filler words and bare actions
    ("clean it") never count as naming an object even when a dense wall owns
    the same words. Score is (keywords matched, longest keyword) so a specific
    name beats a passing word, and fleet order breaks exact ties.

    NOTE (carry-anchor governance): this is the NAIVE lane, kept as the
    read-only reference governance.py imports. The live loop no longer uses
    it to set the carry — keyword-bag scans are exactly how git's generic
    bags stole carries (measured 13 hits on "walk it") — so carry changes
    come only from successful reactions under the V5 gate.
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


def reconstruct(carried_object, text):
    """Rebuild a carry turn as '<carried_object> <action words>': chain
    prefixes stripped, chain fillers and engine stopwords dropped, tokens
    de-duplicated (duplicate query terms inflate BM25's term set and skew the
    coverage denominator — measured)."""
    bare = re.sub(r"[?.!,]+$", "", text.lower()).strip()
    words = bare.split()
    if words and words[0] in CHAIN_PREFIXES:
        words = words[1:]
    words = [w for w in words if w.lower().strip("?.!,") not in CHAIN_FILLER]
    words = [w for w in words if w not in mortar.STOPWORDS]
    toks = []
    for t in re.findall(r"[a-z0-9]+", f"{carried_object} {' '.join(words)}"):
        if t not in toks:
            toks.append(t)
    return " ".join(toks)


def denoise(text):
    """The plain-lane query for a full sentence: stopword tokens stripped so
    bm25's OR-terms rank on content ("how do I commit changes" -> "commit
    changes" — raw, the noise terms hand top-1 to git's phrase-named objects
    and pylib wins on a keyword-bag artifact; denoised, git's own commit patch
    passes the V5 anchor at coverage 1.0). Falls back to the raw text when
    nothing content-bearing remains."""
    words = re.findall(r"[a-z0-9']+", text.lower())
    kept = [w for w in words if w not in mortar.STOPWORDS and len(w) > 1]
    return " ".join(kept) if kept else text


def is_bare_action(text):
    """True when the line carries no content of its own beyond fillers —
    a bare/chained action that only the carried object can anchor."""
    bare = re.sub(r"[?.!,]+$", "", text.lower()).strip()
    words = bare.split()
    if words and words[0] in CHAIN_PREFIXES:
        words = words[1:]
    kept = [w for w in words if w.lower().strip("?.!,") not in CHAIN_FILLER]
    return not kept


def is_carry_turn(text):
    """True when the line's object slot is the carried object: a chained
    action ("and clean it too" — bound to the carry by definition), a bare
    action ("clean it"), or a pronoun action ("walk it", "sharpen it").
    Such a line never names a fresh object of its own, so it probes the
    carrying wall and no other."""
    bare = re.sub(r"[?.!,]+$", "", text.lower()).strip()
    words = bare.split()
    if words and words[0] in CHAIN_PREFIXES:
        return True
    if is_bare_action(text):
        return True
    tail = [w.lower().strip("?.!,") for w in words[-2:]]
    return any(w in CARRY_PRONOUNS for w in tail)


def carry_probe(agent, query):
    """One wall, one candidate: BM25 top-1 + V5 object anchor + coverage gate.

    Strict coverage (>= 0.75) always applies; the rank-floor hybrid branch is
    allowed only on small walls (see BIG_WALL_PATCH_CAP). Returns the
    (object, action, rank, cov) tuple or None."""
    r = mortar.bm25_search(agent.wall(), query)
    if not r:
        return None
    obj, act, rank, cov = r
    words = re.findall(r"[a-z0-9]+", query.lower())
    content = []
    for w in words:
        if len(w) > 2 and w not in mortar.STOPWORDS and w not in content:
            content.append(w)
    region = {k.lower() for k in agent.object_keywords.get(obj, []) if not (act and act in k.lower())}
    region.update(obj.lower().split())
    anchored = any({w, w.rstrip("s"), w[:4]} & region for w in content)
    small = len(agent.seed["patches"]) <= BIG_WALL_PATCH_CAP
    ok = anchored and (
        cov >= mortar.COVERAGE_GATE
        or (small and rank <= mortar.BM25_FLOOR and cov >= 0.5)
    )
    return r if ok else None


class React:
    """MORTAR-INSTRUCT-REACT loop under carry-anchor governance: instruction
    in, reaction out, the carried object is trusted session state."""

    def __init__(self, fleet):
        self.fleet = fleet
        self.turn = 0
        self.last_object = None
        self.last_domain = None  # the wall that earned the carry — the carrying agent
        # CHAIN MEMORY — per-session list of (turn, object, action) for every
        # successful wall reaction, in turn order. Most recent wins on lookup.
        self.chain = []

    def _carrying_agent(self):
        """The wall that answered for the carried object, or None."""
        if self.last_domain is None:
            return None
        for ag in self.fleet.agents:
            if ag.domain == self.last_domain:
                return ag
        return None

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

    def _remember(self, obj, act):
        """Record a successful reaction into chain memory. The (object, action)
        comes from the wall that answered — the probe tuple on a carry turn,
        the answering wall's own BM25 on the plain lane — never from guessing."""
        if obj is not None and act is not None:
            self.chain.append((self.turn, obj, act))

    def _claim_answer(self, resp, query):
        """Pull (domain, object, action) out of a plain-lane reply by re-running
        that one wall's BM25 on the same query — the wall proves which object
        it answered for, and that proof is what moves the carry."""
        m = re.match(r"^\[([^\]·]+)·bm25", resp)
        if not m:
            return None
        ag = next((a for a in self.fleet.agents if a.domain == m.group(1)), None)
        if ag is None:
            return None
        r = mortar.bm25_search(ag.wall(), query)
        if not r:
            return None
        return ag.domain, r[0], r[1]

    def _menu(self, obj):
        """The owning wall's (object, action) pairs, as one compact menu line."""
        ag = self._carrying_agent() or self._owning_agent(obj)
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

    def _carry_turn(self, text, chained):
        """Probe the carrying wall alone with the reconstructed query. A carry
        turn is object-bound to the carry — no bystander wall may take it, so
        a refused probe ends in honest silence, never a plain-lane fallback
        (on the 13-agent lane "and pack it too" alone would fall to git's
        "Pack heads and tags" — measured)."""
        carry_ag = self._carrying_agent()
        if carry_ag is None:  # carry from a wall no longer loaded — re-own it
            ag = self._owning_agent(self.last_object)
            if ag is None:
                return None
            carry_ag = ag
            self.last_domain = ag.domain
        query = reconstruct(self.last_object, text)
        r = carry_probe(carry_ag, query)
        if not r:
            return (
                f"[no wall·carry] '{self.last_object}' has no signposts for that — honest silence."
            )
        obj, act, rank, _cov = r
        self._remember(obj, act)
        resp = (
            f"[{carry_ag.domain}·bm25 {rank:.2f}] "
            + (mortar.stitch(carry_ag.wall(), obj, act) or "[empty patch]")
        )
        prior = self._last_action(self.last_object)
        if chained and prior is not None:
            # Chained action: the prior action on this object rides as context,
            # right after the wall tag: "[pets·bm25 ...] (after scoop) ...".
            end = resp.find("] ")
            if end != -1:
                resp = resp[:end + 2] + f"(after {prior}) " + resp[end + 2:]
        return resp

    def _reaction(self, text):
        """Route one instruction, updating carry state. Returns the reaction."""
        carry = self.last_object
        bare = re.sub(r"[?.!,]+$", "", text.lower()).strip()
        if carry is not None and bare in MENU_INPUTS:
            # Bare follow-up: re-emit the carried object's wall menu, no answer
            # invented, carry unchanged, nothing recorded into chain memory.
            return self._menu(carry)
        chained = bool(text.split()) and text.split()[0].lower().strip("?.!,") in CHAIN_PREFIXES
        if carry is not None and is_carry_turn(text):
            # Carry turn: the carried object's wall is probed first — and it is
            # the only wall asked. The carry cannot be stolen here by any
            # bystander's keyword bags, because no scan ever runs.
            return self._carry_turn(text, chained)
        if carry is None and is_carry_turn(text):
            # A bare/pronoun action with nothing carried: no object anchors it,
            # so no wall may take it — the honest ask-back.
            return NO_OBJECT
        # Full sentence: the plain fleet lane, denoised. git competes like any
        # wall under the V5 anchor — it wins only asks its own patches own.
        query = denoise(text)
        resp = self.fleet.ask_bm25(query)
        claim = self._claim_answer(resp, query)
        if claim is not None:
            # Successful reaction: the answering wall proved the ask names its
            # object, so THAT proof moves the carry. No keyword scan, ever.
            domain, obj, act = claim
            self.last_object, self.last_domain = obj, domain
            self._remember(obj, act)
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
