"""MORTAR teacher — THE TEACHER. When Mortar doesn't know, it asks Qwen4,
converts the answer into wall patches the same way docs are mined, and (after
admission) never has to ask again.

THE LOOP: refusal -> teaching prompt -> Qwen4 (:8201, OpenAI-compatible
/v1/chat/completions) -> parse JSON patches -> stage as a pending seed
(taught\\, provenance-tagged) -> admission law (the bench) -> join agents\\ or
quarantine -> re-ask the original question.

LAWS:
  teacher proposes, runtime authorizes — nothing reaches the live fleet
  without passing bench.py's recorded suite.
  provenance field mandatory on taught patches: "taught_by": "qwen4".
  taught facts NEVER masquerade as verified (SIMULATED/TAUGHT stays marked).

ADMISSION PROCEDURE (documented exactly as performed):
  bench.py scores the fleet that mortar.Fleet() globs from agents\\, and this
  file may not edit bench.py or mortar.py. So the honest lane is:
    1. run the full bench suite in-process WITHOUT the taught wall -> baseline
       tally (fresh, same process, same code path as bench.main()).
    2. copy taught\\<slug>.seed.json + taught\\<slug>.sqlite into agents\\
       (the only way the taught wall rides the recorded suite).
    3. build a fresh Fleet (now includes the taught wall) and run the same
       suite -> candidate tally.
    4. admit only if candidate overall >= 90% AND no route-kind regression vs
       the baseline (the recorded baseline is 75/80, route 52/55 — verified
       live 12-08 and re-measured in-process before every admission).
    5. PASS -> the copy stays in agents\\ (joined). FAIL -> both copied files
       are removed; the provenance-tagged seed stays in taught\\ (quarantine).

Known consequence, reported not hidden: adding a new wall legitimately
converts previously-honest silences into routed answers (that IS the point of
teaching), so an honest-kind bench case on the taught topic may flip to fail.
The gate deliberately keys on ROUTE regressions (a taught wall stealing an
existing wall's ask) plus overall >= 90%; every per-kind delta is printed.

Qwen4 lane: POST http://127.0.0.1:8201/v1/chat/completions, model "qwen4"
first; if the server rejects the model name, /v1/models is read and the
listed id is used. If :8201 is unreachable this prints the honest error and
exits — no fallback to other models.

Run:  python teacher.py     # the drone demo end-to-end
"""
import contextlib
import io
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request

import mortar
import bench       # read-only import: the recorded gold-case suite + parsers
import react       # read-only import: the carry lane, exactly as bench uses it

HERE = os.path.dirname(os.path.abspath(__file__))
TAUGHT_DIR = os.path.join(HERE, "taught")
AGENTS_DIR = os.path.join(HERE, "agents")

BASE_URL = "http://127.0.0.1:8201/v1"
CHAT_URL = BASE_URL + "/chat/completions"
MODELS_URL = BASE_URL + "/models"
MODEL = "qwen4"
MAX_TOKENS = 1500
TEMPERATURE = 0.3
TIMEOUT_S = 600  # 35B MoE on the 3060 — cold load + generation is slow; wait.

# Recorded admission baseline (python bench.py, 12-08): overall 75/80 = 93.8%,
# route 52/55. Re-measured in-process every admission; if the fresh baseline
# drifts from this, the drift is printed before anything is admitted.
RECORDED_BASELINE = {"total": (75, 80), "route": (52, 55)}

TEACHING_PROMPT = (
    "You are teaching a retrieval wall system. Topic: {topic}. Produce ONLY a "
    "JSON array of 3-6 patches, each {{\"object\": ..., \"object_keywords\": "
    "[3-5 words], \"action\": ..., \"action_keywords\": [3-5], "
    "\"signposts\": [exactly 3 lowercase clauses, no trailing period]}}. "
    "Facts must be general knowledge; invent nothing you are unsure of."
)


class Teacher:
    """Proposes wall patches from Qwen4; the runtime (bench) authorizes."""

    # -- needs() — replicate the extraction law (audit.CognitiveLedger:
    #    regex [a-z0-9]+, len>2, minus mortar.STOPWORDS) ----------------------
    @staticmethod
    def needs(question):
        words = re.findall(r"[a-z0-9]+", question.lower())
        return [w for w in words if len(w) > 2 and w not in mortar.STOPWORDS]

    @staticmethod
    def slug(words):
        return "-".join(words[:4]) or "taught"

    # -- Qwen4 lane ----------------------------------------------------------
    @staticmethod
    def _http_json(url, payload=None, timeout=TIMEOUT_S):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=data, method="POST" if data else "GET")
        if data:
            req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def chat(self, prompt):
        """One chat completion. Tries model 'qwen4'; on a server rejection it
        reads /v1/models and retries once with the listed id. Never falls
        back to any other endpoint."""
        try:
            body = self._http_json(CHAT_URL, {
                "model": MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": MAX_TOKENS,
                "temperature": TEMPERATURE,
            })
            return body["choices"][0]["message"]["content"], MODEL, None
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:300]
            listed = self._http_json(MODELS_URL, timeout=30)
            ids = [m.get("id") for m in listed.get("data", []) if m.get("id")]
            if not ids:
                raise RuntimeError(
                    f"Qwen4 rejected model '{MODEL}' ({e.code}: {detail}) and "
                    f"/v1/models listed nothing usable")
            body = self._http_json(CHAT_URL, {
                "model": ids[0],
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": MAX_TOKENS,
                "temperature": TEMPERATURE,
            })
            return body["choices"][0]["message"]["content"], ids[0], detail
        except (urllib.error.URLError, OSError) as e:
            raise RuntimeError(f"Qwen4 at {CHAT_URL} unreachable: {e}") from e

    # -- teach() — prompt -> patches -> staged seed + built wall -------------
    def teach(self, question, needed_words):
        prompt = TEACHING_PROMPT.format(
            topic=" ".join(needed_words) + " — " + question)
        content, model_used, rejected_detail = self.chat(prompt)

        # Defensive JSON: strip code fences, take first [ .. last ].
        s = content.strip()
        s = re.sub(r"^```[a-zA-Z]*\s*", "", s)
        s = re.sub(r"\s*```$", "", s)
        i, j = s.find("["), s.rfind("]")
        if i < 0 or j <= i:
            raise RuntimeError(
                "Qwen4 reply carried no JSON array. raw: " + content[:400])
        patches = json.loads(s[i:j + 1])
        if not isinstance(patches, list) or not patches:
            raise RuntimeError("Qwen4 produced no patches.")

        clean = []
        for p in patches:
            if not isinstance(p, dict):
                continue
            signposts = [str(c).strip().rstrip(".").lower()
                         for c in p.get("signposts", []) if str(c).strip()]
            if len(signposts) < 3:
                continue  # the wall law: exactly 3 clauses per patch
            clean.append({
                "object": str(p.get("object", "")).strip(),
                "object_keywords": [str(k).strip() for k in
                                    (p.get("object_keywords") or [])][:5],
                "action": str(p.get("action", "")).strip(),
                "action_keywords": [str(k).strip() for k in
                                    (p.get("action_keywords") or [])][:5],
                "signposts": signposts[:3],
                # PROVENANCE LAW: taught facts never masquerade as verified.
                "taught_by": "qwen4",
            })
        if not clean:
            raise RuntimeError("no patch survived signpost validation.")
        clean = clean[:6]

        os.makedirs(TAUGHT_DIR, exist_ok=True)
        slug = self.slug(self.needs(question))
        seed_path = os.path.join(TAUGHT_DIR, slug + ".seed.json")
        seed = {
            "domain": slug,
            "taught_by": "qwen4",
            "taught_from": question,
            "patches": clean,
        }
        with open(seed_path, "w", encoding="utf-8") as f:
            json.dump(seed, f, indent=1)
        wall_path, n = mortar.build_agent_wall(seed_path)
        return {"seed_path": seed_path, "wall_path": wall_path,
                "n_patches": n, "prompt": prompt, "raw": content,
                "model_used": model_used, "rejected_detail": rejected_detail}

    # -- admission law -------------------------------------------------------
    @staticmethod
    def _tally(fleet):
        """bench.py main()'s scoring loop, replicated read-only: same cases,
        same order, same parsers, one react loop per run."""
        loop = react.React(fleet)
        tally = {k: [0, 0] for k in ("route", "honest", "carry", "bigwall")}
        for case in bench.CASES + bench.CARRY_CASES + bench.BIGWALL_CASES:
            kind, text, expect = case["kind"], case["text"], case.get("expect")
            want = expect if expect is not None else "no wall"
            if kind == "carry":
                got = bench.parse_react_domain(loop.step(text))
            else:
                got = bench.parse_domain(fleet.ask_bm25(text))
            p, n = tally[kind]
            n += 1
            if got == want:
                p += 1
            tally[kind] = [p, n]
        return tally

    @staticmethod
    def _fmt(t):
        total_p = sum(p for p, _n in t.values())
        total_n = sum(n for _p, n in t.values())
        return f"{total_p}/{total_n} = {100.0 * total_p / total_n:.1f}%"

    def admit(self, seed_path):
        domain = json.load(open(seed_path, encoding="utf-8"))["domain"]
        # canonical agents\ names: the basename already carries .seed.json
        name = os.path.basename(seed_path)
        seed_dst = os.path.join(AGENTS_DIR, name)
        wall_src = os.path.splitext(seed_path)[0] + ".sqlite"
        wall_dst = os.path.splitext(seed_dst)[0] + ".sqlite"

        def fleet_quiet():
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                return mortar.Fleet()

        # 1. fresh in-process baseline (taught wall absent)
        base = self._tally(fleet_quiet())
        base_p = sum(p for p, _n in base.values())
        base_n = sum(n for _p, n in base.values())

        # 2. ride the recorded suite: copy seed+wall into agents\
        shutil.copyfile(seed_path, seed_dst)
        shutil.copyfile(wall_src, wall_dst)
        cand, admitted, removed = None, False, False
        try:
            cand = self._tally(fleet_quiet())
            admitted = self._gate(base, cand)
        finally:
            if not admitted:
                # 5. quarantine: remove the copies, keep the taught seed
                for p in (seed_dst, wall_dst):
                    if os.path.exists(p):
                        os.remove(p)
                removed = True
        if cand is None:
            raise RuntimeError("candidate suite run crashed; agents\\ copies removed")

        cand_p = sum(p for p, _n in cand.values())
        cand_n = sum(n for _p, n in cand.values())
        return {
            "admitted": not removed,
            "baseline": base, "candidate": cand,
            "baseline_total": (base_p, base_n),
            "candidate_total": (cand_p, cand_n),
            "overall_ok": 100.0 * cand_p / cand_n >= bench.PASS_GATE * 100,
            "route_ok": (cand["route"][0] >= base["route"][0]
                         and cand["route"][1] == base["route"][1]),
            "drift": ((base_p, base_n) != RECORDED_BASELINE["total"]
                      or tuple(base["route"]) != RECORDED_BASELINE["route"]),
        }

    @staticmethod
    def _gate(base, cand):
        cand_p = sum(p for p, _n in cand.values())
        cand_n = sum(n for _p, n in cand.values())
        overall = 100.0 * cand_p / cand_n >= bench.PASS_GATE * 100
        route = (cand["route"][0] >= base["route"][0]
                 and cand["route"][1] == base["route"][1])
        return overall and route


def main():
    question = "my drone battery pack wont charge"
    print(f"=== MORTAR teacher — the loop, live ===\nquestion: {question}")

    # BEFORE
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fleet = mortar.Fleet()
    before = fleet.ask_bm25(question)
    print(f"\nBEFORE: {before}")

    teacher = Teacher()
    needed = teacher.needs(question)
    print(f"needs(): {' '.join(needed)}")

    try:
        t = teacher.teach(question, needed)
    except RuntimeError as e:
        print(f"[teach failed] {e}")
        sys.exit(1)

    print(f"\nteaching prompt (truncated):\n  {t['prompt'][:400]}...")
    print(f"\nQwen4 raw reply (truncated, model='{t['model_used']}'):\n"
          f"  {t['raw'][:600]}...")
    if t["rejected_detail"]:
        print(f"  [note] server rejected model '{MODEL}' ({t['rejected_detail'][:120]}); "
              f"retried with the /v1/models id")
    print(f"\nstaged: {t['seed_path']} ({t['n_patches']} patches, "
          f"every patch carries \"taught_by\": \"qwen4\")\n"
          f"wall built: {t['wall_path']}")

    print("\nadmission law (bench suite, in-process)...")
    v = teacher.admit(t["seed_path"])
    print(f"  baseline (fresh) : {teacher._fmt(v['baseline'])}"
          f"   route {v['baseline']['route'][0]}/{v['baseline']['route'][1]}")
    print(f"  candidate (+{json.load(open(t['seed_path'], encoding='utf-8'))['domain']})  : "
          f"{teacher._fmt(v['candidate'])}   route {v['candidate']['route'][0]}/"
          f"{v['candidate']['route'][1]}")
    print(f"  recorded baseline: {RECORDED_BASELINE['total'][0]}/"
          f"{RECORDED_BASELINE['total'][1]} (route {RECORDED_BASELINE['route'][0]}"
          f"/{RECORDED_BASELINE['route'][1]})"
          + ("  [fresh baseline DRIFTED — see above]" if v["drift"] else "  [matches]"))
    for kind in ("route", "honest", "carry", "bigwall"):
        bp, bn = v["baseline"][kind]
        cp, cn = v["candidate"][kind]
        mark = "=" if (bp, bn) == (cp, cn) else ("UP" if cp > bp else "DOWN")
        print(f"    {kind:8s} {bp}/{bn} -> {cp}/{cn}  {mark}")
    print(f"  gate: overall >= 90%: {'OK' if v['overall_ok'] else 'FAIL'} | "
          f"no route regression: {'OK' if v['route_ok'] else 'FAIL'}")
    verdict = "ADMITTED — joined agents\\" if v["admitted"] \
        else "QUARANTINED — seed stays in taught\\, agents\\ untouched"
    print(f"  VERDICT: {verdict}")

    # AFTER — fresh fleet either way; ask the original question again.
    buf2 = io.StringIO()
    with contextlib.redirect_stdout(buf2):
        fleet2 = mortar.Fleet()
    after = fleet2.ask_bm25(question)
    print(f"\nAFTER : {after}")
    print(f"\nhonest ledger: BEFORE {'refused' if before.startswith('[no wall') else before[:40]}"
          f" -> AFTER {'refused' if after.startswith('[no wall') else 'answered'}")


if __name__ == "__main__":
    main()
