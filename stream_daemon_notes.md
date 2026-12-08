# Stream daemon notes — sensors_local on Lappy (appended 2026-12-09)

MORTAR reality-ingestion now runs CONTINUOUSLY: `/home/aaron/mortar/sensors_local.py`
samples Lappy locally (no ssh hop — the telemetry is local on the box) every 30s and
appends one line to `/home/aaron/mortar/data/observations_live.jsonl`. Same schema and
laws as `sensors.py --stream` (which was copied to `/home/aaron/mortar/sensors.py` for
reference): `{"seq": N, "readings": {...}, "provenance": "observation"}` (+ `"skipped"`
only when a metric is honestly unreadable). Sources: `/proc/loadavg` (cpu_load),
`free -b` used/total (memory_pct), `df /` used% (disk_pct),
`/sys/class/thermal/thermal_zone0/temp`/1000 (cpu_temp_c, currently 20.0 degC).
Stdlib only, venv `/home/aaron/ssa-train-venv/bin/python`.

## Launch command (fresh start; ssh RETURNS in <1s)

    sshpass -p '7243' ssh aaron@192.168.0.33 "nohup bash -c 'cd /home/aaron/mortar && exec setsid /home/aaron/ssa-train-venv/bin/python sensors_local.py >> sensors_local.log 2>&1 < /dev/null' < /dev/null >/dev/null 2>&1 &"

GOTCHA: the plain form `ssh host "cd ... && setsid nohup python ... &"` starts the
daemon fine but the ssh client HANGS forever — the intermediate shell keeps the ssh
channel open. The wrapper above (`exec setsid` + all three fds detached) returns
immediately. Verified 2026-12-09 (0.4s return).

## Restart command (kill old first, then launch — two separate ssh calls)

    sshpass -p '7243' ssh aaron@192.168.0.33 "pkill -f '[s]ensors_local.py'"
    # (then the launch command above)

The `[s]` bracket trick stops pkill matching its own remote shell. Verified: old PID
310603 died, new PID 312174 came up, and seq CONTINUED at 15 (no collision — the
daemon reads max existing seq + 1 from the jsonl on start).

## File locations (all on Lappy)

- `/home/aaron/mortar/sensors_local.py` — the continuous local sampler (159 lines)
- `/home/aaron/mortar/sensors.py` — Rog's M12 sensors.py copied over (reference twin)
- `/home/aaron/mortar/data/observations_live.jsonl` — the live stream (one line/30s)
- `/home/aaron/mortar/sensors_local.log` — daemon stdout (sample echoes + start lines)

## Verification receipt (2026-12-09, 04:53-05:02 UTC)

- Start: 6 samples within ~3 min; check A = 7 lines (seq 1-7, provenance on all 7).
- Check B, 2 min later: 12 lines (seq 1-12) — +5 samples in 130s = exact 30s cadence.
- Disconnect survival: launch ssh client killed; daemon survived (fresh ssh, same PID).
- Restart: seq continued 15, no collision; check C 2 min after restart = 19 lines,
  19/19 lines carry `"provenance": "observation"`.
- Values are real and move with the machine: cpu_load 0.10-0.48 (spike caught at
  seq 12), memory_pct 7 -> 8 -> 14, disk_pct 99 (matches df: 437G/468G), cpu_temp_c
  20.0 (thermal_zone0 raw 20000 millidegrees).

## Honest note — hardening TODO

This is a `setsid nohup` process: it survives ssh disconnects and terminal closes,
but it DIES ON REBOOT (nohup does not resurrect anything after the machine restarts).
If Lappy reboots, the stream stops until relaunched. The future hardening is a systemd
user unit (`~/.config/systemd/user/mortar-sensors.service` + `loginctl enable-linger
aaron`) or a plain system unit — that gives auto-restart on reboot and crash. Not done
here (out of scope for this task). Until then: after any Lappy reboot, re-run the
launch command above; seq continues correctly from the existing jsonl.
