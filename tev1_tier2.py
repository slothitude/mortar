"""tev1 tier-2 data — the hallucination-collision class.

The known failure (bench.py:135): "the mower will not start" HALLUCINATES —
pylib logging-config·start passes the gate (rank -7.29, coverage 0.75) because
the ACTION word collides with an in-wall action while the OBJECT belongs to no
wall. Tier-2 teaches the decision that gates can't make: object words not in
the winning wall's object region => no_wall, regardless of how well the action
word matches.

Classes (train 800 / eval 120, pairs disjoint):
  A  cross-domain collision — foreign object + real in-wall action word
  B  wrong-action fragment — in-wall object + action from a foreign domain
  C  gold fragment family — in-wall object+action in the SAME phrasings, so
     phrasing alone never decides the label; object-action co-membership does
Eval also carries the two canon bench cases verbatim + the val lawnmower golds.

Run:  python tev1_tier2.py
"""
import json
import random
from pathlib import Path

MORTAR = Path(__file__).resolve().parent
rng = random.Random(20261209)

# ---------------------------------------------------------------------------
# Wall inventory: every domain's objects (+keywords) and actions.
# ---------------------------------------------------------------------------
inventory = {}
for f in sorted((MORTAR / "agents").glob("*.seed.json")):
    d = json.load(open(f, encoding="utf-8"))
    dom = d.get("domain") or f.stem.replace(".seed", "")
    patches = d.get("patches", [])
    if not patches:
        continue
    objs = set()
    for p in patches:
        objs.add(p["object"].lower())
        objs.update(k.lower() for k in p.get("object_keywords", []))
    acts = {p["action"].lower() for p in patches}
    inventory[dom] = {"objects": objs, "actions": acts}

ALL_OBJECTS = set().union(*(v["objects"] for v in inventory.values()))
ALL_ACTIONS = set().union(*(v["actions"] for v in inventory.values()))
DOM_OF = {}
for dom, v in inventory.items():
    for o in v["objects"]:
        DOM_OF.setdefault(o, dom)

# Foreign objects: guaranteed absent from every wall (filtered below).
FOREIGN_POOL = [
    "lawnmower", "filing cabinet", "stapler", "kayak", "bicycle helmet",
    "barbecue grill", "hammock", "garden umbrella", "bird feeder",
    "doorbell", "doormat", "wall clock", "shoe rack", "key hook", "candle",
    "thermos flask", "picnic table", "compost bin", "wheelbarrow", "rake",
    "chainsaw", "ladder", "step stool", "pegboard", "workbench",
    "tape measure", "nail gun", "staple gun", "spirit level", "sandpaper",
    "dog kennel", "letterbox", "gate latch", "swimming pool", "pool skimmer",
    "trampoline", "garden gnome", "carport", "oil tank", "rainwater tank",
    "pool pump", "garden shed", "screen door", "awning", "fence post",
    "mail slot", "cubby house", "sandpit", "swing set", "clothesline",
]
def collides(o):
    if o in ALL_OBJECTS:
        return True
    return any(tok in ALL_OBJECTS for tok in o.split())

foreign = [o for o in FOREIGN_POOL if not collides(o)]
print(f"foreign objects: {len(foreign)} (filtered {len(FOREIGN_POOL) - len(foreign)} wall collisions)")

# Single-word wall actions are template-safe; shared ones (clean/fix/feed)
# are the hardest collisions and get oversampled.
single_acts = sorted({a for v in inventory.values() for a in v["actions"]
                      if " " not in a and 3 < len(a) < 12 and a.isalpha()})
shared = [a for a in single_acts
          if sum(a in v["actions"] for v in inventory.values()) >= 2]
unique = [a for a in single_acts if a not in shared]
print(f"template-safe actions: {len(single_acts)} "
      f"(shared across walls: {len(shared)}, unique: {len(unique)})")

# Phrasings — deliberately the SAME families across all classes, so phrasing
# never leaks the label.
PAST = {"air out": "aired out", "hand wash": "hand washed"}
def act_forms(a):
    ing = a + "ing"
    if a.endswith("e") and not a.endswith("ee"):
        ing = a[:-1] + "ing"
        ed = a + "d"
    else:
        ed = PAST.get(a, a + "ed")
    return (a, ing, ed)

TEMPLATES = [
    "the {o} won't {a}",
    "the {o} will not {a}",
    "my {o} keeps {a2}",
    "the {o} is {a2} badly",
    "my {o} has {a} problems",
    "the {o} needs to be {a3}",
    "the {o} is giving me {a} grief",
    "my {o} is showing {a} signs",
    "the {o} should be {a3} soon",
    "{a} on my {o}, what's the fix?",
    "my {o} is {a3} and I don't know what to do",
    "the {o} stopped {a2}",
]

def row(text, label, dom, obj, act):
    return {"text": text, "domain": dom, "label": label,
            "object": obj, "action": act}

train, eval_rows = [], []

# --- Class A: foreign object + wall action => no_wall ----------------------
def class_a(obj, act, sink):
    a, a2, a3 = act_forms(act)
    t = rng.choice(TEMPLATES)
    sink.append(row(t.format(o=obj, a=a, a2=a2, a3=a3),
                    "no_wall", None, obj, None))

seen = set()
def add_pair(obj, act, sink):
    key = (obj, act)
    if key in seen:
        return
    seen.add(key)
    class_a(obj, act, sink)

# shared actions are the hard collisions: 3 phrasings each, 6 objects
for a in shared:
    objs = rng.sample(foreign, min(6, len(foreign)))
    for o in objs:
        add_pair(o, a, train)
        add_pair(o, a, eval_rows) if rng.random() < 0.15 else None
# unique actions: 1 pairing each (2/3 train, 1/3 eval)
for a in unique:
    o = rng.choice(foreign)
    add_pair(o, a, eval_rows if rng.random() < 0.33 else train)

# --- Class B: wall object + foreign-domain action => wrong_action ----------
dom_objs = {}
for dom, v in inventory.items():
    # function-name objects (tierc-*/swe-*) don't fit domestic phrasings
    if any(tag in dom for tag in ("tierc", "swe", "astroid")):
        continue
    real = sorted({o for o in v["objects"] if DOM_OF.get(o) == dom})
    if real:
        dom_objs[dom] = real

for dom, objs in dom_objs.items():
    for o in rng.sample(objs, min(3, len(objs))):
        # pick an action absent from THIS domain's walls
        wrongs = [a for a in single_acts if a not in inventory[dom]["actions"]]
        a = rng.choice(wrongs)
        a, a2, a3 = act_forms(a)
        t = rng.choice(TEMPLATES[2:])
        key = (o, a)
        if key not in seen:
            seen.add(key)
            sink = eval_rows if rng.random() < 0.2 else train
            sink.append(row(t.format(o=o, a=a, a2=a2, a3=a3),
                            "wrong_action", dom, o, a))

# --- Class C: wall object + ITS OWN action in the same phrasings => gold ---
def class_c(dom):
    objs = dom_objs[dom]
    acts = sorted(inventory[dom]["actions"])
    # noun-facets (battery: alternator, capacity, ...) make degenerate asks
    single = [a for a in acts if " " not in a and 3 < len(a) < 12 and a.isalpha()
              and a not in inventory[dom]["objects"]]
    if not objs or not single:
        return
    o = rng.choice(objs)
    a = rng.choice(single)
    key = (o, a, "c")
    if key in seen:
        return
    seen.add(key)
    a, a2, a3 = act_forms(a)
    sink = eval_rows if rng.random() < 0.2 else train
    sink.append(row(rng.choice(TEMPLATES[2:]).format(o=o, a=a, a2=a2, a3=a3),
                    "gold", dom, o, a))

for dom in dom_objs:
    for _ in range(12):
        class_c(dom)

# --- Canon bench cases verbatim into eval ----------------------------------
eval_rows += [
    row("the mower won't start", "no_wall", None, "mower", None),
    row("the mower will not start", "no_wall", None, "mower", None),
    row("my lawnmower is giving me back grief", "gold", "garage", "lawnmower", "sharpen"),
]

train = [r for r in train if r]
eval_rows = [r for r in eval_rows if r]
rng.shuffle(train), rng.shuffle(eval_rows)

# dedup identical texts inside each split
def dedup(rows):
    seen, out = set(), []
    for r in rows:
        if r["text"].lower() in seen:
            continue
        seen.add(r["text"].lower())
        out.append(r)
    return out

train, eval_rows = dedup(train), dedup(eval_rows)

for path, rows in [("data/tev1_tier2_train.jsonl", train),
                   ("data/tev1_tier2_eval.jsonl", eval_rows)]:
    with (MORTAR / path).open("w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{path}: {len(rows)}")

from collections import Counter
print("train:", dict(Counter(r["label"] for r in train)))
print("eval :", dict(Counter(r["label"] for r in eval_rows)))
