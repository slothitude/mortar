"""MORTAR NeurionFeed — real traffic into the time domain (M10 v0).

A thin, persistent wrapper that turns the house's actual asks into a Neurion
ledger: every ask is split into event-ish tokens (audit's extraction law:
[a-z0-9]+, len>2, mortar.STOPWORDS dropped, ORDER PRESERVED as the ask's word
sequence), each token is observed and each in-ask transition learned through
the canon's online pattern (learn(prev, name) then observe(name), exactly as
neurion.py's own demo does). Transitions never bridge asks — the ask boundary
resets the ledger's prev, so w() learns co-follow INSIDE a question, not the
accident of one question ending and the next beginning.

This is the first REAL data the time domain has ever eaten: as serve.py's
traffic flows through the lane, the Neurion learns which word-pairs co-follow
in the house's questions. serve.py logs one line per request; the ask text is
visible on GET /tense lines (q='...'), and ingest_log_line() eats those.

Persistence: the Neurion's exact core (n, occ, trans) and plastic sheath (w)
round-trip through data/neurion_state.json — load on init, atomic save
(temp + os.replace) on every ingest. State survives restarts; run the demo
twice and the event count grows on the second run.

DETERMINISTIC: no RNG anywhere — the demo batch is a fixed list in fixed order.

Run:  python neurion_feed.py
"""
import ast
import json
import os
import re

from mortar import STOPWORDS
from neurion import Neurion

STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "data", "neurion_state.json")
SEP = "\x1f"  # token separator for pair keys in JSON — impossible in [a-z0-9]+
LOG_Q_RE = re.compile(r"^GET /tense q=(.*?) -> 200 ")  # serve.py's ask-carrying line


def _content_tokens(text):
    """audit.CognitiveLedger's extraction law, order preserved."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w for w in words if len(w) > 2 and w not in STOPWORDS]


class NeurionFeed:
    """A Neurion fed by real asks, with its state persisted across restarts."""

    def __init__(self, state_path=STATE_PATH):
        self.state_path = state_path
        self.neu = Neurion()
        self.loaded = self._load()

    # -- persistence -----------------------------------------------------
    def _load(self):
        """Load occ/trans/w/n from the state file. Corrupt file -> fresh
        (honest: we never pretend to have eaten data we cannot read)."""
        if not os.path.exists(self.state_path):
            return False
        try:
            with open(self.state_path, "r", encoding="utf-8") as f:
                d = json.load(f)
            self.neu.n = d["events"]
            self.neu.occ.update(d["occ"])
            for key, cnt in d["trans"].items():
                a, b = key.split(SEP)
                self.neu.trans[(a, b)] += cnt
            for key, val in d["w"].items():
                a, b = key.split(SEP)
                self.neu.w[(a, b)] = val
            return True
        except (ValueError, KeyError, OSError) as e:
            print(f"[neurion-feed] state unreadable ({e}) — starting fresh")
            return False

    def save(self):
        """Atomic persist: temp file + os.replace, sorted keys, exact floats."""
        os.makedirs(os.path.dirname(self.state_path), exist_ok=True)
        d = {
            "version": 1,
            "events": self.neu.n,
            "occ": dict(sorted(self.neu.occ.items())),
            "trans": {a + SEP + b: c for (a, b), c in sorted(self.neu.trans.items())},
            "w": {a + SEP + b: v for (a, b), v in sorted(self.neu.w.items())},
        }
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1, sort_keys=True)
        os.replace(tmp, self.state_path)  # atomic on POSIX and Windows
        return d["events"]

    # -- ingest ----------------------------------------------------------
    def ingest_ask(self, text):
        """One ask -> its content tokens in order -> observations + learned
        transitions inside the ask only. Returns the events added."""
        toks = _content_tokens(text)
        self.neu._prev = None  # ask boundary: transitions never bridge asks
        prev = None
        for tok in toks:
            if prev is not None:
                self.neu.learn(prev, tok)
            self.neu.observe(tok)
            prev = tok
        self.save()
        return len(toks)

    def ingest_log_line(self, line):
        """Eat one serve.py request line; the ask rides on GET /tense lines
        (POST /ask logs domain only). Returns the events added (0 if none)."""
        m = LOG_Q_RE.match(line.strip())
        if not m:
            return 0
        try:
            q = ast.literal_eval(m.group(1))  # the field is repr'd by serve.py
        except (ValueError, SyntaxError):
            return 0
        return self.ingest_ask(q) if isinstance(q, str) and q.strip() else 0

    # -- reads -----------------------------------------------------------
    def strengths(self, min_observations=3):
        """Learned causal strengths for pairs whose source word was observed
        >= min_observations times, strongest first (ties broken by pair)."""
        out = {}
        for (a, b) in self.neu.w:
            if self.neu.occ[a] >= min_observations:
                out[(a, b)] = self.neu.strength(a, b)
        return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0])))

    def top(self, k, min_observations=3):
        """The k strongest learned pairs as ((a, b), strength) tuples."""
        return list(self.strengths(min_observations).items())[:k]

    def counts(self, pair):
        a, b = pair
        s = self.neu.stats(a, b)
        return s["occ_a"], s["trans"]


# ---------------------------------------------------------------------------
# Demo batch: 12 realistic asks — bench gold cases + drone/telescope traffic.
# DETERMINISTIC: fixed list, fixed order, no RNG.
# ---------------------------------------------------------------------------
DEMO_ASKS = [
    "the dog needs a walk",
    "the puppy needs a walk before dinner",
    "the fish tank water is cloudy",
    "encode bytes to base64",
    "the camera body will not turn on",
    "recover the corrupted sd card",
    "sear the steak in a hot pan",
    "measure the voltage with the multimeter",
    "my drone needs a new battery",
    "the drone propeller is cracked, replace it",
    "charge the drone battery before the flight",
    "the telescope lens needs cleaning",
]


def main():
    feed = NeurionFeed()
    before = feed.neu.n
    mode = ("RESTART - loaded persisted state" if feed.loaded
            else "fresh state (first run)")
    added = sum(feed.ingest_ask(t) for t in DEMO_ASKS)
    print("=== NEURION FEED - real traffic into the time domain ===")
    print(f"state: {mode} ({before} events on disk)")
    print(f"batch: {len(DEMO_ASKS)} asks -> +{added} events")
    print(f"total events: {feed.neu.n}")
    print()
    print("learned strengths (top 10, occ[source] >= 3):")
    tops = feed.top(10)
    if not tops:
        print("  (none yet)")
    for pair, w in tops:
        occ_a, trans = feed.counts(pair)
        print(f"  {pair[0]} -> {pair[1]:<12} w={w:.3f}  occ[{pair[0]}]={occ_a}"
              f"  trans={trans}")
    saved = feed.save()
    print(f"\nsaved: {feed.state_path} ({saved} events)")
    if feed.loaded:
        print(f"[verify] persistence: {before} -> {feed.neu.n} events "
              f"(+{added}) - state survived the restart")


if __name__ == "__main__":
    main()
