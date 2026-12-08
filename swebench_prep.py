#!/usr/bin/env python
"""
MORTAR Tier-B SWE-bench Lite sample download plan (one repo).

Pipeline:
  1. Fetch SWE-bench Lite dev-split task metadata from the HF datasets-server
     (rows API; the full dev_lite.jsonl.gz is never downloaded).
  2. Group by repo, keep repos with >= MIN_TASKS tasks in the sample.
  3. Measure each candidate repo's working-tree size at its base commits
     (GitHub trees API, blob bytes only) and pick the SMALLEST.
  4. Shallow + blobless clone the winner into swe_repos/<name>/, then
     fetch + checkout each chosen task's base_commit.
  5. Write data/swebench_lite_tasks.jsonl (instance_id, repo, base_commit,
     problem_statement [2000 chars], test_patch, gold_patch).
  6. Verify the tasks file and report sizes + Tier-B transfer-time estimate
     at the thin 2.5 MB/s line.

CREATES ONLY: this file, data/swebench_lite_tasks.jsonl, swe_repos/<repo>/.
Everything else in mortar/ is READ-ONLY.
"""

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

MORTAR = Path(__file__).resolve().parent
REPO_DIR = MORTAR / "swe_repos"
TASKS_PATH = MORTAR / "data" / "swebench_lite_tasks.jsonl"

DATASETS_ROWS_URL = (
    "https://datasets-server.huggingface.co/rows"
    "?dataset=princeton-nlp/SWE-bench_Lite&config=default"
    "&split=dev&offset=0&length=100"
)
GITHUB_TOKEN = None  # unauthenticated; 60 req/hr is plenty

MIN_TASKS = 3          # a chosen repo must have this many sample tasks
MAX_TASKS = 5          # and this many will be selected
PROBLEM_STATEMENT_CHARS = 2000
LINK_MB_S = 2.5        # thin-line rate for the time estimate

# Stated shallow-clone sizes for the remaining Tier-B repos (owner brief).
TIER_B_REMAINING_MB = {
    "sympy": 80.0,
    "django": 150.0,
    "astropy": 120.0,
}


def http_json(url: str, retries: int = 3) -> dict:
    """GET a URL and parse JSON, with retries for the flaky thin line."""
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "mortar-swebench-prep/1.0",
                    **({"Authorization": f"Bearer {GITHUB_TOKEN}"} if GITHUB_TOKEN else {}),
                },
            )
            with urllib.request.urlopen(req, timeout=90) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 - report and retry
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"GET {url} failed after {retries} tries: {last}")


def run_git(args, cwd=None, check=True):
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        check=check,
    )


def fetch_dev_rows() -> list[dict]:
    """Step 1: task instances from HF datasets-server (dev split, 23 rows)."""
    data = http_json(DATASETS_ROWS_URL)
    rows = [r["row"] for r in data.get("rows", [])]
    total = data.get("num_rows_total")
    print(f"[1] metadata source: HF datasets-server rows API "
          f"(SWE-bench_Lite, config=default, split=dev)")
    print(f"    fetched {len(rows)} of {total} task instances")
    return rows


def measure_repo_trees(repo: str, shas: list[str]) -> tuple[float, float]:
    """Working-tree blob bytes at each base commit -> (avg MB, total MB)."""
    totals = []
    for sha in shas:
        data = http_json(
            f"https://api.github.com/repos/{repo}/git/trees/{sha}?recursive=1"
        )
        if data.get("truncated"):
            print(f"    ! tree listing truncated for {repo}@{sha[:10]} (size is a floor)")
        totals.append(sum(t.get("size", 0) for t in data.get("tree", []) if t["type"] == "blob"))
        time.sleep(0.2)
    mb = [b / 1e6 for b in totals]
    return (sum(mb) / len(mb), sum(mb))


def choose_repo(rows: list[dict]) -> tuple[str, list[dict], list[dict]]:
    """Steps 2-3: smallest-clone repo with enough tasks in the sample."""
    by_repo: dict[str, list[dict]] = {}
    for r in rows:
        by_repo.setdefault(r["repo"], []).append(r)

    candidates = []
    for repo, items in sorted(by_repo.items()):
        mark = "candidate" if len(items) >= MIN_TASKS else "skip (<3 tasks)"
        print(f"    {repo:34s} {len(items)} tasks -> {mark}")
        if len(items) >= MIN_TASKS:
            candidates.append((repo, items))

    if not candidates:
        raise RuntimeError("no repo in the sample has >=3 tasks")

    print(f"[3] measuring working-tree size at base commits (GitHub trees API):")
    measured = []
    for repo, items in candidates:
        try:
            avg_mb, total_mb = measure_repo_trees(
                repo, [it["base_commit"] for it in items]
            )
        except Exception as exc:  # noqa: BLE001
            print(f"    {repo:34s} measure FAILED ({exc}); excluded")
            continue
        print(f"    {repo:34s} {avg_mb:6.1f} MB/commit  ({total_mb:6.1f} MB over {len(items)} commits)")
        measured.append((total_mb, avg_mb, repo, items))

    if not measured:
        raise RuntimeError("every candidate repo failed to measure")

    total_mb, avg_mb, repo, items = min(measured, key=lambda m: m[0])
    print(f"    -> SMALLEST: {repo} (~{avg_mb:.1f} MB working tree per commit)")
    chosen = sorted(items, key=lambda r: r["instance_id"])[:MAX_TASKS]
    return repo, chosen, [c[:3] for c in sorted(measured)]


def clone_repo(repo: str) -> Path:
    """Step 4a: shallow + blobless clone keeps it small."""
    name = repo.split("/")[-1]
    dest = REPO_DIR / name
    if (dest / ".git").exists():
        print(f"[4] clone already present: {dest}")
        return dest
    REPO_DIR.mkdir(exist_ok=True)
    print(f"[4] git clone --depth 1 --filter=blob:none https://github.com/{repo}")
    run_git(["clone", "--depth", "1", "--filter=blob:none",
             f"https://github.com/{repo}.git", str(dest)])
    return dest


def checkout_task(repo_dir: Path, base_commit: str) -> bool:
    """Fetch one base commit (shallow) and check it out; verify HEAD."""
    sha = run_git(["rev-parse", base_commit], cwd=repo_dir).stdout.strip()
    if sha != base_commit:
        run_git(["fetch", "--depth", "1", "origin", base_commit], cwd=repo_dir)
    run_git(["checkout", "--detach", "--force", base_commit], cwd=repo_dir)
    head = run_git(["rev-parse", "HEAD"], cwd=repo_dir).stdout.strip()
    return head == base_commit


def write_tasks(chosen: list[dict]) -> int:
    """Step 5: the curated jsonl for the Tier-B harness."""
    TASKS_PATH.parent.mkdir(exist_ok=True)
    n = 0
    with TASKS_PATH.open("w", encoding="utf-8", newline="\n") as fh:
        for t in chosen:
            fh.write(json.dumps({
                "instance_id": t["instance_id"],
                "repo": t["repo"],
                "base_commit": t["base_commit"],
                "problem_statement": t["problem_statement"][:PROBLEM_STATEMENT_CHARS],
                "test_patch": t["test_patch"],
                "gold_patch": t["patch"],  # the real fix, used for scoring
            }, ensure_ascii=False) + "\n")
            n += 1
    return n


def verify_tasks() -> dict:
    """Step 6: >=3 entries, every field non-empty, clones check out."""
    entries = [json.loads(line) for line in TASKS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    required = ["instance_id", "repo", "base_commit", "problem_statement", "test_patch", "gold_patch"]
    problems = []
    if len(entries) < MIN_TASKS:
        problems.append(f"only {len(entries)} entries")
    for i, e in enumerate(entries):
        for field in required:
            if not isinstance(e.get(field), str) or not e[field].strip():
                problems.append(f"entry {i} field '{field}' empty")
    repos = {e["repo"] for e in entries}
    checks = {}
    for repo in repos:
        name = repo.split("/")[-1]
        repo_dir = REPO_DIR / name
        for e in [x for x in entries if x["repo"] == repo]:
            ok = checkout_task(repo_dir, e["base_commit"])
            checks[e["instance_id"]] = ok
    failed = [k for k, v in checks.items() if not v]
    if failed:
        problems.append(f"checkout failed for: {failed}")
    return {"entries": len(entries), "checks": checks, "problems": problems}


def du_mb(path: Path) -> float:
    out = subprocess.run(["du", "-sb", str(path)], capture_output=True, text=True)
    try:
        return int(out.stdout.split()[0]) / 1e6
    except Exception:  # noqa: BLE001
        return 0.0


def report(repo: str, rows: list[dict], chosen: list[dict]) -> None:
    repo_dir = REPO_DIR / repo.split("/")[-1]
    clone_mb = du_mb(repo_dir)
    tasks_mb = du_mb(TASKS_PATH) / 1000.0
    head = run_git(["rev-parse", "HEAD"], cwd=repo_dir).stdout.strip()[:12]

    print("\n=== SIZES ===")
    print(f"metadata (datasets-server fetch, in-memory): ~{len(json.dumps(rows)) / 1e3:.0f} KB")
    print(f"tasks file {TASKS_PATH.name}: {TASKS_PATH.stat().st_size / 1e3:.1f} KB")
    print(f"clone {repo_dir.name}/ (depth1+blobless, checked out @ {head}): {clone_mb:.1f} MB")

    print("\n=== TIER-B ESTIMATE at 2.5 MB/s ===")
    total_mb = 0.0
    for name, mb in TIER_B_REMAINING_MB.items():
        secs = mb / LINK_MB_S
        total_mb += mb
        print(f"    {name:10s} ~{mb:5.0f} MB -> {secs:5.0f} s ({secs / 60:4.1f} min)")
    astroid_mb = clone_mb
    total_mb += astroid_mb
    print(f"    astroid    ~{astroid_mb:5.1f} MB (measured) -> {astroid_mb / LINK_MB_S:5.0f} s")
    print(f"    TOTAL ~{total_mb:.0f} MB -> {total_mb / LINK_MB_S:5.0f} s "
          f"({total_mb / LINK_MB_S / 60:.1f} min) at 2.5 MB/s")
    print("    (plain --depth 1 clones; --filter=blob:none cuts the big repos further)")


def main() -> int:
    rows = fetch_dev_rows()
    repo, chosen, _all = choose_repo(rows)
    print(f"    chosen tasks: {', '.join(t['instance_id'] for t in chosen)}")

    repo_dir = clone_repo(repo)
    print("[4] fetching + checking out base commits:")
    for t in chosen:
        t0 = time.time()
        checkout_task(repo_dir, t["base_commit"])
        print(f"    {t['instance_id']:28s} @ {t['base_commit'][:12]} "
              f"({time.time() - t0:.1f} s)")

    n = write_tasks(chosen)
    print(f"[5] wrote {n} tasks -> {TASKS_PATH}")

    v = verify_tasks()
    print("[6] VERIFY:")
    for iid, ok in v["checks"].items():
        print(f"    checkout {iid:28s}: {'OK' if ok else 'FAIL'}")
    if v["problems"]:
        print("    PROBLEMS: " + "; ".join(v["problems"]))
        return 1
    print(f"    tasks file: {v['entries']} entries, all fields non-empty -> PASS")

    report(repo, rows, chosen)
    return 0


if __name__ == "__main__":
    sys.exit(main())
