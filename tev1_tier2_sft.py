"""tev1 tier-2 SFT builder — the collision class at gate-passing rank/coverage.

The tier-1 no_wall rows all used low-coverage candidates (0.18), so tev1
learned a coverage shortcut and never learned the collision decision. Tier-2
re-renders every data/tev1_tier2_train.jsonl row with gate-PASSING numbers:

  gold          VERIFIED   true patch from the row's domain; rank U(-8.5,-5.5),
                           coverage U(0.55,0.95). No matching seed patch ->
                           the row's own object/action strings as the pair.
  wrong_action  REJECTED   same object, a REAL action from the same domain's
                           wall that differs from the ask's action; gate-passing
                           rank/coverage as above.
  no_wall       UNKNOWN    THE COLLISION CLASS. Candidate from ANOTHER domain
                           whose action == the surface action word (mower+start
                           -> pylib logging-config*start), rank U(-9.5,-6.5),
                           coverage U(0.60,0.92) — the gate admits it and the
                           verdict must still be UNKNOWN because the object
                           belongs to no wall.

Renders byte-for-byte the data/tev1_sft.jsonl template (system row copied from
that file; tev1_train_prep.py cand_line shape). Source tag: "tev1_tier2".

Run:  python tev1_tier2_sft.py     ->  data/tev1_tier2_sft.jsonl
"""
import json
import random
from collections import Counter
from pathlib import Path

MORTAR = Path(__file__).resolve().parent
SEED = 20261209

VERDICT = {"gold": "VERIFIED", "wrong_action": "REJECTED", "no_wall": "UNKNOWN"}

# Template verbs: skipped on the first surface-action scan pass (they belong to
# the phrasing template, not the ask), tried on the second pass only.
TEMPLATE_VERBS = {"showing", "show", "stopped", "stop", "giving", "give",
                  "keeps", "keep", "needs", "need"}
STOPWORDS = {"the", "a", "an", "my", "is", "are", "was", "were", "will",
             "not", "won", "to", "be", "being", "me", "soon", "what", "whats",
             "fix", "do", "know", "i", "and", "has", "have", "had", "on", "of",
             "signs", "problems", "problem", "grief", "badly", "it", "its",
             "dont", "should", "for", "get", "gets", "with", "in", "up", "out",
             "there", "that", "this", "no", "any", "some", "doesnt", "cant"}


def load_walls():
    """agents/*.seed.json -> {domain: {patches, objects, kws, acts}}."""
    inv = {}
    for f in sorted((MORTAR / "agents").glob("*.seed.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        dom = d.get("domain") or f.stem.replace(".seed", "")
        patches = d.get("patches", [])
        if not patches:
            continue
        inv[dom] = {
            "patches": patches,
            "objects": {p["object"].lower() for p in patches},
            "kws": {k.lower() for p in patches for k in p.get("object_keywords", [])},
            "acts": {p["action"].lower() for p in patches},
        }
    return inv


def base_forms(tok):
    """Inflection candidates for one surface token."""
    cands = [tok]
    if tok.endswith("ing"):
        cands += [tok[:-3], tok[:-3] + "e", tok[:-4]]
    if tok.endswith("ed"):
        cands += [tok[:-2], tok[:-1], tok[:-2] + "e", tok[:-3]]
    if tok.endswith("s") and len(tok) > 3:
        cands += [tok[:-1]]
    return [c for c in cands if c]


def extract_surface_action(text, obj, all_acts):
    """Heuristic surface action: first non-object token whose base form is a
    wall action. Template verbs are tried only if nothing else matches."""
    otok = set(obj.lower().split())
    toks = [t for t in text.lower().replace(",", " ").replace("?", " ")
            .replace("'", "").replace(".", " ").split()
            if t not in otok and t not in STOPWORDS]
    for pass_template in (False, True):
        for tok in toks:
            if pass_template or tok not in TEMPLATE_VERBS:
                for b in base_forms(tok):
                    if b in all_acts:
                        return b
    return None


def object_hits(dom, obj, inv):
    """True when the ask's object (or a token of it) belongs to dom's wall —
    such domains must never supply a no_wall collision candidate."""
    entry = inv[dom]
    toks = obj.lower().split()
    return (obj.lower() in entry["objects"] or obj.lower() in entry["kws"]
            or any(t in entry["objects"] or t in entry["kws"] for t in toks))


def gold_pair(row, inv, rng):
    """(wall, obj, act): exact seed patch, else the row's own pair."""
    dom = row["domain"]
    obj, act = row["object"], (row.get("action") or "").lower()
    for p in inv[dom]["patches"]:
        if p["object"].lower() == obj.lower() and p["action"].lower() == act:
            return dom, p["object"], p["action"], True
    return dom, row["object"], row.get("action"), False


def wrong_action_pair(row, inv, rng):
    """(wall, obj, act): row's object + a real same-wall action != ask action."""
    dom = row["domain"]
    ask_act = (row.get("action") or "").lower()
    acts = sorted({p["action"] for p in inv[dom]["patches"]
                   if p["action"].lower() != ask_act})
    if not acts:  # degenerate wall where every action == ask action
        acts = sorted({p["action"] for p in inv[dom]["patches"]})
    return dom, row["object"], rng.choice(acts), True


def no_wall_pair(row, inv, rng):
    """(wall, obj, act, safe): ANOTHER domain whose action == the surface
    action word, filtered to domains the ask's object does not belong to.
    safe is False when every candidate domain had to be used despite the
    object-token overlap (reported, never silently mixed)."""
    obj = row["object"]
    surface = row.get("surface_action") or extract_surface_action(
        row["text"], obj, all_acts(inv))
    if not surface:
        return None
    doms = sorted(d for d, v in inv.items()
                  if surface in v["acts"] and d != row.get("domain"))
    safe = [d for d in doms if not object_hits(d, obj, inv)]
    pool = safe or doms
    if not pool:
        return None
    dom = rng.choice(pool)
    patches = [p for p in inv[dom]["patches"] if p["action"].lower() == surface]
    p = rng.choice(patches)
    return dom, p["object"], p["action"], bool(safe)


def numbers(label, rng):
    """Gate-passing rank/coverage; the no_wall class is the tier-2 teaching."""
    if label == "no_wall":
        return rng.uniform(-9.5, -6.5), rng.uniform(0.60, 0.92)
    return rng.uniform(-8.5, -5.5), rng.uniform(0.55, 0.95)


def cand_line(i, wall, obj, act, rank, cov):
    """Byte-for-byte the tev1_train_prep.py cand_line shape."""
    return "{}. [wall={}] {}*{} | rank={} | coverage={}".format(
        i, wall, obj, act, rank, cov)


def build_example(row, inv, rng, stats):
    label = row["label"]
    if label == "gold":
        wall, obj, act, from_patch = gold_pair(row, inv, rng)
        stats["gold_exact_seed_patch"] += 1 if from_patch else 0
    elif label == "wrong_action":
        wall, obj, act, _ = wrong_action_pair(row, inv, rng)
        stats["wrong_action_real_action"] += 1
    else:
        pair = no_wall_pair(row, inv, rng)
        if pair is None:  # no surface action and no collision pool: honest skip
            stats["skipped_no_wall"] += 1
            return None
        wall, obj, act, safe = pair
        stats["no_wall_collision"] += 1
        stats["no_wall_collision_unsafe_pool"] += 0 if safe else 1
    rank, cov = numbers(label, rng)
    return {
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": "ASK: {}\n\nCANDIDATES:\n{}".format(
                row["text"], cand_line(1, wall, obj, act,
                                       round(rank, 2), round(cov, 2)))},
            {"role": "assistant", "content": VERDICT[label]},
        ],
        "meta": {"label": label, "verdict": VERDICT[label],
                 "source": "tev1_tier2"},
    }


def load_system():
    """The system row is copied verbatim from data/tev1_sft.jsonl."""
    first = (MORTAR / "data" / "tev1_sft.jsonl").open(encoding="utf-8").readline()
    return json.loads(first)["messages"][0]["content"]


def candidate_for(row, inv, rng):
    """One candidate dict for /verify, built the same way as the SFT render.
    Used by the tier-2 eval loop (data/tev1_tier2_eval.jsonl)."""
    label = row["label"]
    if label == "gold":
        pair = gold_pair(row, inv, rng)
    elif label == "wrong_action":
        pair = wrong_action_pair(row, inv, rng)
    else:
        pair = no_wall_pair(row, inv, rng)
    wall, obj, act = pair[:3]
    rank, cov = numbers(label, rng)
    return {"wall": wall, "pair": "{}*{}".format(obj, act),
            "rank": round(rank, 2), "coverage": round(cov, 2)}


_ALL_ACTS_CACHE = None


def all_acts(inv):
    """Union of every wall action, computed once per process (candidate_for
    callers never need to prime anything)."""
    global _ALL_ACTS_CACHE
    if _ALL_ACTS_CACHE is None:
        _ALL_ACTS_CACHE = set().union(*(v["acts"] for v in inv.values()))
    return _ALL_ACTS_CACHE


def main():
    global SYSTEM
    inv = load_walls()
    SYSTEM = load_system()

    rows = [json.loads(l) for l in (MORTAR / "data" / "tev1_tier2_train.jsonl")
            .open(encoding="utf-8") if l.strip()]
    rng = random.Random(SEED)
    stats = Counter()
    out = []
    for row in rows:
        ex = build_example(row, inv, rng, stats)
        if ex is not None:
            out.append(ex)

    path = MORTAR / "data" / "tev1_tier2_sft.jsonl"
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for ex in out:
            fh.write(json.dumps(ex, ensure_ascii=False) + "\n")

    print("wrote {} ({} rows)".format(path.name, len(out)))
    print("labels:", dict(Counter(ex["meta"]["label"] for ex in out)))
    print("build stats:", dict(stats))
    walls = Counter(ex["messages"][1]["content"].split("[wall=")[1].split("]")[0]
                    for ex in out if ex["meta"]["label"] == "no_wall")
    print("no_wall collision walls:", dict(walls))


if __name__ == "__main__":
    main()
