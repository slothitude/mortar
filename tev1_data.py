"""tev1_data.py — generate the tev1 verifier decider's training corpus.

Reads the fleet READ-ONLY (import mortar), writes only:
  data/tev1_train.jsonl   (~6000 lines, random.Random(1234))
  data/tev1_val.jsonl     (~1200 lines, random.Random(5678))

Line shape: {"text", "domain", "object", "action", "label"}
Labels:
  gold         — real (object, action) pair held by one agent's wall
  wrong_action — real object of one wall, action that pair has NOWHERE
  no_wall      — object absent from every wall in the fleet (verified)

Splits share one global used-text set, so no exact text string can appear
in both train and val; the overlap is asserted again after write-back.
"""
import itertools
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mortar  # read-only

DATA_DIR = os.path.join(HERE, "data")
TRAIN_PATH = os.path.join(DATA_DIR, "tev1_train.jsonl")
VAL_PATH = os.path.join(DATA_DIR, "tev1_val.jsonl")

TRAIN_SEED, VAL_SEED = 1234, 5678
TRAIN_QUOTA = {"gold": 4200, "wrong_action": 900, "no_wall": 900}
VAL_QUOTA = {"gold": 840, "wrong_action": 180, "no_wall": 180}
SMALL_SHARE = 0.60          # share of gold/wrong quota for hand-authored walls
SMALL_MAX_PATCHES = 100     # an agent with more patches than this is "big"

# ---------------------------------------------------------------------------
# text helpers
# ---------------------------------------------------------------------------
EXTRA_STOP = {
    "need", "needs", "needed", "using", "used", "use", "make", "makes", "making",
    "take", "takes", "taking", "keep", "keeps", "keeping", "well", "also", "just",
    "like", "then", "when", "will", "your", "them", "they", "this", "that",
    "these", "those", "have", "having", "should", "would", "before", "after",
    "into", "onto", "over", "under", "about", "from", "must", "each", "every",
    "because", "while", "until", "once", "give", "gives", "given", "withins",
}
STOP = mortar.STOPWORDS | EXTRA_STOP


def ing(w):
    if w.endswith("ie"):
        return w[:-2] + "ying"
    if w.endswith("e") and not w.endswith("ee"):
        return w[:-1] + "ing"
    return w + "ing"


def ed(w):
    if w.endswith("e"):
        return w + "d"
    if w.endswith("y") and len(w) > 1 and w[-2] not in "aeiou":
        return w[:-1] + "ied"
    return w + "ed"


def dedupe(seq):
    seen, out = set(), []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def content_words(texts, exclude=()):
    """Content words (len>=4, non-stopword) from a list of phrases."""
    bad = set()
    for w in exclude:
        bad.update(w.lower().split())
    words = []
    for t in texts:
        for w in re.findall(r"[a-z]+", t.lower()):
            if len(w) >= 4 and w not in STOP and w not in bad:
                words.append(w)
    return dedupe(words)


# ---------------------------------------------------------------------------
# gold — paraphrase asks over each agent's own patches
# ---------------------------------------------------------------------------
ACTION_TEMPLATES = [
    "how do I {act} the {obj}?",
    "how do you {act} a {obj}?",
    "how to {act} the {obj}",
    "what's the best way to {act} the {obj}?",
    "any tips for {ing} the {obj}?",
    "need to {act} the {obj} before the weekend",
    "I need to {act} the {obj}",
    "the {obj} needs {ing}",
    "the {obj} really needs {ing}",
    "the {obj} badly needs {ing}",
    "the {obj} needs to be {ed}",
    "the {obj} should be {ed} soon",
]
KW_TEMPLATES_1 = [
    "my {obj} is {sym}",
    "my {obj} has gone {sym}",
    "the {obj} is {sym}",
    "I think my {obj} is {sym}",
    "my {obj} looks {sym}",
]
KW_TEMPLATES_2 = [
    "my {obj} is showing {s1} and {s2} signs",
    "my {obj} has {s1} and {s2} problems",
    "my {obj} keeps showing {s1} and {s2} symptoms",
]
SP_TEMPLATES_1 = [
    "my {obj} is showing {sym} signs",
    "my {obj} has {sym} trouble",
    "the {obj} keeps having {sym} problems",
    "my {obj} is giving me {sym} grief",
    "my {obj} has a {sym} issue",
]
MIX_TEMPLATES = [
    "my {obj} is {sym} — how do I {act} it?",
    "the {obj} is {sym}, does it need {ing}?",
    "{sym} on my {obj}, what's the fix?",
]
PER_FRAME_CAP = 12   # bound per-template symptom variants


def gold_candidates_for_patch(patch):
    """All distinct paraphrase texts for one patch (deterministic order)."""
    obj, act = patch["object"], patch["action"]
    kws = dedupe(
        k.lower()
        for k in patch.get("object_keywords", []) + patch.get("action_keywords", [])
        if k.lower() not in obj.lower() and k.lower() != act.lower() and k.isalpha()
        and len(k) >= 3
    )
    sps = content_words(patch["signposts"], exclude=(obj, act))[:PER_FRAME_CAP]
    out = []
    for t in ACTION_TEMPLATES:
        out.append(t.format(obj=obj, act=act, ing=ing(act), ed=ed(act)))
    for k in kws[:PER_FRAME_CAP]:
        for t in KW_TEMPLATES_1:
            out.append(t.format(obj=obj, sym=k))
        for t in MIX_TEMPLATES:
            out.append(t.format(obj=obj, sym=k, act=act, ing=ing(act)))
    for s1, s2 in list(itertools.combinations(kws, 2))[: PER_FRAME_CAP // 2]:
        for t in KW_TEMPLATES_2:
            out.append(t.format(obj=obj, s1=s1, s2=s2))
    for s in sps:
        for t in SP_TEMPLATES_1:
            out.append(t.format(obj=obj, sym=s))
    return dedupe(out)


# ---------------------------------------------------------------------------
# wrong_action — real object, action that pair has nowhere in the fleet
# ---------------------------------------------------------------------------
WRONG_TEMPLATES = [
    "how do I {act} the {obj}?",
    "the {obj} needs {ing}",
    "the {obj} needs to be {ed}",
    "need to {act} the {obj}",
    "any tips for {ing} the {obj}?",
]
GENERIC_ACTIONS = [
    "clean", "fix", "repair", "replace", "charge", "refill", "service", "reset",
    "upgrade", "paint", "polish", "lubricate", "calibrate", "inspect", "restart",
    "rewire", "restring", "retune", "recharge", "repaint", "resole", "restring",
    "sharpen", "descale", "defrost", "unclog", "degvermin", "rehang", "refuel",
    "recalibrate", "overhaul", "winterize", "refinish", "reupholster", "respray",
]


def wrong_actions_for(agent, fleet, pair_index):
    """Action words that are plausible but never pair with this agent's objects."""
    own_acts = sorted({a for _, a in agent.pairs})
    other_acts = sorted({a for ag in fleet.agents for _, a in ag.pairs if ag is not agent})
    pool = dedupe(own_acts + other_acts + GENERIC_ACTIONS)
    out = []
    for obj in sorted({o for o, _ in agent.pairs}):
        for act in pool:
            if (obj, act) in pair_index:      # exists in SOME wall -> not a wrong
                continue
            out.append((obj, act))
    return out


# ---------------------------------------------------------------------------
# no_wall — objects verified absent from every wall and every keyword
# ---------------------------------------------------------------------------
FOREIGN_CANDIDATES = [
    # verified absent from every wall AND every keyword (verify_foreign drops
    # anything sharing a word with the fleet: boat, toaster, tent, camera,
    # printer, dog... are all real walls, and spaceship/motorbike/surfboard
    # substring-collide with fleet keywords like space/bike/board).
    "drone", "kayak", "projector", "telescope", "esky", "umbrella", "crutches",
    "hearing aid", "sauna", "windmill", "trampoline", "greenhouse",
    "marimba", "didgeridoo", "harpsichord", "pogo stick", "submarine",
    "zeppelin", "blimp", "carousel", "roller coaster", "snowmobile",
    "curling stone", "cricket bat", "boomerang", "theremin", "stylophone",
    "kazoo", "ukulele", "mandolin", "banjo", "tuba", "trombone", "saxophone",
    "cello", "flute", "oboe", "clarinet", "xylophone", "maracas", "bongos",
    "sitar", "zither", "slide rule", "abacus", "adding machine", "pizza stone",
    "bamboo steamer", "tagine", "paella pan", "nutcracker", "possum box",
    "bee hive", "worm farm", "yabby trap", "crab pot", "crab trap",
    "hot air balloon", "gondola", "funicular", "hydrofoil", "kaleidoscope",
    "pinball machine", "claw machine", "jukebox", "pinata", "hula hoop",
    "slackline", "tightrope", "trapeze", "segway", "vintage radio",
    "paddle steamer", "ice rink", "see saw", "obstacle course",
    "rock climbing wall", "skating rink", "golf cart", "moped", "rickshaw",
    "jet ski trailer", "seaplane", "glider plane", "helicopter pad",
    "submarine hatch", "satellite dish", "wind sock", "observatory",
    "green wall", "koi pond", "orchid house", "mushroom farm", "float tank",
]
FOREIGN_ACTIONS = [
    "clean", "repair", "service", "recharge", "repaint", "calibrate", "upgrade",
    "refuel", "restock", "resurface", "reassemble", "restring", "rewire",
    "realign", "reprogram", "rebalance", "renovate", "refit", "relaunch",
    "retrofit", "debug", "recalibrate", "rehome", "reinforce", "rewick",
]
FOREIGN_SYMPTOMS = [
    "broken", "dead", "noisy", "leaking", "wobbling", "jammed", "frozen",
    "smoking", "overheating", "stuck", "rattling", "flickering", "squeaking",
    "scratched", "cracked", "rusty", "stained", "loose", "bent", "seized",
    "worn out", "clogged", "backwards", "silent", "flooding",
]
FOREIGN_TEMPLATES_ACT = [
    "the {obj} needs {ing}",
    "how do I {act} the {obj}?",
    "the {obj} needs to be {ed}",
    "need to {act} the {obj} this weekend",
]
FOREIGN_TEMPLATES_SYM = [
    "my {obj} is {sym}",
    "the {obj} is {sym} and I don't know what to do",
    "my {obj} keeps coming up {sym}",
]


def verify_foreign(cands, fleet):
    """Keep candidates whose name (and any word of it) touches no wall at all."""
    obj_words, kw_words = set(), set()
    for ag in fleet.agents:
        for p in ag.seed["patches"]:
            for w in p["object"].lower().split():
                obj_words.add(w)
            for k in p.get("object_keywords", []) + p.get("action_keywords", []):
                k = k.lower().strip()
                if len(k) >= 4:
                    kw_words.add(k)
                    for w in k.split():
                        if len(w) >= 4:
                            kw_words.add(w)
    ok = []
    for c in cands:
        cl = c.lower()
        words = cl.split()
        if any(w in obj_words for w in words):
            continue
        if any((k in cl or cl in k) for k in kw_words):
            continue
        ok.append(c)
    return ok


def wall_free(text, fleet):
    """True when no agent's object name or object keyword appears in text."""
    t = text.lower()
    for ag in fleet.agents:
        for p in ag.seed["patches"]:
            obj = p["object"].lower()
            if len(obj) >= 3 and obj in t:
                return False
            for k in p.get("object_keywords", []):
                k = k.lower().strip()
                if len(k) >= 4 and k in t:
                    return False
    return True


FLEET_MATCH_WORDS = []  # set by build_lines: object names (>=3) + object keywords (>=4)


def wall_free_text(text):
    t = text.lower()
    return not any(w in t for w in FLEET_MATCH_WORDS)


def would_answer_gold(text, fleet):
    """True when some agent's keyword decider resolves this text to a real pair."""
    for ag in fleet.agents:
        r = ag.decide(text)
        if r and r[0] != "nowall" and (r[0], r[1]) in ag.pairs:
            return True
    return False


# ---------------------------------------------------------------------------
# quota helpers — split a quota between small and big agents
# ---------------------------------------------------------------------------
def split_quota(total, n_small, n_big):
    small = int(total * SMALL_SHARE)
    big = total - small
    if n_big == 0:
        return [total // n_small + (1 if i < total % n_small else 0) for i in range(n_small)], []
    base, rem = divmod(small, n_small)
    small_q = [base + (1 if i < rem else 0) for i in range(n_small)]
    return small_q, [big]


def round_robin_take(pools, quota, rng, used, label, domain_of, extra, check=None):
    """Even-coverage sampling: one candidate per pool per round until quota.
    check(text) -> True rejects a candidate lazily (only consumed ones)."""
    got = []
    order = list(range(len(pools)))
    idx = [0] * len(pools)
    rng.shuffle(order)
    while len(got) < quota and any(idx[i] < len(pools[i]) for i in order):
        for i in order:
            if len(got) >= quota:
                break
            while idx[i] < len(pools[i]):
                cand = pools[i][idx[i]]
                idx[i] += 1
                text = cand["text"]
                if text in used:
                    continue
                if cand.get("reject") or (check and check(text)):
                    continue
                used.add(text)
                line = {"text": text, "domain": domain_of, "label": label}
                line.update(extra(cand))
                got.append(line)
                break
    return got


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------
def build_lines(fleet, rng, quotas, used, split_name):
    global FLEET_MATCH_WORDS
    pair_index = {}
    for ag in fleet.agents:
        for pair in ag.pairs:
            pair_index[pair] = ag.domain
    FLEET_MATCH_WORDS = sorted(
        {
            w.lower().strip()
            for ag in fleet.agents
            for p in ag.seed["patches"]
            for w in [p["object"]] + p.get("object_keywords", [])
            if len(w.strip()) >= (4 if w in p.get("object_keywords", []) else 3)
        }
    )

    small = [ag for ag in fleet.agents if len(ag.seed["patches"]) <= SMALL_MAX_PATCHES]
    big = [ag for ag in fleet.agents if len(ag.seed["patches"]) > SMALL_MAX_PATCHES]
    lines = []

    def report(kind, n):
        print(f"  [{split_name}] {kind}: {n}")

    # ---- gold ----
    small_q, big_q = split_quota(quotas["gold"], len(small), len(big))
    for ag, q in list(zip(small, small_q)) + list(zip(big, big_q)):
        pools = []
        for patch in ag.seed["patches"]:
            cand = [{"text": t, "patch": patch} for t in gold_candidates_for_patch(patch)]
            rng.shuffle(cand)
            pools.append(cand)
        take = round_robin_take(
            pools, q, rng, used, "gold", ag.domain,
            lambda c: {"object": c["patch"]["object"], "action": c["patch"]["action"]},
        )
        lines.extend(take)
    report("gold", sum(1 for l in lines if l["label"] == "gold"))

    # ---- wrong_action ----
    small_q, big_q = split_quota(quotas["wrong_action"], len(small), len(big))
    for ag, q in list(zip(small, small_q)) + list(zip(big, big_q)):
        pool = []
        for obj, act in wrong_actions_for(ag, fleet, pair_index):
            for t in WRONG_TEMPLATES:
                text = t.format(obj=obj, act=act, ing=ing(act), ed=ed(act))
                pool.append({"text": text, "object": obj, "action": act})
        rng.shuffle(pool)
        take = round_robin_take(
            [pool], q, rng, used, "wrong_action", ag.domain,
            lambda c: {"object": c["object"], "action": c["action"]},
            check=lambda text: would_answer_gold(text, fleet),
        )
        lines.extend(take)
    report("wrong_action", sum(1 for l in lines if l["label"] == "wrong_action"))

    # ---- no_wall ----
    foreign = verify_foreign(FOREIGN_CANDIDATES, fleet)
    if len(foreign) < 40:
        raise SystemExit(f"only {len(foreign)} foreign objects verified; need 40+")
    pool = []
    for obj in foreign:
        for act in FOREIGN_ACTIONS:
            for t in FOREIGN_TEMPLATES_ACT:
                text = t.format(obj=obj, act=act, ing=ing(act), ed=ed(act))
                pool.append({"text": text, "object": obj, "action": act})
        for sym in FOREIGN_SYMPTOMS:
            for t in FOREIGN_TEMPLATES_SYM:
                text = t.format(obj=obj, sym=sym)
                pool.append({"text": text, "object": obj, "action": None})
    rng.shuffle(pool)
    take = round_robin_take(
        [pool], quotas["no_wall"], rng, used, "no_wall", None,
        lambda c: {"object": c["object"], "action": c["action"]},
        check=lambda text: not wall_free_text(text),
    )
    lines.extend(take)
    report("no_wall", sum(1 for l in lines if l["label"] == "no_wall"))

    return lines


def write_jsonl(path, lines):
    with open(path, "w", encoding="utf-8") as f:
        for line in lines:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")


def main():
    fleet = mortar.Fleet()
    os.makedirs(DATA_DIR, exist_ok=True)

    used = set()  # global across both splits — guarantees zero overlap
    train = build_lines(fleet, random.Random(TRAIN_SEED), TRAIN_QUOTA, used, "train")
    val = build_lines(fleet, random.Random(VAL_SEED), VAL_QUOTA, used, "val")

    write_jsonl(TRAIN_PATH, train)
    write_jsonl(VAL_PATH, val)

    # ---- validate from the written files ----
    def load(path):
        with open(path, encoding="utf-8") as f:
            return [json.loads(l) for l in f]

    tr, va = load(TRAIN_PATH), load(VAL_PATH)
    tr_texts = [l["text"] for l in tr]
    va_texts = [l["text"] for l in va]
    overlap = set(tr_texts) & set(va_texts)
    assert not overlap, f"{len(overlap)} texts overlap between splits"
    assert len(tr_texts) == len(set(tr_texts)), "duplicate texts inside train"
    assert len(va_texts) == len(set(va_texts)), "duplicate texts inside val"

    print(f"\n[written] {TRAIN_PATH} ({len(tr)} lines)")
    print(f"[written] {VAL_PATH} ({len(va)} lines)")
    print(f"[overlap] train x val = {len(overlap)} texts  ->  CLEAN")

    for name, rows in (("train", tr), ("val", va)):
        counts = {}
        for l in rows:
            counts[l["label"]] = counts.get(l["label"], 0) + 1
        print(f"[counts] {name}: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))

    print("\n[samples — 5 from train]")
    for l in random.Random(VAL_SEED).sample(tr, 5):
        print(" ", json.dumps(l, ensure_ascii=False))


if __name__ == "__main__":
    main()
