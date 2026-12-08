"""MORTAR edge miner — auto-mine relationships from the walls' own signposts.

relationships.py's 15 edges were hand-authored over one world (battery /
circuits / solar). This miner asks whether the WALL TEXT ALONE already
carries the graph: every seed's signposts are scanned for causal verbs, and
every clause that names two distinct wall objects proposes an edge
(src -> dst, verb as relation, clause as condition). Cross-patch mentions
without a causal verb fall back to weaker "relates" edges. The mined set is
then validated against relationships.EDGES on unordered object pairs —
does mining rediscover the hand graph, or does it only look like it?

Node vocabulary is built ONLY from the seeds (object/action keywords plus
the names themselves) — relationships.NODE_WORDS is deliberately not used,
so mining cannot peek at the answer key. Keyword weight is specificity:
multiword phrases carry their token count; a single word rare across the
whole fleet pins its box, a word every wall shares ("battery") needs
company. Verbs come in two tiers — strong causal verbs (feeds, trips, cuts,
weakens...) outrank state verbs (charge, hold, set...), which are exactly
where the ambiguity lives.

Honesty law inherited from WORLD_MODEL.md: a mined edge is a PROPOSAL with
the clause as its unverified condition. Nothing here checks the physical
world; the validation numbers below are the only referee.

Run:  python edge_miner.py   # mine -> data/mined_edges.jsonl -> validate
"""
import glob
import json
import os
import re
from collections import Counter, defaultdict

import relationships  # read-only: the hand-authored EDGES are the referee

HERE = os.path.dirname(os.path.abspath(__file__))
SEEDS = sorted(glob.glob(os.path.join(HERE, "agents", "*.seed.json")))
OUT = os.path.join(HERE, "data", "mined_edges.jsonl")

CAP_TOTAL = 200            # hard ceiling on mined edges
CAP_VERB = 150             # causal-edge budget; relates fills the rest
CAP_VERB_PER_SEED = 12     # causal edges kept per seed (ranked, not first-come)
CAP_RELATES_PER_SEED = 6   # weaker same-seed mention edges per seed
MAX_OTHERS = 3             # dst candidates per clause beyond the subject
MIN_SCORE = 2              # keyword weight a non-topic node must earn
RARE_DF = 3                # a word owned by <= this many fleet nodes is rare

HAND_WORLD = {"battery", "solar", "circuit"}  # the world the 15 edges live in

STOP = {
    "a", "an", "the", "of", "on", "in", "to", "for", "with", "and", "or",
    "is", "are", "was", "were", "be", "been", "being", "has", "have", "had",
    "my", "your", "its", "it", "at", "by", "from", "up", "down", "out",
    "off", "when", "then", "so", "if", "that", "this", "these", "those",
    "all", "any", "can", "will", "do", "does", "did", "not", "no", "once",
    "after", "before", "while", "until", "than", "as", "into", "onto",
    "over", "under", "only", "own", "same", "too", "very", "just", "now",
    "per", "via", "each", "other", "another", "every", "what", "which",
    "who", "how", "why", "where", "there", "here", "them", "they", "we",
    "you", "he", "she", "us", "me", "him", "her", "their", "about",
}
PRONOUN_SUBJECTS = {"it", "they", "this", "these", "he", "she", "we", "you"}

# Causal verbs, two tiers. Tier 1 = the strong causal verbs the task names
# plus the ones these walls use; tier 2 = weaker state verbs that sometimes
# carry an edge and sometimes only describe one object.
VERB_T1 = [
    "cause", "feed", "supply", "require", "prevent", "trip", "cut", "raise",
    "add", "draw", "compete", "weaken", "discharge", "protect", "split",
    "divide", "thin", "stop", "stall", "block", "limit", "choke", "dump",
    "melt", "blow", "break", "drag", "drop", "slow", "waste", "shave",
    "damage", "guard", "sacrifice", "clear", "reset", "open",
]
VERB_T2 = [
    "charge", "hold", "set", "share", "take", "fall", "fill", "store",
    "deliver", "manage", "regulate", "throttle", "grow", "age", "top",
    "give", "protect", "run",
]
IRREGULAR = {
    "took": "take", "taken": "take", "drew": "draw", "drawn": "draw",
    "fed": "feed", "held": "hold", "ran": "run", "blew": "blow",
    "blown": "blow", "broke": "break", "broken": "break", "gave": "give",
    "given": "give", "fell": "fall", "fallen": "fall", "cut": "cut",
    "split": "split", "set": "set", "shut": "shut", "put": "put",
    "meant": "mean",
}


# ---------------------------------------------------------------------------
# token + loose match helpers — same looseness as relationships._hit
# ---------------------------------------------------------------------------
def _tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def _stem(w):
    """Light morphological stem: one inflection suffix, gemination from
    ing/ed doubling, then a silent e. charges/charging/charger -> charg."""
    stripped = False
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[:-len(suf)]
            stripped = True
            break
    if stripped and len(w) >= 2 and w[-1] == w[-2] and w[-1] in "ttpgnmdb":
        w = w[:-1]                       # cutting -> cut, stopped -> stop
    if w.endswith("e") and len(w) >= 4:
        w = w[:-1]                       # charge -> charg, shade -> shad
    return w


def _canon(w):
    """batteri -> battery, capabiliti -> capability (plural i/y)."""
    return w[:-1] + "y" if w.endswith("i") and len(w) >= 4 else w


def _loose(t, k):
    """Word match: same stem, or shared 6-char head (batteri/battery).
    Tight enough that controller does not match the contribute family."""
    a, b = _canon(_stem(t)), _canon(_stem(k))
    return a == b or (len(a) >= 6 and len(b) >= 6 and a[:6] == b[:6])


def _verb_forms(stem):
    f = {stem, stem + "s", stem + "es", stem + "ed", stem + "ing"}
    if len(stem) >= 3 and stem[-1] not in "aeiou" and stem[-2] in "aeiou" \
            and stem[-3] not in "aeiou":
        f |= {stem + stem[-1] + "ed", stem + stem[-1] + "ing"}
    if stem.endswith("e"):
        f |= {stem[:-1] + "ing", stem[:-1] + "ed"}
    return f


VERB_TOKENS = {}
for _tier, _stems in ((1, VERB_T1),):
    for _s in _stems:
        for _f in _verb_forms(_s):
            VERB_TOKENS[_f] = (_tier, _s)
VERB_TOKENS.update({k: (1, v) for k, v in IRREGULAR.items()
                    if v in VERB_T1})
# tier-2 state verbs (charge/hold/set/take/run...) are deliberately NOT edge
# verbs: "the appliance charges" is a state. They stay listed for the
# honesty line but never mint a causal edge.


def first_verb(toks):
    """First tier-1 verb if the clause has one, else the first tier-2 verb.
    Returns (pos, stem, tier); tier-1 verbs are trusted causal verbs, tier-2
    can be a noun ("the charge controller") or a state, not an edge."""
    t1 = t2 = None
    for i, t in enumerate(toks):
        hit = VERB_TOKENS.get(t)
        if not hit:
            continue
        tier, stem = hit
        if tier == 1 and t1 is None:
            t1 = (i, stem, 1)
        if tier == 2 and t2 is None:
            t2 = (i, stem, 2)
    return t1 or t2 or (None, None, None)


# ---------------------------------------------------------------------------
# Node vocabulary. A node is the wall's address (object, action) — the same
# shape relationships.py edges use.
# ---------------------------------------------------------------------------
class Vocab:
    """Keyword index over wall nodes. Weight = specificity: multiword
    phrases carry their token count; a single word rare across the whole
    fleet (<= RARE_DF owner nodes) carries 3 and pins its box; a word every
    wall shares carries 1 and needs company to pass MIN_SCORE."""

    def __init__(self):
        self.kws = []                     # [node, seed, ktoks, weight]
        self.by_head = defaultdict(list)  # head4(first kw token) -> entries
        self._doc = defaultdict(set)      # kw -> fleet nodes owning it

    def add(self, node, seed, keyword):
        toks = [t for t in _tokens(keyword)
                if t not in STOP and not t.endswith("ly")]  # no adverbs
        if not toks:
            return
        self._doc[" ".join(toks)].add(node)
        e = [node, seed, toks, None]
        self.kws.append(e)
        self.by_head[toks[0][:4]].append(e)

    def finalize(self):
        for e in self.kws:
            node, seed, toks, _ = e
            key = " ".join(toks)
            if len(toks) > 1:
                e[3] = len(toks)
            else:
                rare = len(self._doc[key]) <= RARE_DF
                e[3] = 3 if rare else 1

    def detect(self, toks, skip_pos=None):
        """node -> (score, first_pos). Multiword keywords match as windows,
        skipping stopwords so "charge current" survives "charge the current".
        One keyword entry per node per stem — a node owning manage/manages/
        manager earns ONE hit for the clause token, not three. A match AT
        skip_pos (the clause's main verb) is ignored: the verb is not an
        object mention, and "the controller manages..." must not match a
        node just because it owns the word "manage"."""
        found = {}  # node -> {stem_key: (weight, pos)}
        for i, t in enumerate(toks):
            if i == skip_pos:
                continue
            for node, seed, ktoks, weight in self.by_head.get(t[:4], ()):
                if not _loose(t, ktoks[0]):
                    continue
                j = i
                ok = True
                for kt in ktoks[1:]:
                    if kt in STOP:
                        continue
                    j += 1
                    if j >= len(toks) or not _loose(toks[j], kt):
                        ok = False
                        break
                if not ok:
                    continue
                key = " ".join(_canon(_stem(x)) for x in ktoks)
                cur = found.setdefault(node, {})
                prev = cur.get(key)
                if prev is None:
                    cur[key] = (weight, i)
                else:
                    cur[key] = (max(prev[0], weight), min(prev[1], i))
        return {n: (sum(w for w, _ in kv.values()),
                    min(p for _, p in kv.values()))
                for n, kv in found.items()}


def load_vocab_and_patches():
    vocab = Vocab()
    patches = []  # (seed_name, node, signposts) in file order
    for path in SEEDS:
        seed_name = os.path.splitext(os.path.basename(path))[0].replace(
            ".seed", "")
        with open(path, encoding="utf-8") as f:
            seed = json.load(f)
        for p in seed.get("patches", []):
            node = (p["object"], p["action"])
            kws = set(p.get("object_keywords", [])) | \
                set(p.get("action_keywords", []))
            kws |= {t for t in _tokens(p["object"]) + _tokens(p["action"])
                    if t not in STOP}
            for kw in sorted(kws):
                vocab.add(node, seed_name, kw)
            patches.append((seed_name, node, p.get("signposts", [])))
    vocab.finalize()
    return vocab, patches


# ---------------------------------------------------------------------------
# Mining
# ---------------------------------------------------------------------------
def _clause_edges(vocab, node, seed_name, sp):
    """All edges one signpost proposes, each with a strength (how firmly
    both endpoints are pinned by the clause)."""
    toks = _tokens(sp)
    vpos, vstem, vtier = first_verb(toks)
    if vpos is None:
        return []
    # only a trusted tier-1 verb may black out its own position; a tier-2
    # "verb" may be a noun ("the charge controller") carrying an object name
    det = vocab.detect(toks, skip_pos=vpos if vtier == 1 else None)
    cands = {n: v for n, v in det.items() if v[0] >= MIN_SCORE}
    if node in det and node not in cands:
        cands[node] = det[node]          # topic floor: the wall's own box
    if not cands:
        return []
    if toks and toks[0] in PRONOUN_SUBJECTS:
        subject = node
    elif node in cands:
        subject = node                   # the wall speaks of its own box first
    else:
        subject = min(cands, key=lambda n: (cands[n][1], -cands[n][0]))
    others = sorted(
        (n for n in cands if n != subject),
        # the object zone: what the verb acts on sits after it. Candidates
        # mentioned after the verb outrank earlier co-mentions at equal score.
        key=lambda n: (0 if cands[n][1] > vpos else 1,
                       -cands[n][0], cands[n][1]),
    )[:MAX_OTHERS]
    out = []
    for dst in others:
        zone = 1 if cands[dst][1] > vpos else 0
        out.append({
            "src_domain": subject[0], "src_obj": subject[1],
            "dst_domain": dst[0], "dst_obj": dst[1],
            "relation": vstem, "condition": sp, "source_clause": sp,
            "_seed": seed_name, "_kind": "verb",
            "_strength": min(cands.get(subject, (1, 0))[0],
                             cands[dst][0]) + zone,
        })
    return out


def mine_verb_edges(vocab, patches):
    """Collect every proposal, rank per seed (strongest first), then take
    them round-robin across seeds so no wall monopolises the budget."""
    by_seed = defaultdict(list)
    order = {}                           # stable tie-break order
    for seed_name, node, signposts in patches:
        for k, sp in enumerate(signposts):
            for e in _clause_edges(vocab, node, seed_name, sp):
                order[id(e)] = len(order)
                by_seed[seed_name].append(e)
    ranked = {}
    for seed_name, cands in by_seed.items():
        cands.sort(key=lambda e: (-e["_strength"], order[id(e)]))
        seen = set()
        kept = 0
        rows = []
        for e in cands:
            if kept >= CAP_VERB_PER_SEED:
                break
            pair = frozenset([(e["src_domain"], e["src_obj"]),
                              (e["dst_domain"], e["dst_obj"])])
            if pair in seen:
                continue
            seen.add(pair)
            rows.append(e)
            kept += 1
        ranked[seed_name] = rows
    edges, seeded = [], list(ranked)
    seen = set()
    for round_i in range(CAP_VERB_PER_SEED):
        for s in seeded:
            if len(edges) >= CAP_VERB:
                return edges
            if round_i >= len(ranked[s]):
                continue
            e = ranked[s][round_i]
            pair = frozenset([(e["src_domain"], e["src_obj"]),
                              (e["dst_domain"], e["dst_obj"])])
            if pair in seen:
                continue            # two walls proposing the same pair: one edge
            seen.add(pair)
            edges.append(e)
    return edges


def mine(vocab, patches):
    """Causal verb edges first (budget CAP_VERB), then same-seed relates
    edges fill the rest of the cap, on pairs the verb pass did not take."""
    verb_edges = mine_verb_edges(vocab, patches)[:CAP_VERB]

    def pair_of(e):
        return frozenset([(e["src_domain"], e["src_obj"]),
                          (e["dst_domain"], e["dst_obj"])])

    seen_pair = {pair_of(e) for e in verb_edges}
    proposals = []
    by_seed = defaultdict(list)
    for seed_name, node, signposts in patches:
        for sp in signposts:
            toks = _tokens(sp)
            vpos, _, vtier = first_verb(toks)
            det = vocab.detect(toks, skip_pos=vpos if vtier == 1 else None)
            hits = sorted(
                (n for n, v in det.items()
                 if n != node and v[0] >= MIN_SCORE),
                key=lambda n: (-det[n][0], det[n][1]),
            )
            for dst in hits[:2]:         # strongest co-mentions per clause
                proposals.append({
                    "src_domain": node[0], "src_obj": node[1],
                    "dst_domain": dst[0], "dst_obj": dst[1],
                    "relation": "relates", "condition": sp,
                    "source_clause": sp,
                    "_seed": seed_name, "_kind": "relates",
                    "_strength": min(det[node][0] if node in det else 1,
                                     det[dst][0]),
                })
    proposals.sort(key=lambda e: (-e["_strength"]))
    relates_edges, per_seed = [], Counter()
    for e in proposals:
        if len(relates_edges) >= CAP_TOTAL - len(verb_edges):
            break
        if per_seed[e["_seed"]] >= CAP_RELATES_PER_SEED:
            continue
        p = pair_of(e)
        if p in seen_pair:
            continue
        seen_pair.add(p)
        relates_edges.append(e)
        per_seed[e["_seed"]] += 1

    return (verb_edges + relates_edges)[:CAP_TOTAL]


# ---------------------------------------------------------------------------
# Validation — does mining rediscover relationships.EDGES?
# ---------------------------------------------------------------------------
def validate(mined):
    hand = [(src, dst, rel, cond)
            for src, dst, rel, cond in relationships.EDGES]
    hand_pairs = [frozenset([(s[0], s[1]), (d[0], d[1])])
                  for s, d, _, _ in hand]
    hand_pair_set = set(hand_pairs)          # 15 edges -> 14 unique pairs

    mpairs = [frozenset([(e["src_domain"], e["src_obj"]),
                         (e["dst_domain"], e["dst_obj"])]) for e in mined]
    hits = [p in hand_pair_set for p in mpairs]

    in_world = [i for i, e in enumerate(mined)
                if e["src_domain"] in HAND_WORLD
                and e["dst_domain"] in HAND_WORLD]
    in_world_hits = sum(1 for i in in_world if hits[i])

    hit_by_pair = defaultdict(list)
    for i, h in enumerate(hits):
        if h:
            hit_by_pair[mpairs[i]].append(i)

    table = []
    for (src, dst, rel, cond), pair in zip(hand, hand_pairs):
        found = hit_by_pair.get(pair, [])
        table.append({
            "hand": f"{src[0]}.{src[1]} -{rel}-> {dst[0]}.{dst[1]}",
            "hit": bool(found),
            "by": [(mined[i]["relation"],
                    f"{mined[i]['src_domain']}.{mined[i]['src_obj']} -> "
                    f"{mined[i]['dst_domain']}.{mined[i]['dst_obj']}",
                    mined[i]["source_clause"]) for i in found[:2]],
        })

    return {
        "total": len(mined),
        "edge_precision": sum(hits) / len(hits) if hits else 0.0,
        "in_world_precision": (in_world_hits / len(in_world))
        if in_world else 0.0,
        "in_world_edges": len(in_world),
        "hand_edges": len(hand),
        "hand_pairs": len(hand_pair_set),
        "rediscovered": len({p for p in hand_pairs if p in set(mpairs)}),
        "table": table,
    }


def main():
    vocab, patches = load_vocab_and_patches()
    n_patches = len(patches)
    n_clauses = sum(len(s) for _, _, s in patches)
    mined = mine(vocab, patches)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        for e in mined:
            f.write(json.dumps(
                {k: e[k] for k in ("src_domain", "src_obj", "dst_domain",
                                   "dst_obj", "relation", "condition",
                                   "source_clause")},
                ensure_ascii=False) + "\n")

    v = validate(mined)
    hist = Counter(e["relation"] for e in mined if e["_kind"] == "verb")
    n_relates = sum(1 for e in mined if e["_kind"] == "relates")

    print("=== MORTAR edge miner — signposts in, edges out ===")
    print(f"[load] {len(SEEDS)} seeds | {n_patches} patches | "
          f"{n_clauses} signpost clauses | {len(vocab.kws)} keyword entries")
    print(f"[mine] {len(mined)} edges -> {os.path.relpath(OUT, HERE)} "
          f"(cap {CAP_TOTAL}) | {len(mined) - n_relates} causal verb edges, "
          f"{n_relates} relates edges")

    print("\n--- verb histogram (causal edges) ---")
    for verb, n in hist.most_common():
        print(f"  {verb:<12} {n}")

    print("\n--- validation vs relationships.EDGES (unordered object pairs) ---")
    print(f"[score] mined edges: {v['total']} | "
          f"{v['rediscovered']} of {v['hand_pairs']} unique hand pairs "
          f"rediscovered ({v['hand_edges']} hand edges) | "
          f"edge precision {v['edge_precision']:.0%} | "
          f"in-hand-world precision {v['in_world_precision']:.0%} "
          f"({v['in_world_edges']} edges in world)")

    print("\n--- rediscovery table ---")
    for row in v["table"]:
        mark = "HIT " if row["hit"] else "miss"
        print(f"  [{mark}] {row['hand']}")
        if row["hit"]:
            for rel, pair, clause in row["by"]:
                c = clause if len(clause) <= 88 else clause[:85] + "..."
                print(f"         <- {rel}: {pair}")
                print(f"            \"{c}\"")

    kinds = Counter(e["_seed"] for e in mined)
    print("\n--- per-seed yield ---")
    print("  " + ", ".join(f"{s}={n}" for s, n in kinds.most_common()))

    n_rel = n_relates
    print(f"\n[honest] precision is the honest part: {n_rel} of {len(mined)} "
          f"edges are relates co-mentions, not causation, and even the "
          f"{len(mined) - n_rel} causal edges inherit two ambiguities — the "
          f"verb itself (state verbs like \"the appliance charges\" or "
          f"\"the pack holds\" were excluded for exactly this reason, but "
          f"\"open\" can be a lid as easily as a breaker) and the actor "
          f"(each wall casts its own box as the subject, so direction is a "
          f"claim, not an extraction). Cross-wall name collisions "
          f"(battery / car battery / battery bank) stay unresolved. Every "
          f"mined edge is an unverified proposal carrying its clause as its "
          f"condition; the {v['rediscovered']}/{v['hand_pairs']} rediscovery "
          f"is what keyword-overlap mining actually sees without parsing.")


if __name__ == "__main__":
    main()
