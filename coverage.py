"""MORTAR coverage experiment — can term coverage fix rank saturation?

Today's gate is the raw BM25 floor (-3.0). On the 20k-patch scale wall rank
saturates: out-of-wall asks score BETTER than in-wall and the floor caught 0/400.
Hypothesis: TERM COVERAGE (fraction of the query's content words present in the
top-hit doc) separates real lookups from near-wall lookups better than raw rank.

Design: raw BM25 rank stays the RANKING signal; coverage of the top-hit doc
becomes the ACCEPT/REJECT gate. Two labeled probe sets (~600 each, rng seed 7):
  in-wall   "the <obj> needs <act> soon"      for real patches (always true)
  near-wall "the purple <adj> <noun> needs greasing soon"  (bogus modifier;
            labeled by whether (adj noun, greasing) exists in the wall)

Run: python coverage.py
"""
import json
import os
import random
import re
import statistics

import mortar
import mortar_scale

SEED_PATH = os.path.join(mortar.AGENTS_DIR, "_scale.seed.json")
STOPWORDS = {"the", "is", "are", "needs", "due", "some", "for", "with", "and",
             "soon", "my", "has", "been", "again", "all", "off", "out"}
TOKEN_RE = re.compile(r"[a-z0-9]+")
N_PROBES = 600


def fts_query(text):
    """Same term construction as mortar.bm25_search (OR-joined quoted words)."""
    terms = [w for w in text.lower().replace("'", "").split()
             if w.isalnum() and len(w) > 1]
    return " OR ".join(f'"{t}"' for t in terms)


def content_words(text):
    return [w for w in TOKEN_RE.findall(text.lower())
            if len(w) > 2 and w not in STOPWORDS]


def score(con, text):
    """(coverage, rank, hit_obj, hit_act) for one probe. rank None = no hit."""
    q = fts_query(text)
    row = con.execute(
        "SELECT object, action, bm25(ft) FROM ft WHERE ft MATCH ? ORDER BY rank LIMIT 1",
        (q,),
    ).fetchone()
    if not row:
        return 0.0, None, None, None
    obj, act, rank = row
    drow = con.execute(
        "SELECT doc FROM ft WHERE rowid = "
        "(SELECT rowid FROM ft WHERE ft MATCH ? ORDER BY rank LIMIT 1)",
        (q,),
    ).fetchone()
    doc_tokens = set(TOKEN_RE.findall(drow[0].lower())) if drow else set()
    cw = content_words(text)
    cov = sum(1 for w in cw if w in doc_tokens) / len(cw) if cw else 0.0
    return cov, rank, obj, act


def dist_line(vals):
    vals = sorted(vals)
    n = len(vals)
    return (f"min {vals[0]:.2f}  p25 {vals[n // 4]:.2f}  median {statistics.median(vals):.2f}"
            f"  p75 {vals[3 * n // 4]:.2f}  max {vals[-1]:.2f}")


def hist(vals):
    out = []
    for v in sorted(set(vals)):
        out.append(f"{v:.2f}:{sum(1 for x in vals if x == v)}")
    return "  ".join(out)


def main():
    # --- wall: seed JSON self-heals if missing; today's sqlite wall is kept.
    if not os.path.exists(SEED_PATH):
        with open(SEED_PATH, "w", encoding="utf-8") as f:
            json.dump({"domain": "scale", "patches": mortar_scale.gen_patches(50000)}, f)
        print(f"[seed] regenerated -> {SEED_PATH}")
    ag = mortar.MortarAgent(SEED_PATH)
    if not os.path.exists(ag.wall_path):
        mortar.build_agent_wall(SEED_PATH)
        print("[wall] built (was missing)")
    con = ag.wall()

    patches = mortar_scale.gen_patches(50000)  # deterministic true patch list
    wall_pairs = {(o, a) for o, a in con.execute("SELECT DISTINCT object, action FROM ft")}
    patch_pairs = {(p["object"], p["action"]) for p in patches}
    n_docs = con.execute("SELECT count(*) FROM ft").fetchone()[0]
    print(f"[wall] ft docs {n_docs} | gen_patches {len(patches)} | "
          f"pair agreement {len(wall_pairs & patch_pairs)}/{len(wall_pairs | patch_pairs)}")

    # --- probes (rng seed 7)
    rng = random.Random(7)
    real = [p for p in patches if (p["object"], p["action"]) in wall_pairs]
    probes = []
    for p in rng.sample(real, N_PROBES):
        probes.append({"q": f"the {p['object']} needs {p['action']} soon",
                       "set": "in-wall", "true": True,
                       "obj": p["object"], "act": p["action"]})
    for _ in range(N_PROBES):
        obj = f"{rng.choice(mortar_scale.ADJECTIVES)} {rng.choice(mortar_scale.NOUNS)}"
        probes.append({"q": f"the purple {obj} needs greasing soon",
                       "set": "near-wall", "true": (obj, "greasing") in wall_pairs,
                       "obj": obj, "act": "greasing"})

    for pr in probes:
        cov, rank, hobj, hact = score(con, pr["q"])
        pr["cov"], pr["rank"] = cov, rank
        pr["hit_true"] = (hobj, hact) == (pr["obj"], pr["act"])

    truth = [p for p in probes if p["true"]]
    false = [p for p in probes if not p["true"]]
    in_w = [p for p in probes if p["set"] == "in-wall"]
    nw_true = [p for p in probes if p["set"] == "near-wall" and p["true"]]
    nw_false = [p for p in probes if p["set"] == "near-wall" and not p["true"]]
    print(f"\n[probes] in-wall {len(in_w)} (true) | near-wall true {len(nw_true)} "
          f"| near-wall FALSE {len(nw_false)} (nonexistent (obj, greasing))")

    print("\n=== coverage distributions (fraction of content words in top-hit doc) ===")
    print(f"[cov] ALL true  n={len(truth)}: {dist_line([p['cov'] for p in truth])}")
    print(f"      hist: {hist([p['cov'] for p in truth])}")
    print(f"[cov] ALL false n={len(false)}: {dist_line([p['cov'] for p in false])}")
    print(f"      hist: {hist([p['cov'] for p in false])}")
    print(f"[cov] in-wall true n={len(in_w)}: {dist_line([p['cov'] for p in in_w])}")
    print(f"[cov] near-wall true n={len(nw_true)}: {dist_line([p['cov'] for p in nw_true])}")
    print(f"[cov] near-wall false n={len(nw_false)}: {dist_line([p['cov'] for p in nw_false])}")
    print(f"\n[rank] ALL true  n={len(truth)}: {dist_line([p['rank'] for p in truth])}")
    print(f"[rank] ALL false n={len(false)}: {dist_line([p['rank'] for p in false])}")
    print(f"[top-hit correctness] in-wall: {sum(p['hit_true'] for p in in_w)}/{len(in_w)}"
          f"  near-wall true: {sum(p['hit_true'] for p in nw_true)}/{len(nw_true)}")

    # --- gate sweep: accept iff cov >= t
    print("\n=== coverage threshold sweep (accept iff coverage >= t) ===")
    sweep = []
    for t in sorted({p["cov"] for p in probes}):
        ta = sum(1 for p in truth if p["cov"] >= t) / len(truth)
        fr = sum(1 for p in false if p["cov"] < t) / len(false)
        iwa = sum(1 for p in in_w if p["cov"] >= t) / len(in_w)
        nwa = sum(1 for p in nw_true if p["cov"] >= t) / len(nw_true)
        sweep.append((t, (ta + fr) / 2, iwa, nwa, fr))
    for t, bal, iwa, nwa, fr in sweep:
        print(f"  t={t:.2f}  balanced {bal * 100:5.1f}%   in-wall acc {iwa * 100:5.1f}%"
              f"   near-wall true acc {nwa * 100:5.1f}%   nonexistent rej {fr * 100:5.1f}%")
    best = max(sweep, key=lambda s: s[1])
    T, BAL, IWA, NWA, FR = best

    # --- today's rank floor on the same probes
    FLOOR = mortar.BM25_FLOOR
    iwa_r = sum(1 for p in in_w if p["rank"] is not None and p["rank"] <= FLOOR) / len(in_w)
    nwa_r = sum(1 for p in nw_true if p["rank"] is not None and p["rank"] <= FLOOR) / len(nw_true)
    fr_r = sum(1 for p in false if p["rank"] is None or p["rank"] > FLOOR) / len(false)
    bal_r = ((sum(1 for p in truth if p["rank"] is not None and p["rank"] <= FLOOR) / len(truth))
             + fr_r) / 2

    # --- could ANY raw-rank threshold do the job? (saturation check)
    rank_cands = sorted({p["rank"] for p in probes if p["rank"] is not None}, reverse=True)
    best_rank = None
    for t in rank_cands:
        ta = sum(1 for p in truth if p["rank"] is not None and p["rank"] <= t) / len(truth)
        fr = sum(1 for p in false if p["rank"] is None or p["rank"] > t) / len(false)
        bal = (ta + fr) / 2
        if best_rank is None or bal > best_rank[1]:
            best_rank = (t, bal, ta, fr)

    print("\n=== accuracy table (ranking = raw BM25 rank; gate decides accept) ===")
    print(f"  {'gate':<28}{'in-wall acc':>13}{'near-wall true':>16}"
          f"{'nonexist rej':>14}{'balanced':>10}")
    print(f"  {'coverage >= %.2f (new)' % T:<28}{IWA * 100:>12.1f}%{NWA * 100:>15.1f}%"
          f"{FR * 100:>13.1f}%{BAL * 100:>9.1f}%")
    print(f"  {'rank <= %.1f (today)' % FLOOR:<28}{iwa_r * 100:>12.1f}%{nwa_r * 100:>15.1f}%"
          f"{fr_r * 100:>13.1f}%{bal_r * 100:>9.1f}%")
    brt, brb, brta, brfr = best_rank
    print(f"  {'best possible rank <= %.2f' % brt:<28}{brta * 100:>12.1f}%{'':>15}"
          f"{brfr * 100:>13.1f}%{brb * 100:>9.1f}%")

    print(f"\n[verdict] best coverage threshold {T:.2f} (balanced {BAL * 100:.1f}%) vs "
          f"today's rank floor {FLOOR} (balanced {bal_r * 100:.1f}%); best any-rank "
          f"balanced {brb * 100:.1f}% at rank<={brt:.2f}")
    if BAL > brb:
        print("[verdict] coverage separates what rank cannot — rank saturation is a "
              "gate problem, and coverage fixes it.")
    elif BAL > bal_r + 0.02:
        print("[verdict] coverage beats today's floor but raw rank could be retuned "
              "to match — the floor was miscalibrated, not saturated.")
    else:
        print("[verdict] coverage does NOT separate — top-hit doc content is not "
              "discriminative on this wall.")


if __name__ == "__main__":
    main()
