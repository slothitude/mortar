"""MORTAR audit — the COGNITIVE LEDGER. M6 v0. The system's own reasoning,
recorded.

THE TRINITY: walls remember WHAT IS KNOWN; the Ledger remembers WHAT HAPPENED;
signals remember WHAT RELATES. This file adds the review recommendation the
owner adopted: the Ledger also records the system's COGNITIVE operations —
question asked, walls probed, gates fired or refused, conclusion reached,
what remains unknown. Auditable reasoning history, not an opaque answer.

ENTRY TYPES (explicit and separate):
  QUESTION     what was asked (the input, its content words)
  OBSERVATION  what was measured (walls probed; per-wall rank/coverage)
  RULE         which law fired (coverage >= 0.75 gate, rank-floor hybrid,
               V5 object-anchor) and whether it PASSED or FAILED, per candidate
  INFERENCE    the conclusion drawn (candidate accepted / coverage-first
               winner / honest silence); an accepted winner's record also
               carries the winning patch's provenance (source + confidence)
  UNKNOWN      what remains unknown (residual: synonym-only ask, no wall
               holds this, admitted-but-unchosen candidate)

THE TIME LAW: no clock times in causal answers. Position in the audit log IS
the time — every entry cites the positions it rests on (based_on), and a
citation must point EARLIER. verify_time_law() proves it for the whole log.
The log is a ledger.Ledger-compatible list of Signal-style entries, so
happens_before / history work over cognitive events exactly as over signals.

SEQUENCE != CAUSATION: observations establish order; RULES assert the law.
This module never confuses the two — a rule entry names the law it applies.

Run: python audit.py   (three asks, full typed trails, time-law check)
"""
import re

import mortar
from ledger import Ledger
from mortar import (Fleet, STOPWORDS, bm25_search, BM25_FLOOR, COVERAGE_GATE)

QUESTION, OBSERVATION, RULE, INFERENCE, UNKNOWN = (
    "question", "observation", "rule", "inference", "unknown")


class AuditEntry:
    """Signal-style log entry plus an `etype`. No timestamp — the log
    position is its time. Ledger-compatible via .matches()."""

    def __init__(self, etype, domain=None, obj=None, act=None,
                 note="", data=None, based_on=()):
        self.etype = etype
        self.domain, self.obj, self.act = domain, obj, act
        self.note = note
        self.data = data or {}
        self.based_on = list(based_on)  # entries this claim rests on

    def matches(self, pattern):
        """pattern: dict with any of domain/obj/act/etype (None = wildcard)."""
        return all(
            v is None or getattr(self, k) == v
            for k, v in pattern.items()
        )

    def __repr__(self):
        return f"{self.etype}({self.domain}, {self.obj}, {self.act})"


class CognitiveLedger:
    """Wraps one run of the ask pipeline WITHOUT touching mortar.py.

    Replicates Fleet.ask_bm25's candidate-gathering loop (same walls, same
    bm25_search, same gates, same coverage-first choice) and emits a typed
    entry at every cognitive step into one position-ordered audit log.
    """

    def __init__(self, fleet=None):
        self.fleet = fleet or Fleet()
        self.log = []            # the audit log (list of AuditEntry)
        self.led = Ledger(self.log)   # happens_before / history over it
        self.trails = []         # one trail per ask, in ask order
        self._last = None

    # -- log plumbing --------------------------------------------------------
    def _emit(self, trail, etype, **kw):
        e = AuditEntry(etype, **kw)
        self.log.append(e)          # position = append order = the time
        trail.append(e)
        return e

    def pos(self, entry):
        """Log position of an entry (identity) — its place in the history.

        NOTE: Ledger._pos would fall back to pattern-matching for non-Signal
        entries (first entry with the same domain/obj/act), which would
        misplace audit entries that share a candidate's identity. Identity
        scan here is the honest position.
        """
        return self.log.index(entry)  # default == is identity for entries

    def happens_before(self, a, b):
        """a happened before b <=> pos(a) < pos(b). No clocks."""
        return self.pos(a) < self.pos(b)

    def of_type(self, etype):
        """All entries of one type, as (position, entry) pairs in log order."""
        return [(i, e) for i, e in enumerate(self.log) if e.etype == etype]

    # -- the instrumented ask ------------------------------------------------
    @staticmethod
    def _content_words(text):
        words = re.findall(r"[a-z0-9]+", text.lower())
        return [w for w in words if len(w) > 2 and w not in STOPWORDS]

    @staticmethod
    def _anchor_region(ag, obj, act):
        """The V5 object region for one candidate (same law as mortar.py)."""
        region = {k.lower() for k in ag.object_keywords.get(obj, [])
                  if not (act and act in k.lower())}
        region.update(obj.lower().split())
        return region

    def ask(self, text):
        """Run the ask pipeline under audit. Returns (reply, audit_trail).

        The reply is computed by the replicated loop and cross-checked
        against the engine's own fleet.ask_bm25 answer.
        """
        trail = []
        self.trails.append(trail)
        content = self._content_words(text)
        q = self._emit(trail, QUESTION, domain="audit", act="ask",
                       note=f"ask: {text!r}",
                       data={"text": text, "content_words": content})

        # OBSERVATION: probe every wall (replicates the ask_bm25 loop).
        cands = []
        for ag in self.fleet.agents:
            r = bm25_search(ag.wall(), text)
            if r:
                obj, act, rank, cov = r
                e = self._emit(
                    trail, OBSERVATION, domain=ag.domain, obj=obj, act=act,
                    note=f"{ag.domain}: bm25 hit ({obj}, {act}) "
                         f"rank={rank:.2f} cov={cov:.2f}",
                    data={"wall": ag.domain, "rank": rank, "coverage": cov},
                    based_on=[q])
                cands.append({"ag": ag, "obj": obj, "act": act,
                              "rank": rank, "cov": cov, "obs": e})
            else:
                self._emit(trail, OBSERVATION, domain=ag.domain,
                           note=f"{ag.domain}: bm25 no row",
                           data={"wall": ag.domain, "rank": None,
                                 "coverage": None},
                           based_on=[q])

        # RULE: gates per candidate, in the engine's own evaluation order
        # (anchor -> coverage -> rank-floor rescue).
        admitted, vetoed, anchored_misses = [], [], []
        for c in cands:
            region = self._anchor_region(c["ag"], c["obj"], c["act"])
            hits = [w for w in content if {w, w.rstrip("s"), w[:4]} & region]
            c["anchored"], c["anchor_words"] = bool(hits), hits
            subj = f"{c['ag'].domain}:{c['obj']}·{c['act']}"
            self._emit(trail, RULE, domain=c["ag"].domain, obj=c["obj"],
                       act=c["act"],
                       note=f"v5-object-anchor "
                            f"{'PASS' if hits else 'FAIL'} — {subj}"
                            + (f" ('{hits[0]}' anchors object region)"
                               if hits else " (no content word in region)"),
                       data={"gate": "v5-object-anchor", "pass": bool(hits),
                             "subject": subj},
                       based_on=[c["obs"]])
            cov_pass = c["cov"] >= COVERAGE_GATE
            self._emit(trail, RULE, domain=c["ag"].domain, obj=c["obj"],
                       act=c["act"],
                       note=f"coverage>={COVERAGE_GATE} "
                            f"{'PASS' if cov_pass else 'FAIL'} — {subj} "
                            f"(cov {c['cov']:.2f})",
                       data={"gate": "coverage-gate", "pass": cov_pass,
                             "subject": subj, "coverage": c["cov"]},
                       based_on=[c["obs"]])
            floor_pass = False
            if not cov_pass:  # the rank-floor hybrid only fires on failure
                floor_pass = (c["rank"] <= BM25_FLOOR and c["cov"] >= 0.5)
                self._emit(trail, RULE, domain=c["ag"].domain, obj=c["obj"],
                           act=c["act"],
                           note=f"rank-floor rank<={BM25_FLOOR} & cov>=0.5 "
                                f"{'PASS' if floor_pass else 'FAIL'} — {subj} "
                                f"(rank {c['rank']:.2f}, cov {c['cov']:.2f})",
                           data={"gate": "rank-floor-hybrid",
                                 "pass": floor_pass, "subject": subj,
                                 "rank": c["rank"], "coverage": c["cov"]},
                           based_on=[c["obs"]])
            c["gate_passed"] = cov_pass or floor_pass
            c["admitted"] = c["anchored"] and c["gate_passed"]
            if c["admitted"]:
                admitted.append(c)
            elif c["gate_passed"] and not c["anchored"]:
                vetoed.append(c)          # the anchor refused this one
            elif c["anchored"]:
                anchored_misses.append(c)  # anchored but the gates said no

        if admitted:
            win = max(admitted, key=lambda c: (c["cov"], -c["rank"]))
            c["winner"] = True
            prov = win["ag"].provenance(win["obj"], win["act"])
            phrase = mortar.stitch(win["ag"].wall(), win["obj"], win["act"])
            reply = (f"[{win['ag'].domain}·bm25 {win['rank']:.2f}] "
                     + (phrase or "[empty patch]"))
            inf = self._emit(
                trail, INFERENCE, domain=win["ag"].domain, obj=win["obj"],
                act=win["act"],
                note=f"candidate accepted: {win['obj']}·{win['act']} "
                     f"({win['ag'].domain}) — coverage-first winner "
                     f"(cov {win['cov']:.2f}, rank {win['rank']:.2f}; "
                     f"{len(admitted)} admitted, coverage wins, rank breaks "
                     f"ties)",
                data={"outcome": "hit", "winner": True,
                     "engine_reply_match": reply == self.fleet.ask_bm25(text),
                     # provenance of the winning signposts: stored vs true
                     # stays distinct — what the wall says vs where it
                     # learned it (teacher/mined/curated/unknown).
                     "source": prov["source"],
                     "confidence": prov["confidence"]},
                based_on=[c["obs"] for c in admitted])
            unchosen = [c for c in admitted if c is not win]
            if unchosen:
                names = ", ".join(f"{c['ag'].domain}:{c['obj']}·{c['act']}"
                                  f" (cov {c['cov']:.2f})" for c in unchosen)
                unk = self._emit(
                    trail, UNKNOWN, domain="audit",
                    note=f"residual: {len(unchosen)} admitted candidate(s) "
                         f"not chosen — {names}; whether they also serve "
                         f"this ask is unknown (coverage is query-relative; "
                         f"ranking them further needs a tev1 lookup)",
                    data={"outcome": "hit", "needs": "tev1 lookup"},
                    based_on=[c["obs"] for c in unchosen])
            else:
                unk = self._emit(trail, UNKNOWN, domain="audit",
                                 note="residual: none — the winner is the "
                                      "only admitted candidate",
                                 data={"outcome": "hit", "needs": None},
                                 based_on=[inf])
        else:
            reply = "[no wall·bm25] Retrieval found no signposts for that yet."
            engine_match = reply == self.fleet.ask_bm25(text)
            if vetoed:
                who = ", ".join(f"{c['ag'].domain}:{c['obj']}·{c['act']}"
                                for c in vetoed)
                inf = self._emit(
                    trail, INFERENCE, domain="audit",
                    note=f"honest silence — REFUSED BY ANCHOR: {len(vetoed)} "
                         f"gate-passing candidate(s) are cross-domain and the "
                         f"V5 anchor refused them ({who})",
                    data={"outcome": "refused-by-anchor",
                          "engine_reply_match": engine_match},
                    based_on=[c["obs"] for c in vetoed])
                misses = ", ".join(
                    f"{c['ag'].domain}:{c['obj']} (cov {c['cov']:.2f}, no "
                    f"matching patch)" for c in anchored_misses) or "none"
                unk = self._emit(
                    trail, UNKNOWN, domain="audit",
                    note=f"residual: synonym-only ask — the content words "
                         f"{content} match other walls' patches but never "
                         f"the anchored object's; anchored near-misses: "
                         f"{misses}. Needed: signpost patches on the "
                         f"anchored object for {content}, or its action "
                         f"keywords extended",
                    data={"outcome": "refused-by-anchor",
                          "needs": f"signposts for {content} on the "
                                   f"anchored object"},
                    based_on=[c["obs"] for c in anchored_misses] or [inf])
            else:
                inf = self._emit(
                    trail, INFERENCE, domain="audit",
                    note="honest silence — NO WALL HOLDS THIS: no candidate "
                         "passed any gate; nothing was admitted, so the "
                         "anchor never had to refuse anything",
                    data={"outcome": "no-wall",
                          "engine_reply_match": engine_match},
                    based_on=[c["obs"] for c in cands])
                near = (", ".join(f"{c['ag'].domain}:{c['obj']} (cov "
                                  f"{c['cov']:.2f})"
                                  for c in anchored_misses) or "none")
                unk = self._emit(
                    trail, UNKNOWN, domain="audit",
                    note=f"residual: no wall holds this (nearest anchored "
                         f"near-miss: {near}). Needed: a wall whose "
                         f"signposts contain the content words: "
                         f"{', '.join(content)}",
                    data={"outcome": "no-wall",
                          "needs": f"a wall containing {content}"},
                    based_on=[c["obs"] for c in anchored_misses] or [inf])
        self._last = trail
        return reply, trail

    # -- rendering: positions, never clocks ----------------------------------
    def _cite(self, entries):
        return ("  [from " + ", ".join(f"#{self.pos(b)}" for b in entries)
                + "]") if entries else ""

    def render(self, trail=None):
        """Human-readable audit rendering of one ask's trail."""
        trail = trail or self._last
        if not trail:
            return "(no asks audited yet)"
        lines = [f"=== audit trail — ask at #{self.pos(trail[0])}: "
                 f"{trail[0].data['text']!r} ==="]
        for e in trail:
            # Additive provenance line on any record that carries it (the
            # winning patch's source + confidence) — existing fields unchanged.
            prov = ""
            if e.data.get("source"):
                prov = (f"  [provenance: source={e.data['source']} "
                        f"confidence={e.data.get('confidence', 'unknown')}]")
            lines.append(f"  #{self.pos(e):<3} {e.etype.upper():<11} "
                         f"{e.note}{prov}{self._cite(e.based_on)}")
        return "\n".join(lines)

    def why(self):
        """The audit rendering of the last ask."""
        return self.render(self._last)

    # -- the time law --------------------------------------------------------
    def verify_time_law(self):
        """Every causal citation must point to an EARLIER log position.
        Returns the list of violations (empty = the log is lawful)."""
        bad = []
        for i, e in enumerate(self.log):
            for b in e.based_on:
                j = self.pos(b)
                if j >= i:
                    bad.append((i, e.etype, j))
        return bad


# ---------------------------------------------------------------------------
def main():
    cl = CognitiveLedger()
    print(f"=== MORTAR cognitive ledger — {cl.fleet.size()} walls probed "
          f"per ask; entries typed "
          f"question/observation/rule/inference/unknown ===\n")
    asks = [
        "encode bytes to base64",      # hit
        "the mower will not start",    # refused by anchor
        "the flying car needs a pilot",  # no wall
    ]
    for text in asks:
        reply, trail = cl.ask(text)
        print(cl.render(trail))
        outcome = trail[-1].data["outcome"]
        print(f"\n  REPLY:   {reply}")
        print(f"  OUTCOME: {outcome}\n")

    print("=== time law ===")
    bad = cl.verify_time_law()
    first_obs = cl.of_type(OBSERVATION)[0]
    first_inf = cl.of_type(INFERENCE)[0]
    ok = cl.happens_before(first_obs[1], first_inf[1])
    print(f"  {len(cl.log)} entries in one position-ordered log; "
          f"every causal citation points earlier: "
          f"{'OK' if not bad else 'VIOLATED ' + repr(bad)}")
    print(f"  happens_before holds too: first OBSERVATION #{first_obs[0]} "
          f"before first INFERENCE #{first_inf[0]} -> {ok}")
    assert not bad and ok
    outcomes = [t[-1].data["outcome"] for t in cl.trails]
    print(f"  three asks, three distinct outcomes: {outcomes}")
    assert outcomes == ["hit", "refused-by-anchor", "no-wall"]


if __name__ == "__main__":
    main()
