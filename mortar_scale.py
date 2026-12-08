"""MORTAR scale test — the engram claim under load.

Generates N synthetic-but-real-ish patches (adjective x noun x action, neutral
workshop vocabulary), pushes them through the REAL engine path (seed JSON ->
build_agent_wall -> MortarAgent FTS5 + floor + stitcher), and reports:
  build time, wall size on disk, query latency (p50/p95), floor separation.

Run: python mortar_scale.py [N_patches]
"""
import json
import os
import random
import sqlite3
import statistics
import sys
import time

import mortar as engine

NOUNS = (
    "hinge table drawer shelf bracket latch wheel axle pulley cog spring clip "
    "bracket valve tap hose pipe gutter tile plank beam fence gate trellis "
    "planter bucket trowel rake fork spade pruning saw hammer mallet drill "
    "sander sledge clamp vice gauge level chisel file wrench spanner socket "
    "bearing bushing gasket seal pump filter burner manifold thermostat damper "
    "flue vent grate kiln forge anvil bench stool ladder trolley caster rail"
).split()
ADJECTIVES = (
    "rusty old brass oak steel wobbly squeaky heavy light worn cracked bent "
    "loose tight stiff sticky dry damp polished pitted smooth dulled bent "
    "painted varnished galvanised cast folded welded bolted clamped swivel"
).split()
ACTIONS = ("tighten", "clean", "oiling", "replacing", "aligning", "sand",
           "mounting", "removing", "inspecting", "greasing")

TEMPLATES = {
    "tighten": [
        "the {obj} has worked itself loose again",
        "a quarter turn on the {kw} should hold it",
        "over-torquing will strip the thread on the {kw}",
    ],
    "clean": [
        "the {obj} is caked with old grease and dust",
        "degrease first, then a dry wipe leaves no film",
        "avoid soaking the {kw} or it will pit",
    ],
    "oiling": [
        "the {obj} is running dry and squeaking under load",
        "three drops at the {kw} point is enough",
        "wipe off the excess or it collects grit",
    ],
    "replacing": [
        "the {obj} is beyond saving this time",
        "match the {kw} size before you order the part",
        "keep the old one as a template for the fit",
    ],
    "aligning": [
        "the {obj} has drifted out of square",
        "loosen, nudge, then re-check with the {kw} gauge",
        "lock it down only when the gap reads even",
    ],
    "sand": [
        "the {obj} surface is rough and patchy",
        "start at 120 grit and work up through the {kw} range",
        "dust between coats or the finish will spot",
    ],
    "mounting": [
        "the {obj} needs a solid anchor before it takes weight",
        "find the {kw} stud before you drill",
        "leave a finger of slack for expansion",
    ],
    "removing": [
        "the {obj} is seized after years of neglect",
        "penetrating oil overnight beats force in the morning",
        "tap, never lever, against the {kw} edge",
    ],
    "inspecting": [
        "the {obj} is due its yearly look-over",
        "check for hairline cracks around the {kw}",
        "photograph anything doubtful so you can compare next season",
    ],
    "greasing": [
        "the {obj} needs fresh grease before winter",
        "pack the {kw} cup until it just begins to weep",
        "old grease must come out, not mix in",
    ],
}
KW_WORDS = ("pivot", "anchor", "mount", "bearing", "edge", "seam", "hinge", "joint")


def gen_patches(n):
    rng = random.Random(42)
    bases = sorted({f"{a} {no}" for a in ADJECTIVES for no in NOUNS})
    max_n = len(bases) * len(ACTIONS)
    if n > max_n:
        print(f"  [cap] vocabulary only supports {max_n} unique patches — capping")
        n = max_n
    patches = []
    seen = set()
    for _ in range(n * 3):
        if len(patches) >= n:
            break
        obj = rng.choice(bases)
        act = rng.choice(ACTIONS)
        key = (obj, act)
        if key in seen:
            continue
        seen.add(key)
        tmpl = TEMPLATES[act]
        kw = rng.choice(KW_WORDS)
        sgn = []
        for t in tmpl:
            s = t.format(obj=obj, kw=kw)
            sgn.append(s)
        patches.append({
            "object": obj,
            "object_keywords": obj.split() + [kw],
            "action": act,
            "action_keywords": (act, act[:4] + "ing", kw),
            "signposts": sgn,
        })
    return patches


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 50000
    seed_path = os.path.join(engine.AGENTS_DIR, "_scale.seed.json")
    wall_path = os.path.splitext(seed_path)[0] + ".sqlite"

    print(f"[scale test] generating {n} patches...")
    t0 = time.perf_counter()
    patches = gen_patches(n)
    with open(seed_path, "w", encoding="utf-8") as f:
        json.dump({"domain": "scale", "patches": patches}, f)
    print(f"  seed written: {os.path.getsize(seed_path)/1048576:.1f} MB "
          f"({time.perf_counter()-t0:.1f}s)")

    print("[scale test] building wall + FTS5 index (real engine path)...")
    t0 = time.perf_counter()
    engine.build_agent_wall(seed_path)
    bt = time.perf_counter() - t0
    print(f"  built in {bt:.1f}s  ({n/bt:.0f} patches/s)")

    ag = engine.MortarAgent(seed_path)
    con = ag.wall()
    size_mb = os.path.getsize(wall_path) / 1048576
    print(f"  wall on disk: {size_mb:.1f} MB -> {size_mb/n*1e6/1048576*1000:.2f} KB/patch "
          f"(10M patches ~ {size_mb/n*10:.0f} MB * 100 = {size_mb/n*10_000_000/1024:.0f} GB)")

    # Query latency — in-wall asks (real patch text, shuffled wording)
    rng = random.Random(7)
    sample = rng.sample(patches, 3000)
    lat = []
    t0 = time.perf_counter()
    for p in sample:
        q = f"the {p['object']} is due for some {p['action']} attention"
        c0 = time.perf_counter()
        engine.bm25_search(con, q)
        lat.append(time.perf_counter() - c0)
    total = time.perf_counter() - t0
    lat.sort()
    print(f"[latency] {len(lat)} queries in {total:.2f}s -> "
          f"p50 {statistics.median(lat)*1000:.2f} ms, "
          f"p95 {lat[int(len(lat)*0.95)]*1000:.2f} ms")

    # Floor separation at scale — in-wall vs out-of-wall asks
    in_ranks = []
    for p in rng.sample(patches, 800):
        r = engine.bm25_search(con, f"the {p['object']} needs {p['action']} soon")
        if r:
            in_ranks.append(r[2])
    out_objs = [f"purple {a} {no}" for a in ADJECTIVES[:20] for no in NOUNS[:20]]
    out_ranks = []
    for o in rng.sample(out_objs, 400):
        r = engine.bm25_search(con, f"the {o} needs greasing soon")
        if r:
            out_ranks.append(r[2])
    in_ok = sum(1 for r in in_ranks if r <= engine.BM25_FLOOR)
    out_caught = sum(1 for r in out_ranks if r > engine.BM25_FLOOR)
    print(f"[floor] in-wall asks above floor: {in_ok}/{len(in_ranks)} "
          f"({len(in_ranks) and in_ok/len(in_ranks)*100:.0f}%)")
    print(f"[floor] out-of-wall asks correctly silent: {out_caught}/{len(out_ranks)} "
          f"({len(out_ranks) and out_caught/len(out_ranks)*100:.0f}%)")
    if in_ranks:
        print(f"[floor] in-wall rank median: {statistics.median(in_ranks):.2f}")
    if out_ranks:
        print(f"[floor] out-of-wall rank median (should be near 0): "
              f"{statistics.median(out_ranks):.2f}")

    os.remove(seed_path)
    print("[scale test] done — wall kept at", wall_path)


if __name__ == "__main__":
    main()
