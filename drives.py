"""MORTAR drives — the two motivational drives, legally separated from truth.

THE DRIVES (WORLD_MODEL.md, "The drives and the fixation law"; owner pattern
"ThoughtFormCloud", 12-08): Mortar has two motivational drives. Both
PRIORITIZE behavior (what to ask, what to grow, what to project); NEITHER
validates anything. Every drives.py output is labeled DRIVE (never
OBSERVATION / fact).

  HUNGER — the appetite (appetite.py, M9): refusal clusters, ledger events,
    traversal pressure. Missing walls demand building. drives.py WRAPS it:
    hunger() returns the appetite's current pressure (pending candidates,
    work orders) — delegating to appetite.Appetite, never duplicating it,
    and never writing the appetite's work-order ledger (drives prioritize;
    they never act — the M11 governor and a human fire work orders).

  FIXATION — NEW: recurring attention on ANSWERED topics. The opposite
    signal of hunger — not "what does Mortar fail at" but "what keeps
    occupying it". feed_fixation() rides every answered ask and clusters by
    shared content word under the same 3-hit window law as the appetite's
    refusal clusters (threshold 3, positional window, distinct asks count);
    fixation() returns the densest current fixation (topic + count + the
    wall that serves it) — a drive that PRIORITIZES: this topic keeps being
    asked; maybe it deserves a dedicated wall, deeper mining, or a focused
    projection.

THE FIXATION LAW (foundational): DENSITY IS NOT TRUTH. Attention and
evidence are different currencies. The cloud pattern (density accumulation
-> threshold -> autonomous heartbeat -> self-feeding at higher intensity)
is real and dangerous. A fixation may PROPOSE (build a dedicated wall, run
a focused projection) but never ASSERT; the fixation cloud's own
speculations stay labeled SPECULATION forever unless evidence promotes them
— the admission law or the do-operator, NEVER density.

THE ATTRACTOR'S ANTIDOTE is the Neurion's confound discrimination — a
fixation must survive forced variation, a question self-feeding never asks.
Drives prioritize; evidence validates. Mortar keeps both, legally separated.

Feeds (the lane's wiring, exactly as serve.py already feeds refusals):
  refusal (honest silence) -> drives.feed_refusal(words, source)  [hunger]
  answered ask             -> drives.feed_fixation(words, source) [fixation]
Ask text becomes content words through audit's extraction law — the exact
CognitiveLedger._content_words serve.py calls. serve.py's GET /tense log
lines carry the ask text (q='...'); ingest_log_line() eats those, the
neurion_feed pattern.

Persistence: the fixation window round-trips through data/drives_state.json
— load on init, atomic save (temp + os.replace) on every feed, the
neurion_feed pattern. The appetite's own refusal window stays in-memory
inside Appetite; only the fixation window survives restarts.

DETERMINISTIC: no RNG anywhere, no clocks — the fixation window is
POSITIONAL (the last N feeds in feed order, the appetite's window law);
the serving-wall scan is a fixed loop over the fleet; the demo batch is a
fixed list in fixed order.

Run:  python drives.py
"""
import ast
import json
import os
import re

import appetite
from audit import CognitiveLedger

FIXATION_THRESHOLD = 3   # >=3 answered asks sharing a content word: a dense region
FIXATION_WINDOW = 12     # positional: the last N fixation feeds in feed order
REPORT_TOPICS = 5        # the report carries the strongest N topics

DRIVE = "DRIVE"          # the label every drives.py output carries
SPECULATION = "SPECULATION"
PROMOTION_LAW = ("SPECULATION until the admission law or the do-operator "
                 "promotes it - never density")
LAW = "density is not truth; drives prioritize, evidence validates"

_HERE = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(_HERE, "data", "drives_state.json")

# serve.py's ask-carrying log line: GET /tense q='<text>' -> 200 ... (the
# same law neurion_feed.LOG_Q_RE eats; the field is repr'd by serve.py)
LOG_Q_RE = re.compile(r"^GET /tense q=(.*?) -> 200 ")


class Drives:
    """Mortar's two drives on one object: hunger delegates to the appetite,
    fixation tracks recurring attention. Every read is labeled DRIVE."""

    def __init__(self, app=None, state_path=STATE_PATH,
                 threshold=FIXATION_THRESHOLD, window=FIXATION_WINDOW):
        self.app = app if app is not None else appetite.Appetite()
        self.state_path = state_path
        self.threshold = threshold
        self.window = window
        self.fixations = []   # (content words, source), feed order = the time
        self.loaded = self._load()

    # -- feeds: the lane's wiring, exactly as serve.py already feeds refusals
    def feed_refusal(self, content_words, source):
        """An honest silence -> the appetite (trigger 1). Pure delegation:
        the hunger drive IS appetite.py; drives.py wraps it, never copies it."""
        return self.app.feed_refusal(content_words, source)

    def feed_fixation(self, content_words, source):
        """One ANSWERED ask -> the fixation window. The refusal feed's shape:
        content words, deduplicated inside one ask (hits are asks containing
        a word, not repeats). Positional window — no clocks. Saves atomically."""
        words = tuple(dict.fromkeys(str(w).lower() for w in content_words if w))
        if not words:
            return
        self.fixations.append((words, str(source)))
        del self.fixations[:-self.window]
        self.save()

    def ingest_ask(self, text, source="serve"):
        """One answered ask TEXT -> content words through audit's extraction
        law (the exact CognitiveLedger._content_words serve.py calls) -> the
        fixation window. Returns the words fed, or None."""
        words = CognitiveLedger._content_words(text)
        if not words:
            return None
        self.feed_fixation(words, source)
        return words

    def ingest_log_line(self, line):
        """Eat one serve.py request line; the ask rides on GET /tense lines
        (POST /ask logs the domain only). The neurion_feed pattern. Returns
        the words fed, or None when the line carries no ask."""
        m = LOG_Q_RE.match(line.strip())
        if not m:
            return None
        try:
            q = ast.literal_eval(m.group(1))  # the field is repr'd by serve.py
        except (ValueError, SyntaxError):
            return None
        return self.ingest_ask(q) if isinstance(q, str) and q.strip() else None

    # -- the fixation drive --------------------------------------------------
    def _counts(self):
        """Hits per content word: how many DISTINCT asks in the window
        contain it (the refusal-feed law: hits are asks, not repeats)."""
        counts = {}
        for words, _src in self.fixations:
            for w in set(words):
                counts[w] = counts.get(w, 0) + 1
        return counts

    def _ranked(self):
        """Every topic in the window, strongest first (hits, then name)."""
        return sorted(self._counts().items(), key=lambda kv: (-kv[1], kv[0]))

    def _serving_walls(self, topic):
        """The walls that serve a topic: every wall whose object region names
        it — the V5 object-anchor law (object words + object_keywords, the
        same {w, w.rstrip('s'), w[:4]} forms ask_bm25 anchors with), one
        entry per wall, domains sorted. The first is the serving wall. Empty
        = no wall serves it yet — the fixation may PROPOSE building one, it
        never asserts one exists."""
        forms = {topic, topic.rstrip("s"), topic[:4]}
        serving = []
        for ag in sorted(self.app.fleet.agents, key=lambda a: a.domain):
            for obj, kws in ag.object_keywords.items():
                region = {k.lower() for k in kws}
                region.update(obj.lower().split())
                if forms & region:
                    serving.append(ag.domain)
                    break   # a wall serves the topic once, whatever its size
        return serving

    def fixation(self):
        """The densest current fixation: topic + count + the wall that serves
        it. DRIVE, never OBSERVATION: a confirmed fixation PROPOSES (deeper
        mining, a focused projection, a dedicated wall when no wall serves
        it) and never ASSERTS. Under threshold = noted, not a fixation yet —
        the appetite's noted-not-built law, from the other side."""
        ranked = self._ranked()
        if not ranked:
            return {"label": DRIVE, "topic": None, "count": 0,
                    "threshold": self.threshold, "confirmed": False,
                    "wall": None, "walls": [], "proposals": [],
                    "evidence_state": SPECULATION,
                    "promotion": PROMOTION_LAW}
        topic, hits = ranked[0]
        walls = self._serving_walls(topic)
        confirmed = hits >= self.threshold
        if not confirmed:
            proposals = []
        elif walls:
            proposals = [f"deeper mining of wall '{walls[0]}'",
                         f"a focused projection on '{topic}'"]
        else:
            proposals = [f"build a dedicated wall for '{topic}'"]
        return {"label": DRIVE, "topic": topic, "count": hits,
                "threshold": self.threshold, "confirmed": confirmed,
                "wall": walls[0] if walls else None, "walls": walls,
                "proposals": proposals, "evidence_state": SPECULATION,
                "promotion": PROMOTION_LAW}

    # -- the hunger drive ----------------------------------------------------
    def hunger(self):
        """The appetite's current pressure, delegated not duplicated: pending
        candidates under threshold, thin traversal nodes, and the work orders
        the appetite's own thresholds emit. emit(path=None) computes without
        writing the appetite's JSONL ledger — drives prioritize, they never
        act. Confirmed candidates drain from the pending pool (the appetite's
        own law): a built candidate is never re-emitted."""
        return {"label": DRIVE,
                "pending": self.app.status(),
                "thin": self.app.thin_status(),
                "pending_refusals": len(self.app.refusals),
                "work_orders": self.app.emit(path=None),
                "note": ("orders computed fresh per call (path=None); "
                         "confirmed candidates drain - a built candidate is "
                         "never re-emitted")}

    # -- the report ----------------------------------------------------------
    def report(self):
        """The drives report: hunger + fixation + the law. Every section is
        labeled DRIVE; density never promotes anything."""
        topics = []
        for w, c in self._ranked()[:REPORT_TOPICS]:
            walls = self._serving_walls(w)
            topics.append({"topic": w, "count": c,
                           "confirmed": c >= self.threshold,
                           "wall": walls[0] if walls else None,
                           "walls": walls})
        return {"hunger": self.hunger(),
                "fixation": {"label": DRIVE, "feeds": len(self.fixations),
                             "window": self.window,
                             "threshold": self.threshold,
                             "topics": topics, "densest": self.fixation()},
                "law": LAW}

    # -- persistence (the neurion_feed pattern) ------------------------------
    def _load(self):
        """Load the fixation window from the state file. Corrupt file ->
        fresh (honest: we never pretend to have eaten data we cannot read).
        The window law holds on load too."""
        if not os.path.exists(self.state_path):
            return False
        try:
            with open(self.state_path, "r", encoding="utf-8") as f:
                d = json.load(f)
            self.window = int(d.get("window", self.window))
            self.fixations = [(tuple(words), str(src))
                              for words, src in d["feeds"]]
            del self.fixations[:-self.window]
            return True
        except (ValueError, KeyError, TypeError, OSError) as e:
            print(f"[drives] state unreadable ({e}) - starting fresh")
            return False

    def save(self):
        """Atomic persist: temp file + os.replace, feed order preserved.
        Only the fixation window round-trips; the appetite's refusal window
        stays in-memory inside Appetite."""
        os.makedirs(os.path.dirname(self.state_path), exist_ok=True)
        d = {"version": 1, "window": self.window,
             "feeds": [[list(words), src] for words, src in self.fixations]}
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1, sort_keys=True)
        os.replace(tmp, self.state_path)  # atomic on POSIX and Windows
        return len(self.fixations)


# ---------------------------------------------------------------------------
# Demo batch: fixation feeds first (3 answered drone-battery asks + 2
# telescope), then a hunger work order from a refusal cluster, then the
# report with the law line. DETERMINISTIC: fixed lists, fixed order, no RNG.
# ---------------------------------------------------------------------------
DEMO_REFUSALS = [
    (["kayak", "hull", "scratch"], "chat"),
    (["kayak", "paddle", "lease"], "chat"),
    (["kayak", "cart", "wheel"], "workshop"),
    (["moon", "phase", "tonight"], "chat"),
]
DEMO_LOG_LINE = ("GET /tense q='the fish tank water is cloudy' -> 200 "
                 "tense=present via=walls (0.001s)")


def main():
    print("=== MORTAR drives - the two motivational drives, legally "
          "separated from truth ===\n")
    print(f"law: {LAW}")

    # a fresh state file per run - the demo run IS the deterministic history
    if os.path.exists(STATE_PATH):
        os.remove(STATE_PATH)
    ledger_before = 0
    if os.path.exists(appetite.WORK_ORDER_PATH):
        with open(appetite.WORK_ORDER_PATH, encoding="utf-8") as f:
            ledger_before = len(f.read().splitlines())

    dv = Drives()
    print(f"[fleet] {dv.app.fleet.size()} walls loaded (hunger reads the "
          f"same fleet as the appetite)")
    print(f"[state] fresh fixation window: {STATE_PATH}\n")

    print("--- the FIXATION drive: recurring attention on ANSWERED asks ---")
    ANSWERED = [
        ("my drone battery pack will not charge", "chat"),
        ("the drone battery is swollen", "chat"),
        ("the drone charger specs are mismatched", "workshop"),
        ("the telescope lens needs cleaning", "chat"),
        ("the telescope mount wobbles on the tripod", "chat"),
    ]
    for text, src in ANSWERED:
        words = dv.ingest_ask(text, src) or []
        print(f"  answered[{src}] {text!r}")
        print(f"      -> words: {' '.join(words)} "
              f"(audit's extraction law, as serve.py feeds)")

    fx = dv.fixation()
    print(f"\n[fixation] densest: '{fx['topic']}' x{fx['count']} "
          f"(threshold {fx['threshold']}, "
          + ("confirmed - a dense region" if fx["confirmed"]
             else "noted, not a fixation yet") + ")")
    print("[fixation] wall that serves it: "
          + (", ".join(fx["walls"]) if fx["walls"]
             else "NONE - no wall serves it yet"))
    for p in fx["proposals"]:
        print(f"  PROPOSAL (DRIVE, never an assertion): {p}")
    print(f"[fixation] evidence state: {fx['evidence_state']} - "
          f"{fx['promotion']}")
    noted = ", ".join(f"{w} x{c}" for w, c in dv._ranked()
                      if c < dv.threshold)
    print(f"[fixation] noted under threshold: {noted or '(none)'}")

    print("\n[lane] one more answered ask arrives as a serve.py log line:")
    print(f"  {DEMO_LOG_LINE}")
    fed = dv.ingest_log_line(DEMO_LOG_LINE) or []
    print(f"  -> fed to fixation: {' '.join(fed)}")

    print("\n--- the HUNGER drive: refusal pressure (delegates to "
          "appetite.py) ---")
    for words, src in DEMO_REFUSALS:
        dv.feed_refusal(words, src)
        print(f"  refusal[{src}] noted, not built: {' '.join(words)}")
    h = dv.hunger()
    print(f"\n[hunger] {len(h['work_orders'])} work order(s) (computed with "
          f"path=None - the drives layer never writes the appetite's ledger):")
    fired = h["work_orders"]
    for o in fired:
        print(f"  {o['type']}: {o['object_candidate']} (x{o['count']}, "
              f"signposts: {' '.join(o['needed_signposts'])})")
    pending = ", ".join(f"{w} x{c}" for w, c in h["pending"].items())
    print(f"[hunger] pending under threshold: {pending or '(none)'}")

    report = dv.report()
    print("\n--- report ---")
    print(json.dumps(report, indent=1))
    print(f"\nlaw: {report['law']}")

    # -- verify ---------------------------------------------------------------
    dv2 = Drives()   # a restart: the fixation window round-trips
    print(f"\n[verify] restart: state "
          f"{'reloaded' if dv2.loaded else 'LOST'}, "
          f"{len(dv2.fixations)} fixation feeds survived; densest still "
          f"'{dv2.fixation()['topic']}'")
    with open(appetite.WORK_ORDER_PATH, encoding="utf-8") as f:
        ledger_after = len(f.read().splitlines())
    assert fx["topic"] == "drone" and fx["count"] == 3 and fx["confirmed"], \
        "drone is the densest fixation and the threshold is met"
    assert fx["walls"] == ["drone-battery-pack-wont"], \
        "the drone-battery wall serves the densest fixation"
    counts = dict(dv._ranked())
    assert counts.get("battery") == 2 and counts.get("telescope") == 2, \
        "battery and telescope stay noted under threshold"
    telescope = next(t for t in report["fixation"]["topics"]
                     if t["topic"] == "telescope")
    assert telescope["walls"] == [] and not telescope["confirmed"], \
        "no wall serves telescope - a confirming fixation would PROPOSE one"
    assert len(fired) == 1 and fired[0]["type"] == "refusal_cluster" \
        and fired[0]["object_candidate"] == "kayak" and fired[0]["count"] == 3, \
        "the kayak refusal cluster fired exactly one hunger work order"
    assert report["hunger"]["work_orders"] == [], \
        "kayak drained - a built candidate is never re-emitted"
    assert report["law"] == LAW, "the law line rides the report"
    assert dv2.loaded and len(dv2.fixations) == len(dv.fixations) == 6, \
        "the fixation window round-trips through the state file"
    assert ledger_before == ledger_after, \
        "the drives layer never wrote the appetite's work-order ledger"
    print("[verify] determinism: no RNG, no clocks - the fixation window is "
          "positional, the serving-wall scan is a fixed fleet loop; drives "
          "labeled DRIVE, speculations SPECULATION, nothing validated")


if __name__ == "__main__":
    main()
