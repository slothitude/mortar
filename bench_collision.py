"""Noun-collision bench for the V5 object-anchor gate (MORTAR, 12-08).

Every collision noun gets two ask classes:
  everyday — realistic household sense ("the watch strap is worn")
  library  — true pylib sense ("how do I thread a function in python")

Each ask runs through Fleet.ask_bm25 (BM25 + coverage gate + V5 object-anchor)
and is classified: routed-toy / routed-pylib / silent.

Run:  python bench_collision.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mortar import (BM25_FLOOR, COVERAGE_GATE, Fleet, bm25_search, stitch)

NO_WALL = "[no wall·bm25] Retrieval found no signposts for that yet."


def ask_bm25_no_anchor(fleet, text):
    """V4 replay: BM25 ranks + coverage gate, WITHOUT the V5 object anchor.
    Pure local recomputation -- mortar.py stays untouched."""
    cands = []
    for ag in fleet.agents:
        r = bm25_search(ag.wall(), text)
        if r:
            cands.append((r[2], ag, r[0], r[1], r[3]))
    passing = [
        c for c in cands
        if (c[4] >= COVERAGE_GATE or (c[0] <= BM25_FLOOR and c[4] >= 0.5))
    ]
    if passing:
        rank, ag, obj, act, _cov = max(passing, key=lambda c: (c[4], -c[0]))
        return f"[{ag.domain}·bm25 {rank:.2f}] " + (stitch(ag.wall(), obj, act) or "[empty patch]")
    return NO_WALL

TOY = {"campsite", "cooking", "electronics", "firstaid", "garage", "kitchen",
       "laundry", "music", "pets", "photo", "workshop"}

# noun -> (household asks, library ask, toy domain that plausibly holds the
# everyday object, or "-" when no toy wall knows it)
COLLISION = {
    "generator": (
        ["the generator needs servicing before summer",
         "the generator is rattling and won't hold a load"],
        "how do I write a generator function in python", "-"),
    "thread": (
        ["a thread came loose on my jacket",
         "the thread on the jar lid is stripped"],
        "how do I thread a function in python", "-"),
    "socket": (
        ["the wall socket is sparking when I plug something in",
         "the plug won't sit flush in the socket"],
        "how do I open a socket connection in python", "-"),
    "file": (
        ["the nail file is worn smooth",
         "there is a file of old receipts in the drawer"],
        "how do I read a file line by line in python", "-"),
    "print": (
        ["the print on this old poster is fading",
         "a muddy print was left on the window"],
        "how do I print to stdout in python", "workshop"),
    "pattern": (
        ["the pattern on the curtains has faded in the sun",
         "cut the fabric along the pattern"],
        "how do I use a regex pattern in python", "-"),
    "zip": (
        ["the zip on my jacket is stuck halfway",
         "the zip on the tent broke this morning"],
        "how do I zip a folder in python", "-"),
    "tar": (
        ["tar is oozing from the driveway cracks in the heat",
         "the cat got tar on its paw"],
        "how do I tar a directory in python", "-"),
    "pickle": (
        ["the pickle brine in the jar smells strong",
         "a pickle rolled off the sandwich"],
        "how do I pickle a dictionary in python", "-"),
    "board": (
        ["the board has a chip",
         "the chopping board holds a lingering smell of onion"],
        "how do I draw a game board in python", "kitchen"),
    "chain": (
        ["the chain on the bike skips under load",
         "the gate chain is rusted stiff"],
        "how do I use a chain map in python", "workshop"),
    "hook": (
        ["the coat hook pulled out of the wall",
         "a picture hook came loose above the shelf"],
        "how do I register a shutdown hook in python", "-"),
    "shell": (
        ["the shell cracked while the egg boiled",
         "the shell cracked on the nut"],
        "how do I run a shell command in python", "-"),
    "watch": (
        ["the watch strap is worn",
         "the watch stopped overnight"],
        "how do I watch a file for changes in python", "-"),
    "cache": (
        ["the cache of food in the pantry needs rotating",
         "a cache of firewood is stacked behind the shed"],
        "how do I clear the pip cache", "-"),
    "token": (
        ["the laundry token jammed in the machine slot",
         "I lost the arcade token down the drain"],
        "how do I get an auth token in python", "-"),
    "branch": (
        ["the branch cracked in the wind",
         "cut the dead branch off the tree"],
        "how do I measure branch coverage in python", "-"),
    "fork": (
        ["the fork tines are bent",
         "there is a fork left in the sink"],
        "how do I fork a process in python", "-"),
    "cherry": (
        ["the cherry tree is blossoming early",
         "a cherry pit cracked a tooth"],
        "how do I cherry pick a commit", "-"),
}


def classify(reply):
    dom = reply[1:].split("]")[0].split("·")[0].strip()
    if dom == "no wall":
        return "silent", "-"
    if dom in TOY:
        return "toy", dom
    if dom == "pylib":
        return "pylib", "pylib"
    return "other", dom


def main():
    fleet = Fleet()
    rows = []
    e_tot = e_toy = e_sil = e_py = 0
    l_tot = l_py = l_sil = l_toy = 0
    toy_hit_expected = toy_total_expected = 0
    sil_v5 = v5_saved_py = v5_saved_toy = l_sil_v5 = 0

    for noun, (everyday, lib_ask, expect_toy) in COLLISION.items():
        e_results = []
        for a in everyday:
            kind, dom = classify(fleet.ask_bm25(a))
            kind4, dom4 = classify(ask_bm25_no_anchor(fleet, a))
            e_results.append((a, kind, dom, kind4, dom4))
            e_tot += 1
            if kind == "toy":
                e_toy += 1
                if expect_toy == dom:
                    toy_hit_expected += 1
            elif kind == "silent":
                e_sil += 1
                if kind4 != "silent":
                    sil_v5 += 1
            elif kind == "pylib":
                e_py += 1
            else:
                e_sil += 1
            if kind4 == "pylib":
                v5_saved_py += 1
            elif kind4 == "toy" and expect_toy not in TOY:
                v5_saved_toy += 1
        if expect_toy in TOY:
            toy_total_expected += 1
        kind_l, dom_l = classify(fleet.ask_bm25(lib_ask))
        kind_l4, _dom_l4 = classify(ask_bm25_no_anchor(fleet, lib_ask))
        l_tot += 1
        if kind_l == "pylib":
            l_py += 1
        elif kind_l == "silent":
            l_sil += 1
            if kind_l4 != "silent":
                l_sil_v5 += 1
        else:
            l_toy += 1
        e_cell = "+".join(
            f"{k[:4]}({d})" if k4 == k else f"{k[:4]}({d})[V4:{k4[:4]}({d4})]"
            for _, k, d, k4, d4 in e_results
        )
        rows.append((noun, expect_toy, e_cell, f"{kind_l}:{dom_l if dom_l != '-' else '-'}"))

    W = max(len(r[0]) for r in rows)
    print("\n=== V5 noun-collision bench: everyday vs library sense ===\n")
    print(f"{'noun'.ljust(W)}  everyday (toy-knew?)  -> V5 results (V4 delta)     |  library ask -> result")
    print("-" * (W + 80))
    for noun, expect_toy, e_cell, l_cell in rows:
        print(f"{noun.ljust(W)}  [{'toy-knew' if expect_toy in TOY else 'no-toy  '}]  {e_cell.ljust(46)} |  {l_cell}")

    print("\n=== counts ===")
    print(f"everyday asks         : {e_tot}")
    print(f"  routed-toy          : {e_toy}  (of {toy_total_expected} nouns with a toy wall, {toy_hit_expected} landed on it)")
    print(f"  silent              : {e_sil}   <-- V5 recall cost; of these, {sil_v5} were answered under V4 (anchor-caused)")
    print(f"  routed-pylib        : {e_py}   <-- residual hallucination")
    print(f"library asks          : {l_tot}")
    print(f"  routed-pylib        : {l_py}")
    print(f"  silent              : {l_sil}   (coverage-gate refused {l_sil - l_sil_v5}, V5 anchor refused {l_sil_v5})")
    print(f"  routed-toy          : {l_toy}   <-- misroute")
    print(f"V5 anchor saved       : {v5_saved_py} everyday asks from a pylib wall, {v5_saved_toy} from a wrong toy wall (V4 replay)")

    if e_py == 0 and l_toy == 0:
        print("\nVERDICT: collision class CLOSED - no everyday ask reached a library wall "
              f"(0 residual hallucinations, {e_sil}/{e_tot} silent refusals = the honest recall cost).")
    elif e_py == 0:
        print("\nVERDICT: collision class OPEN on toy walls only - "
              f"0 library hallucinations but {l_toy} library asks stolen by toy walls.")
    else:
        print(f"\nVERDICT: collision class OPEN - {e_py}/{e_tot} everyday asks were answered by "
              "a library wall (residual hallucination survives the V5 anchor).")


if __name__ == "__main__":
    main()
