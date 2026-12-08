"""MORTAR sensors — M12 observation lane. REAL physical telemetry from Lappy.

One batched ssh call per sample reads Lappy's live kernel counters:
  CPU load  /proc/loadavg (field 1)
  memory %  free -b, used/total
  disk %    df /, used column
  CPU temp  /sys/class/thermal/thermal_zone0/temp (millidegrees; may be
            unreadable on some hardware — skipped honestly, never invented)

LAWS:
- every value comes from a real reading of the machine — NO synthetic facts.
- skips are honest: a metric that could not be read is absent and named.
- NO clock ordering: samples append in ARRIVAL order (the time law); the
  sample sequence number is recorded as the position evidence.
- answers come from LEDGER POSITIONS ONLY — no LLM, no interpolation.

Run: python sensors.py            (demo: 3 samples 5s apart -> Ledger -> answers)
     python sensors.py --stream N (N samples 30s apart -> data/observations.jsonl)
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from bus import Bus, Signal
from ledger import Ledger

LAPPY_HOST = "aaron@192.168.0.33"
LAPPY_PASS = "7243"
STREAM_PATH = Path(__file__).resolve().parent / "data" / "observations.jsonl"
STREAM_INTERVAL = 30     # seconds between stream samples
DEMO_INTERVAL = 5        # seconds between demo samples

PROVENANCE = "observation"
DOMAIN = "lappy"

# One batched call per sample: every metric in a single ssh round trip,
# delimited by markers so parsing is positional, not guessed.
REMOTE_CMD = (
    "echo MARK_LOAD; cat /proc/loadavg; "
    "echo MARK_MEM; free -b | awk 'NR==2{printf \"%.0f\", $3/$2*100}'; "
    "echo MARK_DISK; df / | awk 'NR==2{print $5}' | tr -d '%'; "
    "echo MARK_TEMP; cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null; "
    "echo MARK_END"
)

# metric key -> (Signal obj name, payload unit)
METRICS = {
    "cpu_load":   ("cpu load",   "load"),
    "memory_pct": ("memory used", "% of RAM"),
    "disk_pct":   ("disk used",  "% of /"),
    "cpu_temp_c": ("cpu temp",   "degC"),
}


# ---------------------------------------------------------------------------
def _section(text, start, end):
    """Text between two markers ("" if the marker pair is missing)."""
    i = text.find(start)
    if i < 0:
        return ""
    body = text[i + len(start):]
    j = body.find(end) if end else -1
    return body if j < 0 else body[:j]


def _to_float(s):
    s = (s or "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def sample_once():
    """One sample from Lappy: one ssh call, positional parse.

    Returns (readings, skipped): readings maps only metrics actually read;
    skipped names every metric that could not be read, with the reason.
    Honest skips — no value is ever invented.
    """
    readings, skipped = {}, []
    try:
        out = subprocess.run(
            ["sshpass", "-p", LAPPY_PASS, "ssh",
             "-o", "ConnectTimeout=8", "-o", "StrictHostKeyChecking=no",
             LAPPY_HOST, REMOTE_CMD],
            capture_output=True, text=True, timeout=25)
        text = out.stdout
    except (subprocess.TimeoutExpired, OSError) as e:
        return {}, [f"ssh unreachable ({e.__class__.__name__})"]

    load = _to_float(_section(text, "MARK_LOAD", "MARK_MEM").split()[0]
                     if _section(text, "MARK_LOAD", "MARK_MEM").split() else None)
    if load is None:
        skipped.append("cpu_load (loadavg unreadable)")
    else:
        readings["cpu_load"] = load

    mem = _to_float(_section(text, "MARK_MEM", "MARK_DISK"))
    if mem is None:
        skipped.append("memory_pct (free -b unreadable)")
    else:
        readings["memory_pct"] = int(mem)

    disk = _to_float(_section(text, "MARK_DISK", "MARK_TEMP"))
    if disk is None:
        skipped.append("disk_pct (df unreadable)")
    else:
        readings["disk_pct"] = int(disk)

    temp_raw = _section(text, "MARK_TEMP", "MARK_END").strip()
    if temp_raw == "":
        skipped.append("cpu_temp_c (thermal_zone0 not readable on this host)")
    else:
        temp = _to_float(temp_raw)
        if temp is None:
            skipped.append("cpu_temp_c (unreadable value)")
        else:
            readings["cpu_temp_c"] = temp / 1000.0  # millidegrees -> degC

    return readings, skipped


# ---------------------------------------------------------------------------
def _log_of(fleet_or_ledger):
    """(log list, emit fn) for a Bus, a Ledger, or a plain list."""
    if isinstance(fleet_or_ledger, Bus):
        return fleet_or_ledger.log, fleet_or_ledger.emit
    log = getattr(fleet_or_ledger, "log", fleet_or_ledger)
    if isinstance(fleet_or_ledger, Ledger):
        return fleet_or_ledger.log, fleet_or_ledger.log.append
    return log, log.append


def observe(fleet_or_ledger, readings, seq):
    """Emit one Signal per real reading into a Ledger-compatible log.

    Each Signal: (domain "lappy", obj, act "measured") with the VALUE in the
    payload, plus the sample sequence number as the position evidence and
    provenance "observation". Append order = log order = the time.
    Returns the emitted signals, in log order.
    """
    log, emit = _log_of(fleet_or_ledger)
    emitted = []
    for key, value in readings.items():
        obj, unit = METRICS[key]
        sig = Signal(DOMAIN, obj, "measured", payload={
            "metric": key, "value": value, "unit": unit,
            "seq": seq, "provenance": PROVENANCE,
        })
        emit(sig)
        emitted.append((log.index(sig), sig))  # position = arrival order
    return emitted


# ---------------------------------------------------------------------------
# Answers — computed from ledger positions ONLY. Deterministic given the
# same readings; every answer carries its evidence class.
# ---------------------------------------------------------------------------
OBS = "OBSERVATION (direct)"
UNK = "UNKNOWN"


def _by_seq(led, obj, seq):
    """The reading of one object at one sample seq, as (position, value) or None."""
    for i, s in led.history({"domain": DOMAIN, "obj": obj, "act": "measured"}):
        if s.payload.get("seq") == seq:
            return i, s.payload["value"]
    return None


def answer_cpu_load_at(led, seq):
    hit = _by_seq(led, "cpu load", seq)
    if hit is None:
        return UNK, f"no cpu-load reading for sample {seq} in the ledger"
    pos, val = hit
    return OBS, f"cpu load was {val:g} at sample {seq} (log position #{pos}, payload seq={seq})"


def answer_memory_trend(led, a, b):
    ha = _by_seq(led, "memory used", a)
    hb = _by_seq(led, "memory used", b)
    if ha is None or hb is None:
        missing = a if ha is None else b
        return UNK, f"no memory reading for sample {missing} in the ledger"
    pa, va = ha
    pb, vb = hb
    if pa >= pb:
        return UNK, f"positions out of order (#{pa} !< #{pb}) — cannot compare"
    verb = "rose" if vb > va else "fell" if vb < va else "held flat"
    return OBS, (f"memory {verb} from {va}% (sample {a}, #{pa}) "
                 f"to {vb}% (sample {b}, #{pb})")


def answer_disk_now(led):
    hit = led.last({"domain": DOMAIN, "obj": "disk used", "act": "measured"})
    if hit is None:
        return UNK, "no disk reading in the ledger"
    pos, sig = hit
    return OBS, (f"disk used {sig.payload['value']:g}% of / (latest observation: "
                 f"sample {sig.payload['seq']}, log position #{pos})")


# ---------------------------------------------------------------------------
def _append_jsonl(seq, readings, skipped):
    """One line: {"seq", "readings", "provenance": "observation"} (+ honest skips)."""
    rec = {"seq": seq, "readings": readings, "provenance": PROVENANCE}
    if skipped:
        rec["skipped"] = skipped
    STREAM_PATH.parent.mkdir(parents=True, exist_ok=True)
    with STREAM_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def _next_seq():
    """Stream seq continues the accumulated history (max existing seq + 1)."""
    last = 0
    if STREAM_PATH.exists():
        for line in STREAM_PATH.read_text(encoding="utf-8").splitlines():
            try:
                last = max(last, int(json.loads(line)["seq"]))
            except (ValueError, KeyError, json.JSONDecodeError):
                pass
    return last + 1


def stream(n):
    """--stream N: N samples at 30s intervals, appended in arrival order."""
    print(f"=== streaming {n} sample(s) at {STREAM_INTERVAL}s -> {STREAM_PATH.name} ===")
    seq = _next_seq() - 1
    for k in range(n):
        seq += 1
        readings, skipped = sample_once()
        _append_jsonl(seq, readings, skipped)
        print(f"  sample {seq}: {json.dumps(readings)}"
              + (f"  [skipped: {'; '.join(skipped)}]" if skipped else ""))
        if k < n - 1:
            time.sleep(STREAM_INTERVAL)
    print(f"appended {n} sample(s); seq {seq - n + 1}..{seq} (arrival order, no clocks)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stream", type=int, metavar="N",
                    help="take N samples 30s apart, append to data/observations.jsonl")
    args = ap.parse_args()
    if args.stream is not None:
        stream(args.stream)
        return

    print("=== M12 observation lane — 3 real samples from Lappy, 5s apart ===")
    bus = Bus()
    led = Ledger(bus)
    seq = 0
    all_skipped = []
    for k in range(3):
        seq += 1
        readings, skipped = sample_once()
        emitted = observe(bus, readings, seq)
        all_skipped.extend(skipped)
        print(f"  sample {seq}: {json.dumps(readings)}"
              + (f"  [skipped: {'; '.join(skipped)}]" if skipped else ""))
        for pos, sig in emitted:
            print(f"      #{pos:<3} ({sig.domain}, {sig.obj}, {sig.act}) "
                  f"value={sig.payload['value']:g} {sig.payload['unit']}")
        if k < 2:
            time.sleep(DEMO_INTERVAL)

    print(f"\n=== ledger: {len(bus.log)} observation signals, order = position ===")

    print("\n=== answers FROM THE LEDGER POSITIONS ONLY ===")
    cls, text = answer_cpu_load_at(led, 2)
    print(f"Q1: what was the cpu load at sample 2?")
    print(f"A1: [{cls}] {text}")
    cls, text = answer_memory_trend(led, 1, 3)
    print(f"Q2: did memory rise or fall between sample 1 and 3?")
    print(f"A2: [{cls}] {text}")
    cls, text = answer_disk_now(led)
    print(f"Q3: what is the current disk state?")
    print(f"A3: [{cls}] {text}")
    if all_skipped:
        print(f"honest skips this run: {'; '.join(all_skipped)}")


if __name__ == "__main__":
    main()
