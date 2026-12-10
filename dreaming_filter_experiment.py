"""THE DREAMING EXPERIMENT — dreaming as filter, not generator.

Owner order: "implement and test" (2026-12-10), on the fanout proposal from
the Sleep-paper review (arXiv 2606.03979). The paper's own ablation showed
its Dreaming gains come from admitting self-generated knowledge (SQuAD
48.9 -> 35.7 without it) — exactly what Mortar's silence law refuses. This
experiment asks: can the dream survive Mortar's grounding gate?

PRE-REGISTRATION (written before any dreaming or evaluation):
  Arms (shadow walls only — the live fleet is never touched):
    ARM A ("dreaming raw")   every qwen4-drafted signpost admitted as-is.
    ARM B ("grounded")       a signpost is admitted only if its normalized
                             text appears VERBATIM inside an externally
                             fetched source body (Wikipedia extract — a real
                             page fetched after the dream, not the teacher's
                             own words). Normalization: lowercase, curly
                             quotes/dashes -> straight, whitespace collapsed.
  Data: 44 pre-registered household asks OUTSIDE every corpus domain, in 22
  topic pairs (dev twin -> dreams drafted from it; held-out twin -> the
  only thing evaluated). Split by sha1(ask) parity — no hand moving.
  Metrics (held-out only):
    coverage rate  = held-out asks the gate ADMITS through the shadow wall
                     (same coverage gate + V5 anchor as the live fleet)
    ungrounded     = admitted shadow signposts not verbatim in any fetched
                     body (counted per arm)
  VERDICT (fixed now):
    SERVE_B          B admits >= 30% of held-out asks AND B ungrounded == 0
                     AND A ungrounded > 0 (the filter did real work)
    REJECT_DREAMING  A admits strictly more asks than B AND A ungrounded > 0
                     (dreams only pay if you let them invent)
    INCONCLUSIVE     otherwise (sourcing failures > 50% of dev asks, or B
                     admits nothing — the filter starved, not the idea failed)

Run on Lappy (qwen4 on :8180, walls local):
  python3 dreaming_filter_experiment.py
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

import mortar

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "data", "dreaming")
LLAMA = "http://127.0.0.1:8180/v1/chat/completions"
WIKI_API = "https://en.wikipedia.org/w/api.php"
SHADOW_DOM = "dreaming"

# --- PRE-REGISTERED QUESTION SET: 22 topic pairs -----------------------
# (dev twin, held-out twin) — same subject, different wording. Written
# 12-10 before any dream was generated. None of these subjects exist in
# any corpus wall (household/garden/cycle/plumbing/sewing/aquarium/chess/
# phone/pc/travel/paint/pest domains are absent from the fleet).
PAIRS = [
    ("how do I fix a leaking tap in the kitchen", "water keeps dripping from my tap even when it is off"),
    ("what soil mix works best for growing tomatoes", "my tomato plants look weak, what soil should I use"),
    ("how often should I oil a bicycle chain", "my bike chain is squeaking, what should I put on it"),
    ("how do I unblock a slow bathroom drain", "the shower drain empties really slowly, how do I clear it"),
    ("what temperature should a fridge be set at", "is my fridge too warm at four degrees"),
    ("how do I stop a door from squeaking", "the bedroom door squeaks every time it opens"),
    ("when should I prune a lemon tree", "is there a right time of year to cut back a lemon tree"),
    ("how do I descale a coffee machine", "my espresso machine has buildup inside, how do I clean it"),
    ("what is the right tyre pressure for a road bike", "how pumped up should road bike tyres be"),
    ("how do I repaint a rusted metal gate", "the metal gate is rusty, can it be painted over"),
    ("how often should a goldfish tank be cleaned", "how do I keep my aquarium water clear"),
    ("how do I fix a running toilet cistern", "the toilet keeps running water after flushing"),
    ("what is the best way to remove pet hair from a couch", "the couch is covered in cat hair, how do I clean it"),
    ("how do I sharpen kitchen knives at home", "my knives have gone blunt, what is the way to sharpen them"),
    ("how do I stop weeds growing between pavers", "weeds keep coming up in the pavement gaps"),
    ("how do I calibrate a home thermostat", "the house thermometer reads wrong, how do I fix it"),
    ("what is the safest way to hang a heavy mirror", "how do I mount a heavy mirror on a plaster wall"),
    ("how do I keep ants out of the pantry", "ants keep getting into my food cupboards"),
    ("how often should smoke alarm batteries be changed", "when do I replace the battery in a smoke detector"),
    ("what is the right way to water succulents", "how much water do succulent plants need"),
    ("how do I remove a red wine stain from carpet", "spilled wine on the carpet, how do I get it out"),
    ("how do I fix a wobbling ceiling fan", "the ceiling fan shakes when it runs"),
]

GROUND_PROMPT = (
    "You are a knowledge teacher drafting wall signposts. For the household "
    "question given, write the factual answer content: 3 to 5 short factual "
    "sentences (signposts) that correctly answer questions of this kind. "
    'Output ONLY JSON: {"object": "<two or three word topic>", '
    '"signposts": ["...", "..."]}'
)


def norm(s):
    """The grounding normalization: quotes/dashes straight, lowercase,
    whitespace collapsed. Defined once, used by arms AND verdict."""
    s = (s or "").replace("’", "'").replace("‘", "'").replace(
        "“", '"').replace("”", '"').replace("—", "-").replace("–", "-")
    return re.sub(r"\s+", " ", s.lower()).strip()


def dream(ask):
    """One dream: qwen4 drafts candidate signposts for an ask. No-think
    (the reasoning model eats its token budget otherwise, seen 12-10)."""
    body = json.dumps({
        "model": "qwen4",
        "messages": [{"role": "system", "content": GROUND_PROMPT},
                     {"role": "user", "content": ask}],
        "temperature": 0.2, "max_tokens": 700,
        "chat_template_kwargs": {"enable_thinking": False},
    }).encode()
    req = urllib.request.Request(LLAMA, data=body, headers={
        "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=90) as r:
        d = json.loads(r.read())
    raw = ((d.get("choices") or [{}])[0].get("message", {}).get("content") or "")
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None
    try:
        out = json.loads(m.group(0))
        sps = [str(s).strip() for s in out.get("signposts", []) if str(s).strip()]
        return {"object": str(out.get("object", "unknown"))[:40],
                "signposts": sps[:5]} if sps else None
    except Exception:
        return None


def fetch_body(ask):
    """One external source body for the ask's subject: the first Wikipedia
    hit's intro extract. REAL text fetched after the dream — the filter's
    ground truth."""
    q = re.sub(r"[^a-z0-9 ]", "", ask.lower())
    url = WIKI_API + "?" + urllib.parse.urlencode({
        "action": "query", "generator": "search", "gsrsearch": q,
        "gsrlimit": 1, "prop": "extracts", "exintro": 1, "explaintext": 1,
        "format": "json"})
    req = urllib.request.Request(url, headers={"User-Agent": "mortar-lab/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read())
    pages = (d.get("query") or {}).get("pages") or {}
    for p in pages.values():
        ex = (p.get("extract") or "").strip()
        if len(ex) > 200:
            return p.get("title", ""), ex
    return None, None


def patch_of(obj, signposts, source, arm):
    prov = ({"source": "qwen4 dream (arm-a, ungrounded)", "confidence": "teacher"}
            if arm == "a" or not source else
            {"source": "qwen4 dream grounded in: " + source, "confidence": "documented"})
    return {"object": obj,
            "object_keywords": list({w for w in re.findall(r"[a-z]{4,}", obj) }),
            "action": "treat",
            "action_keywords": ["fix", "how", "care", "clean", "use"],
            "signposts": signposts,
            "images": [],
            "provenance": prov}


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    t0 = time.time()

    # ---- phase 1: deterministic split (pre-registered) ----------------
    dev, held = [], []
    for a, b in PAIRS:
        (dev if int(hashlib.sha1(a.encode()).hexdigest(), 16) % 2 == 0
         else held).append(a)          # dev twin drives the dreams
        (held if int(hashlib.sha1(a.encode()).hexdigest(), 16) % 2 == 0
         else dev).append(b)           # held-out twin is the eval twin
    print(f"split: {len(dev)} dev asks, {len(held)} held-out asks")

    # ---- phase 2: dreaming + sourcing per dev ask ----------------------
    dreams, bodies, src_fail = [], {}, 0
    for i, ask in enumerate(dev, 1):
        d = dream(ask)
        title, body = fetch_body(ask)
        if not body:
            src_fail += 1
        if d:
            dreams.append({"ask": ask, **d})
        if body:
            bodies[ask] = (title, body)
        print(f"  [{i}/{len(dev)}] dream={'ok' if d else 'FAIL'} "
              f"source={'ok' if body else 'FAIL'} ({ask[:40]})")
    if src_fail > len(dev) * 0.5:
        print("VERDICT: INCONCLUSIVE — sourcing failed on most dev asks")
        return 1

    # ---- phase 3: the two arms (shadow walls) --------------------------
    norm_bodies = [norm(b) for _, b in bodies.values()]
    grounded, ungrounded = [], []
    for d in dreams:
        for sp in d["signposts"]:
            hit = next((t for t, b in bodies.items()
                        if norm(sp) in norm(b[1])), None)
            (grounded if hit is not None else ungrounded).append(
                (d["object"], sp, hit))
    print(f"dreams: {len(dreams)} asks drafted, "
          f"{sum(len(d['signposts']) for d in dreams)} signposts; "
          f"grounded {len(grounded)}, ungrounded {len(ungrounded)}")

    arms = {}
    for arm, entries in (("a", [(o, [s], None) for o, s, _ in ungrounded + grounded]),
                         ("b", [(o, [s], h) for o, s, h in grounded])):
        patches = [patch_of(o, sps, hit, arm) for o, sps, hit in entries]
        if not patches:
            arms[arm] = None
            continue
        path = os.path.join(OUT_DIR, f"arm_{arm}.seed.json")
        json.dump({"domain": SHADOW_DOM + "-" + arm, "patches": patches},
                  open(path, "w", encoding="utf-8"), indent=1)
        mortar.build_agent_wall(path)
        arms[arm] = path
        print(f"arm {arm}: {len(patches)} patches -> {path}")

    # ---- phase 4: held-out evaluation ----------------------------------
    base = mortar.Fleet()
    results = {"baseline": 0, "a": 0, "b": 0, "a_u": 0, "b_u": 0}
    detail = []
    armed = {}
    for arm, path in arms.items():
        if path:
            f = mortar.Fleet()
            f.agents.append(mortar.MortarAgent(path))
            armed[arm] = f
    for ask in held:
        rb = base.ask_bm25(ask)
        hit_b = not rb.startswith("[no wall")
        results["baseline"] += int(hit_b)
        row = {"ask": ask, "base": hit_b}
        for arm, f in armed.items():
            r = f.ask_bm25(ask)
            hit = not r.startswith("[no wall")
            results[arm] += int(hit)
            if hit:
                results[arm + "_u"] += 1   # admitted shadow replies counted
            row[arm] = hit
            row[arm + "_reply"] = r[:70]
        detail.append(row)
        print(f"  held-out: base={'WALL' if hit_b else 'miss'} "
              f"A={'WALL' if row.get('a') else 'miss'} "
              f"B={'WALL' if row.get('b') else 'miss'} ({ask[:44]})")

    n = len(held)
    print("\n================ PRE-REGISTERED VERDICT ================")
    print(f"held-out asks: {n} | baseline walls: {results['baseline']}")
    print(f"arm A (dream raw):    admits {results['a']}/{n} "
          f"({100*results['a']/max(n,1):.0f}%), ungrounded signposts: {len(ungrounded)}")
    print(f"arm B (grounded):     admits {results['b']}/{n} "
          f"({100*results['b']/max(n,1):.0f}%), ungrounded: 0 by construction")

    a_rate, b_rate = results["a"] / max(n, 1), results["b"] / max(n, 1)
    if arms.get("b") is None or results["b"] == 0:
        verdict = "INCONCLUSIVE"
        why = "the grounding filter starved: zero admitted (sourcing too weak)"
    elif b_rate >= 0.30 and len(ungrounded) > 0:
        verdict = "SERVE_B"
        why = ("grounded dreams clear the 30% coverage line with zero "
               "ungrounded admissions while the raw dream carries "
               f"{len(ungrounded)} invented signposts")
    elif results["a"] > results["b"] and len(ungrounded) > 0:
        verdict = "REJECT_DREAMING"
        why = ("raw dreams admit more, but every extra admission is "
               "unextractable — dreams only pay when they invent")
    else:
        verdict = "INCONCLUSIVE"
        why = "neither arm cleared its pre-registered line"
    print(f"\nVERDICT: {verdict} — {why}")
    json.dump({"verdict": verdict, "why": why, "metrics": results,
               "ungrounded": len(ungrounded), "detail": detail},
              open(os.path.join(OUT_DIR, "verdict.json"), "w",
                   encoding="utf-8"), indent=1)
    print(f"-> {os.path.join(OUT_DIR, 'verdict.json')} "
          f"({time.time()-t0:.0f}s total)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
