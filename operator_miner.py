"""MORTAR operator miner — RELATIONSHIP RECORDS from the walls' own prepositions.

WORLD_MODEL.md, step 3: "PREPOSITIONS ARE THE EDGE LABELS" and "programming
languages canonicalized prepositions as operators (of->., to->->, in->in)".
edge_miner.py mines the causal verbs; this miner mines the OTHER glue — the
seven typed operators the RELATIONSHIP RECORD schema names: in / from / to /
with / for / between / of. Every signpost clause of every wall is scanned for
"X <prep> Y" (and "between X and Y"); when the clause's subject side anchors —
the wall's own object named, a subject pronoun speaking for it, or a trailing
noun phrase that resolves to a fleet object — a record is proposed:

    {subject, operator, object, clause, provenance, source_domain}

The subject is always a real fleet object (the wall's box, a subject pronoun
speaking for it, or a noun phrase anchored inside the same wall-world). The
object side is the honest part: when the phrase after the preposition anchors
to a fleet object (exact name match, a phrase run inside a longer name,
head-noun match, non-head name token, or an inner-token phrase anchor) the
record's object is that fleet object's name; when it does not, the record
keeps the matched noun phrase as its object text and the anchor rate reports
exactly that gap. Deduplication is on (subject, operator, object); the cap is
filled by per-seed quota round-robin so no wall and no operator monopolises it.

Honesty law inherited from WORLD_MODEL.md: a mined record is a PROPOSAL with
its clause as evidence. Nothing here checks the physical world; the anchor
rate and the relationships.EDGES echo are the only referees.

Run:  python operator_miner.py   # mine -> data/relationship_records.jsonl
"""
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict
from functools import lru_cache

import relationships          # read-only: the hand-authored EDGES are a referee
from edge_miner import (     # read-only sibling: shared morphology + verb tiers
    _stem, _canon, VERB_T1, VERB_T2, IRREGULAR, STOP,
)

HERE = os.path.dirname(os.path.abspath(__file__))
SEEDS = sorted(glob.glob(os.path.join(HERE, "agents", "*.seed.json")))
OUT = os.path.join(HERE, "data", "relationship_records.jsonl")

CAP_TOTAL = 150              # record ceiling
PROVENANCE = "mined-preposition"

# the typed operators — preposition token -> operator name (WORLD_MODEL.md)
OPERATORS = {
    "in": "IN", "from": "FROM", "to": "TO", "with": "WITH",
    "for": "FOR", "between": "BETWEEN", "of": "OF",
}

COORD = {"and", "or", "but", "so", "then", "while", "when", "because", "if",
         "after", "before", "until", "as", "once", "unless", "than"}
# prepositions outside the seven typed operators — not operators, but they
# end a noun phrase, so the Y span cuts at them and tails strip them.
OTHER_PREPS = {"across", "against", "around", "behind", "beside", "between",
               "during", "into", "near", "onto", "over", "throughout",
               "toward", "towards", "under", "upon", "via", "without", "within",
               "amid", "among", "despite", "except", "per", "since", "by",
               "at", "off", "on", "up"}
# particles/adverbs that must never end a noun phrase ("away from the tent",
# "instead of tumbling", "even with the supply voltage unchanged")
PARTICLES = OTHER_PREPS | {"away", "apart", "aside", "ahead", "instead",
                           "together", "along", "well", "again", "already",
                           "also", "still", "yet", "twice", "maybe", "perhaps",
                           "long", "soon", "easily", "outward", "inward",
                           "forward", "backward", "afterwards"}
PRON_SUBJ = {"it", "they", "she", "he", "this", "these"}
PRON_Y = {"it", "them", "her", "him", "me", "you", "us", "they", "everything",
          "anything", "something", "nothing", "what", "which", "who", "one"}
DET = {"the", "a", "an", "your", "its", "their", "his", "her", "my", "our",
       "that", "this", "these", "those", "some", "any", "each", "every",
       "another", "other", "same", "own"}

# infinitive/participle guard: "to match", "instead of tumbling" — a verb
# after the preposition is not a preposition relationship.
VERBS = (set(VERB_T1) | set(VERB_T2) | set(IRREGULAR.values()) | {
    "get", "go", "make", "take", "see", "use", "find", "know", "want", "put",
    "keep", "let", "say", "tell", "try", "call", "need", "feel", "become",
    "leave", "mean", "write", "provide", "give", "ask", "work", "look",
    "seem", "show", "turn", "start", "help", "talk", "move", "live", "bring",
    "happen", "sit", "stand", "lose", "pay", "meet", "include", "continue",
    "learn", "change", "lead", "understand", "watch", "follow", "stop",
    "create", "speak", "read", "spend", "grow", "open", "walk", "win",
    "teach", "offer", "remember", "consider", "appear", "buy", "serve", "die",
    "send", "expect", "stay", "fall", "cut", "reach", "match", "choose",
    "suggest", "test", "pull", "push", "carry", "fix", "tune", "clean",
    "wash", "rinse", "soak", "drain", "wipe", "scrub", "mark", "close",
    "wait", "pick", "grab", "save", "load", "store", "aim", "point", "lift",
    "raise", "lower", "cover", "seal", "shake", "stir", "pour", "spread",
    "press", "slide", "roll", "fold", "bend", "twist", "squeeze", "hang",
    "clip", "tune", "run", "rest", "dry", "bridge", "face", "plug", "smell",
    "settle", "connect", "attach", "sit", "stand", "relax", "relate",
    "line", "bake",
    # auxiliaries and be-verbs: "with what is left", "for anything that has"
    "be", "is", "are", "was", "were", "been", "being", "am", "do", "does",
    "did", "has", "have", "had", "can", "could", "will", "would", "shall",
    "should", "may", "might", "must",
})


# ---------------------------------------------------------------------------
# morphology — same looseness as the sibling miner, cached
# ---------------------------------------------------------------------------
@lru_cache(maxsize=None)
def sc(w):
    return _canon(_stem(w))


VERB_STEMS = frozenset(sc(v) for v in VERBS)   # stems, not raw forms


def toks(text):
    # strip contraction/possessive suffixes first: "you're" -> "you",
    # "integrator's" -> "integrator" (the apostrophe chunk is never a noun)
    text = re.sub(r"'[a-z]{1,2}\b", "", text.lower())
    return re.findall(r"[a-z0-9]+", text)


def verbish(t):
    return sc(t) in VERB_STEMS


# ---------------------------------------------------------------------------
# Object vocabulary — built ONLY from the seeds' object names. Anchoring is
# deliberately name-token only: the object_keywords halos were tried and
# rejected — git's junk keywords ("even", "against") minted nonsense anchors
# like "the supply voltage" -> "git branch". A fleet object's anchor surface
# is its own name: exact match, a phrase run inside a longer name, the head
# noun, a non-head name token, or an inner phrase token pointing at a name
# head ("tent walls" -> tent). Inverted indexes keep anchoring O(candidates)
# over ~24k clauses, and same-wall domains win ties (locality prior).
# ---------------------------------------------------------------------------
class Vocab:
    def __init__(self):
        self.names = {}                 # name -> set of domains
        self.name_stems = {}            # name -> tuple of content-token stems
        self.t1_exact = {}              # stem tuple -> name (exact names)
        self.idx_tok = defaultdict(set)   # stem -> names containing it
        self.idx_head = defaultdict(set)  # stem -> names whose head it is
        self.idx_mid = defaultdict(set)   # stem -> names with it non-head

    def load(self):
        for path in SEEDS:
            with open(path, encoding="utf-8") as f:
                seed = json.load(f)
            domain = seed.get("domain")
            for p in seed.get("patches", []):
                name = p["object"].lower()
                self.names.setdefault(name, set()).add(domain)
        for name in self.names:
            nt = [t for t in toks(name) if t not in STOP and len(t) > 1]
            if not nt:
                continue
            # anchor vocabulary = noun-phrase names only. Gerund-led names
            # ("creating a new branch", "uploading to your own fork") and
            # article-led extraction artifacts ("a typical git day") stay
            # fleet objects — a wall can still name THEM as its subject — but
            # they never recruit other clauses' nouns as their objects: that
            # minted the worst junk anchors.
            if verbish(nt[0]) or nt[0] in DET or (
                    nt[0].endswith("ing") and len(nt[0]) > 5):
                continue
            self.name_stems[name] = tuple(sc(t) for t in nt)
        for name, stems in self.name_stems.items():
            for i, t in enumerate(stems):
                self.idx_tok[t].add(name)
                if i == len(stems) - 1:
                    self.idx_head[t].add(name)
                else:
                    self.idx_mid[t].add(name)
        # exact name map: one name per stem tuple, shortest string wins
        for name, stems in sorted(self.name_stems.items(),
                                  key=lambda kv: len(kv[0])):
            self.t1_exact.setdefault(stems, name)
        return self

    def is_object(self, name):
        return name in self.names

    def _rank(self, cands, domain):
        return sorted(cands, key=lambda n: (
            0 if domain and domain in self.names[n] else 1,
            len(self.name_stems[n]), n))

    def anchor(self, span, domain=None):
        """Noun-phrase content tokens -> (fleet object name, tier) or None.

        Tier 1: the phrase's stems equal a name's stems ("car battery"), or —
        for a multiword phrase — sit inside one as a contiguous run
        ("battery pack" inside "drone battery pack").
        Tier 2: the phrase's head noun is a name's head noun ("the battery").
        Tier 3: the head noun is a non-head token of a longer name
        ("clean water" -> water filter).
        Tier 4: an inner token of the phrase is a name's head noun
        ("tent walls" -> tent) — the loosest reading of "noun phrases
        anchored to them".
        """
        if not span:
            return None
        stems = tuple(sc(t) for t in span)
        hit = self.t1_exact.get(stems)
        if hit:
            return (hit, 1)
        if len(stems) >= 2:
            best, best_len = None, None
            for name in sorted(self.idx_tok.get(stems[-1], ())):
                nt = self.name_stems[name]
                if len(nt) <= len(stems):
                    continue
                for i in range(len(nt) - len(stems) + 1):
                    if nt[i:i + len(stems)] == stems:
                        if best is None or len(nt) < best_len:
                            best, best_len = name, len(nt)
                        break
            if best:
                return (best, 1)
        head = stems[-1]
        cands = self.idx_head.get(head, ())
        if cands:
            return (self._rank(cands, domain)[0], 2)
        # tiers 3 and 4 are loose readings of "anchored to" — they only count
        # inside the anchor's own wall-world, where the locality prior is real
        if domain:
            cands = {n for n in self.idx_mid.get(head, ())
                     if domain in self.names[n]}
            if cands:
                return (self._rank(cands, domain)[0], 3)
            for inner in stems[:-1][-1:]:           # tier 4: last inner token
                cands = {n for n in self.idx_head.get(inner, ())
                         if domain in self.names[n]}
                if cands:
                    return (self._rank(cands, domain)[0], 4)
        return None


# ---------------------------------------------------------------------------
# Clause scanning
# ---------------------------------------------------------------------------
def clean_span(ts):
    """Trim determiners and trailing function words/participles off a raw
    token span — "the striped edge lined up" -> "striped edge"."""
    ts = list(ts)
    while ts and ts[0] in DET:
        ts = ts[1:]
    while ts and (ts[-1] in DET or ts[-1] in COORD or ts[-1] in PARTICLES
                  or ts[-1] in PRON_Y or verbish(ts[-1])
                  or (ts[-1].endswith("ly") and len(ts[-1]) >= 4)
                  or len(ts[-1]) < 2):
        ts = ts[:-1]
    return ts


def y_span(ts, i):
    """The noun phrase after preposition i: cut at the next operator, at the
    other prepositions ("in short stretches during that first day"), at
    coordination ("...with clean water and a brush" -> "clean water"), and at
    the first verb ("with what is left" -> nothing worth keeping)."""
    j = next((q for q in range(i + 1, len(ts))
              if ts[q] in OPERATORS or ts[q] in OTHER_PREPS or ts[q] in COORD),
             len(ts))
    span = ts[i + 1:j]
    v = next((q for q in range(1, len(span)) if verbish(span[q])), len(span))
    return clean_span(span[:v])


def subject_of(ts, i, preps, k, obj, obj_stems, vocab, domain):
    """Who the clause is about, left of preposition i. Priority:
    1. the wall's own object named in the clause (its name tokens),
    2. a subject pronoun at the clause head speaking for the wall's box,
    3. the trailing noun phrase of the segment before i — tried at widths
       3/2/1 — anchored to a fleet object of the same wall-world.
    Returns (name, how) or None. The subject side is only ever a real fleet
    object; a clause with none stays silent."""
    left = ts[:i]
    if any(sc(t) in obj_stems for t in left):
        return (obj, "wall")
    if any(t in PRON_SUBJ for t in left[:3]):
        return (obj, "pron")
    prev = preps[k - 1] if k else -1
    seg = ts[prev + 1:i]
    for width in (3, 2, 1):
        if len(seg) < width:
            continue
        tail = clean_span(seg[-width:])
        if not tail or verbish(tail[-1]):
            continue
        a = vocab.anchor(tail, domain)
        # the subject claim is the strongest one a record makes: the fallback
        # anchor must sit in the clause's own wall-world (exact name or head
        # noun of a local object). Cross-wall name guesses here minted junk
        # subjects like "time" on the drum-kit wall.
        if a and a[1] in (1, 2) and domain in vocab.names[a[0]]:
            return a
    return None


def mine(vocab):
    """Scan every signpost clause; yield candidate records in file order."""
    cands = []
    n_clauses = 0
    for path in SEEDS:
        seed_name = os.path.splitext(os.path.basename(path))[0].replace(
            ".seed", "")
        with open(path, encoding="utf-8") as f:
            seed = json.load(f)
        domain = seed.get("domain", seed_name)
        for p in seed.get("patches", []):
            obj = p["object"].lower()
            obj_stems = {sc(t) for t in toks(obj)
                         if t not in STOP and len(t) > 1}
            for sp in p.get("signposts", []):
                n_clauses += 1
                ts = toks(sp)
                preps = [i for i, t in enumerate(ts) if t in OPERATORS]
                for k, i in enumerate(preps):
                    operator = OPERATORS[ts[i]]
                    subj = subject_of(ts, i, preps, k, obj, obj_stems, vocab,
                                      domain)
                    if operator == "BETWEEN":
                        ands = [j for j in range(i + 1, len(ts))
                                if ts[j] == "and"]
                        if not ands:
                            continue
                        a = vocab.anchor(clean_span(ts[i + 1:ands[0]]), domain)
                        if a:
                            subj = a                      # "between X and Y"
                        j = next((q for q in range(ands[0] + 1, len(ts))
                                  if ts[q] in OPERATORS or ts[q] in COORD),
                                 len(ts))
                        obj_span = clean_span(ts[ands[0] + 1:j])
                    else:
                        raw = ts[i + 1:next(
                            (q for q in range(i + 1, len(ts))
                             if ts[q] in OPERATORS or ts[q] in OTHER_PREPS
                             or ts[q] in COORD), len(ts))]
                        if raw and verbish(raw[0]):
                            continue                      # "to match", ...
                        obj_span = y_span(ts, i)
                    if subj is None or not obj_span or verbish(obj_span[-1]):
                        continue
                    a = vocab.anchor(obj_span, domain)
                    if a:
                        objval, tier = a
                        if objval == subj[0]:
                            continue                      # degenerate self-loop
                    else:
                        objval, tier = " ".join(obj_span), "phrase"
                    cands.append({
                        "subject": subj[0], "operator": operator,
                        "object": objval, "clause": sp,
                        "provenance": PROVENANCE, "source_domain": domain,
                        "_seed": seed_name, "_tier": tier,
                        "_subj_how": subj[1],
                    })
    return cands, n_clauses


def _interleave(by_op):
    """Round-robin across operator buckets so one seed's queue spreads its
    operators instead of dumping only its commonest one first."""
    buckets = [list(items) for _, items in sorted(by_op.items())]
    idx = [0] * len(buckets)
    total = sum(len(b) for b in buckets)
    out, i = [], 0
    while len(out) < total:
        j = i % len(buckets)
        if idx[j] < len(buckets[j]):
            out.append(buckets[j][idx[j]])
            idx[j] += 1
        i += 1
    return out


def select(cands, cap=CAP_TOTAL):
    """Dedupe (subject, operator, object) and fill the cap fairly: per-seed
    quota ceil(cap / seeds), anchored records before phrase records, and each
    seed's queue interleaved across operators so no wall and no operator
    monopolises the budget. Leftover slots go to a second, unquotaed sweep."""
    by_seed = defaultdict(list)
    order = {}
    for e in cands:
        key = (e["subject"], e["operator"], e["object"])
        if key in order:
            continue
        order[key] = len(order)
        by_seed[e["_seed"]].append(e)

    queues = {}
    for seed, items in by_seed.items():
        anchored, phrase = defaultdict(list), defaultdict(list)
        for e in sorted(items, key=lambda e: (
                e["_tier"] if isinstance(e["_tier"], int) else 9,
                order[(e["subject"], e["operator"], e["object"])])):
            (anchored if e["_tier"] != "phrase" else phrase)[
                e["operator"]].append(e)
        queues[seed] = _interleave(anchored) + _interleave(phrase)

    quota = -(-cap // len(queues))          # ceil: cap / seeds rounded up
    taken = {s: 0 for s in queues}
    out = []

    def sweep(want_anch, limit):
        while len(out) < cap:
            took = False
            for seed in sorted(queues):
                if len(out) >= cap:
                    break
                if limit is not None and taken[seed] >= limit:
                    continue
                q = queues[seed]
                while taken[seed] < len(q):
                    e = q[taken[seed]]
                    if (e["_tier"] != "phrase") != want_anch:
                        break            # the anchored block sits first
                    out.append(e)
                    taken[seed] += 1
                    took = True
                    break
            if not took:
                return

    sweep(True, quota)
    sweep(False, quota)
    sweep(True, None)
    sweep(False, None)
    return out[:cap]


def validate(records, vocab):
    """The referee: both endpoints on real fleet objects, plus how many
    records echo a hand-authored relationships.EDGES pair."""
    anchored = [r for r in records
                if vocab.is_object(r["subject"]) and vocab.is_object(r["object"])]
    hand_pairs = set()
    for src, dst, _, _ in relationships.EDGES:
        hand_pairs.add(frozenset((src[0], dst[0])))
    echoes = [r for r in records
              if frozenset((r["subject"], r["object"])) in hand_pairs]
    tiers = Counter(r["_tier"] for r in records)
    return {
        "anchored": anchored, "anchor_rate": len(anchored) / len(records)
        if records else 0.0,
        "tiers": tiers, "echoes": echoes,
        "subjects_real": sum(1 for r in records
                             if vocab.is_object(r["subject"])),
    }


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    vocab = Vocab().load()
    cands, n_clauses = mine(vocab)
    records = select(cands)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(
                {k: r[k] for k in ("subject", "operator", "object", "clause",
                                   "provenance", "source_domain")},
                ensure_ascii=False) + "\n")

    v = validate(records, vocab)
    hist = Counter(r["operator"] for r in records)
    hist_anch = Counter(r["operator"] for r in v["anchored"])
    seeds_used = Counter(r["_seed"] for r in records)

    print("=== MORTAR operator miner — prepositions in, relationship records out ===")
    print(f"[load] {len(SEEDS)} seeds | {len(vocab.names)} fleet object "
          f"names | {len(vocab.name_stems)} with content-token names")
    print(f"[scan] {n_clauses} signpost clauses -> {len(cands)} candidate "
          f"patterns -> {len(records)} records written (cap {CAP_TOTAL})")
    print(f"[out]  {os.path.relpath(OUT, HERE)}")

    print("\n--- operator histogram (records | of which both-endpoint-anchored) ---")
    for op, n in hist.most_common():
        print(f"  {op:<8} {n:<4} | {hist_anch.get(op, 0)}")

    print("\n--- 5 sample records ---")
    shown, seen_ops = [], set()
    for r in records:
        if r["operator"] in seen_ops:
            continue
        seen_ops.add(r["operator"])
        shown.append(r)
        if len(shown) == 5:
            break
    if len(shown) < 5:
        for r in records:
            if r not in shown:
                shown.append(r)
            if len(shown) == 5:
                break
    for k, r in enumerate(shown, 1):
        print(f"  {k}. {r['subject']} -{r['operator']}-> {r['object']}   "
              f"[{r['source_domain']} | {r['_tier']}]")
        clause = r["clause"] if len(r["clause"]) <= 84 else r["clause"][:81] + "..."
        print(f"     \"{clause}\"")

    print("\n--- validation: both endpoints on real fleet objects ---")
    print(f"[anchor] {len(v['anchored'])} of {len(records)} records anchored"
          f" ({v['anchor_rate']:.0%}) | subjects real: "
          f"{v['subjects_real']}/{len(records)} (by construction)")
    t = v["tiers"]
    print(f"[tiers]  object side: t1 name={t.get(1, 0)}  t2 head noun="
          f"{t.get(2, 0)}  t3 non-head token={t.get(3, 0)}  t4 inner token="
          f"{t.get(4, 0)}  phrase-only={t.get('phrase', 0)}")
    print(f"[hands]  {len(v['echoes'])} records echo a relationships.EDGES "
          f"pair — the hand graph lives on battery/solar/circuits walls that "
          f"collapse 24 patches onto 3 object names, so their signposts "
          f"cannot name a second endpoint: verb mining sees that world, "
          f"preposition mining sees the multi-object walls instead")
    print("[yield]  " + ", ".join(f"{s}={n}" for s, n in seeds_used.most_common()))
    print(f"[honest] every record is a proposal carrying its clause as "
          f"evidence; the {t.get('phrase', 0)} phrase-only records point at "
          f"nouns the fleet has no box for yet and keep the phrase as their "
          f"object text; cross-wall name collisions stay unresolved (the "
          f"cooking fork is not the git fork). No physical state is checked "
          f"anywhere.")


if __name__ == "__main__":
    main()
