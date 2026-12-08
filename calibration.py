"""MORTAR Tier-2 calibration bank: 30 cited-truth scenarios + deterministic evaluator.

Scenario builder writes data/calibration_scenarios.jsonl from compact dicts in code.
The evaluator resolves each chain link's validity conditions against the facts
(numbers from facts, draws vs ratings, sun vs no-sun) -> predicted P in {0,1}
-> Brier score vs `expected`. Deterministic. Disagreements (evaluator vs the
seed-signpost truth) are printed as the valuable failures.
"""
from __future__ import annotations

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "calibration_scenarios.jsonl")

# ---------------------------------------------------------------------------
# Scenario builder: (id, facts, chain, expected, truth_source)
# chain labels mirror the seed patches in agents/{battery,circuits,solar}.seed.json.
# ---------------------------------------------------------------------------
SCENARIOS = [
    ("s01", {"panel_watts": 300, "sun": "full", "shade": False, "controller_present": True,
             "charge_current": 8, "self_discharge": 1},
     ["solar.panel output", "solar.charge controller", "battery.charging"], True,
     "a full-sun panel delivers its rated watts through the controller, and charge current above self-discharge fills the cells"),
    ("s02", {"panel_watts": 300, "sun": "overcast", "cloud_cover": "heavy",
             "charge_current": 0.8, "self_discharge": 1.5},
     ["solar.cloud cover", "battery.charging"], False,
     "cloud cover thins the light until the charge current no longer exceeds the battery's own self-discharge"),
    ("s03", {"panel_watts": 200, "sun": "full", "shade": True,
             "charge_current": 0.4, "self_discharge": 1.0},
     ["solar.partial shading", "battery.charging"], False,
     "shade on one panel section drags its whole string down and stalls the charge below self-discharge"),
    ("s04", {"panel_watts": 300, "sun": "dawn", "daylight": True,
             "charge_current": 2, "self_discharge": 1},
     ["solar.dawn dusk", "battery.charging"], True,
     "dawn sun gives only a trickle, but any daylight still yields charge current above self-discharge"),
    ("s05", {"panel_watts": 300, "controller_present": True,
             "appliance_watts": 100, "battery_min_charge_watts": 50},
     ["solar.appliance priority"], True,
     "the controller feeds the switched-on appliance first and charges the battery with the 200W left over"),
    ("s06", {"panel_watts": 300, "controller_present": True, "controller_rating": 150,
             "charge_current": 8, "self_discharge": 1},
     ["solar.charge controller", "battery.charging"], True,
     "the controller throttles the oversize panel input but still manages a charge current above self-discharge into the battery"),
    ("s07", {"engine_running": True, "alternator_output_watts": 700, "needed_watts": 400},
     ["battery.alternator"], True,
     "an alternator tops the battery up only while its engine is running and feeds more than the battery needs"),
    ("s08", {"engine_running": False, "alternator_output_watts": 700, "needed_watts": 400},
     ["battery.alternator"], False,
     "engine off means no charge current no matter how long you wait"),
    ("s09", {"charger_output_watts": 300, "appliance_watts": 300, "self_discharge_watts": 20},
     ["battery.appliance load"], False,
     "whatever the appliance takes is charge that never reaches the cells, and a heavy load thins the charge to nothing"),
    ("s10", {"charger_output_watts": 300, "appliance_watts": 150, "self_discharge_watts": 20},
     ["battery.appliance load"], True,
     "a modest load leaves surplus above the self-discharge, so the cells still fill"),
    ("s11", {"overload_watts": 900, "charge_rating": 500},
     ["battery.disconnecting"], False,
     "an overload on the charge path trips the cutout, and the pack rests disconnected until the fault clears"),
    ("s12", {"temp_c": 25, "charge_current": 6, "self_discharge": 1},
     ["battery.temperature", "battery.charging"], True,
     "inside the comfortable temperature window the chemistry works and charge current above self-discharge fills the cells"),
    ("s13", {"flat_days": 120, "charge_current": 5, "self_discharge": 1},
     ["battery.sulfation"], False,
     "a battery left flat for months grows sulfate crystals that block the chemistry, so capacity drops below the printed rating for good"),
    ("s14", {"supply_rating_watts": 1000, "load1_watts": 600, "load2_watts": 500},
     ["circuits.overload"], True,
     "total draw of 1100W above the 1000W supply rating trips the protection before the wiring overheats"),
    ("s15", {"supply_rating_watts": 1000, "load1_watts": 600, "load2_watts": 300},
     ["circuits.overload"], False,
     "total draw of 900W sits inside the 1000W supply rating, so the breaker holds"),
    ("s16", {"series_devices": 3, "broken_index": 1},
     ["circuits.series"], False,
     "one device failing or unplugging in a series chain breaks the run for all of them"),
    ("s17", {"series_devices": 3},
     ["circuits.series"], True,
     "every device in an intact series chain passes the whole supply current through it, so all of them run"),
    ("s18", {"current_amps": 15, "fuse_rating_amps": 10},
     ["circuits.fuse"], True,
     "a fuse sacrifices itself the instant the current through it runs above its rating"),
    ("s19", {"current_amps": 8, "fuse_rating_amps": 10},
     ["circuits.fuse"], False,
     "current below the fuse rating keeps the thin link intact"),
    ("s20", {"shorted": True, "supply_rating_watts": 1000},
     ["circuits.short"], True,
     "a short gives the current a path with almost no resistance, so the supply dumps its whole output and protection opens immediately"),
    ("s21", {"supply_voltage": 12, "wire_drop_volts": 4, "device_min_voltage": 11},
     ["circuits.voltage drop"], False,
     "current flowing through resistance loses volts along the way, and 8V at the far end browns the device out"),
    ("s22", {"supply_voltage": 12, "wire_drop_volts": 0.5, "device_min_voltage": 11},
     ["circuits.voltage drop"], True,
     "half a volt of drop leaves 11.5V at the device, above the 11V it needs to run"),
    ("s23", {"supply_voltage": 12, "wire_ohms": 8, "device_min_amps": 3},
     ["circuits.resistance"], False,
     "resistance limits how much current the supply can push - 12V through 8 ohms gives 1.5A, below the 3A the device needs"),
    ("s24", {"branch_watts": [200, 300], "supply_rating_watts": 1000},
     ["circuits.parallel"], True,
     "each parallel branch draws its own current straight from the supply, and 500W total stays inside the 1000W rating"),
    ("s25", {"panel_watts": 300, "inverter_used": True, "bank_ah": 100, "battery_voltage": 12},
     ["solar.inverter loss"], False,
     "an inverter converting power wastes some of it as heat, so the bank never receives the full panel output"),
    ("s26", {"panel_watts": 400, "sun_hours": 5, "bank_ah": 100, "battery_voltage": 12},
     ["solar.battery bank"], True,
     "a right-sized bank charges only as fast as the panels allow, and 2000Wh of sun covers the 1200Wh it needs"),
    ("s27", {"panel_watts": 300, "sun_hours": 6, "bank_ah": 100, "battery_voltage": 12,
             "charge_current": 10, "self_discharge": 1},
     ["solar.battery bank", "battery.charging"], True,
     "the bank charges only as fast as the panels and controller allow, and charge current above self-discharge fills it within the day"),
    ("s28", {"capacity_ah": 100, "charge_current_amps": 10, "hours": 2},
     ["battery.capacity"], False,
     "a bigger pack stores more amp hours but fills slower at the same current - 100Ah at 10A needs ten hours, not two"),
    ("s29", {"pack_voltage": 13.2, "full_voltage": 13.2, "charge_current": 5, "self_discharge": 1},
     ["battery.voltage"], False,
     "charging past the full-mark voltage wastes power and stresses the cells without adding usable charge"),
    ("s30", {"temp_c": 60, "charge_current": 5, "self_discharge": 1},
     ["battery.temperature", "battery.charging"], False,
     "a cooked pack outside the comfortable window is damaged by charging, and the protection steps in to stop it"),
]


def build_bank() -> None:
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        for sid, facts, chain, expected, truth in SCENARIOS:
            fh.write(json.dumps({
                "id": sid, "facts": facts, "chain": chain,
                "expected": expected, "truth_source": truth,
            }) + "\n")


# ---------------------------------------------------------------------------
# Evaluator: chain link -> validity condition resolved against the facts.
# Each link returns True when its physical requirement holds.
# ---------------------------------------------------------------------------
def _loads(f: dict) -> float:
    return sum(v for k, v in f.items() if k.startswith("load") and k.endswith("_watts")
               and isinstance(v, (int, float)))


CHECKS = {
    # battery (battery.seed.json signposts)
    "battery.charging": lambda f: f.get("charge_current", 0) > f.get("self_discharge", 0),
    "battery.disconnecting": lambda f: f.get("overload_watts", 0) <= f.get("charge_rating", 10 ** 9),
    "battery.capacity": lambda f: f.get("capacity_ah", 0) / max(f.get("charge_current_amps", 1e-9), 1e-9) <= f.get("hours", 0),
    "battery.appliance load": lambda f: (f.get("charger_output_watts", 0) - f.get("appliance_watts", 0)) > f.get("self_discharge_watts", 0),
    "battery.sulfation": lambda f: f.get("flat_days", 0) <= 14,
    "battery.voltage": lambda f: f.get("pack_voltage", 0) < f.get("full_voltage", 10 ** 9),
    "battery.temperature": lambda f: -5 <= f.get("temp_c", 25) <= 45,
    "battery.alternator": lambda f: bool(f.get("engine_running", False)) and f.get("alternator_output_watts", 0) >= f.get("needed_watts", 0),
    # circuits (circuits.seed.json signposts)
    "circuits.load": lambda f: _loads(f) <= f.get("supply_rating_watts", 10 ** 9),
    "circuits.overload": lambda f: _loads(f) > f.get("supply_rating_watts", 10 ** 9),
    "circuits.series": lambda f: f.get("broken_index") is None,
    "circuits.parallel": lambda f: sum(f.get("branch_watts", [])) <= f.get("supply_rating_watts", 10 ** 9),
    "circuits.fuse": lambda f: f.get("current_amps", 0) > f.get("fuse_rating_amps", 10 ** 9),
    "circuits.resistance": lambda f: f.get("supply_voltage", 0) / max(f.get("wire_ohms", 1e-9), 1e-9) >= f.get("device_min_amps", 10 ** 9),
    "circuits.short": lambda f: f.get("shorted", False) is True,
    "circuits.voltage drop": lambda f: f.get("supply_voltage", 0) - f.get("wire_drop_volts", 0) >= f.get("device_min_voltage", 10 ** 9),
    # solar (solar.seed.json signposts)
    "solar.panel output": lambda f: f.get("sun") == "full" and not f.get("shade", False),
    "solar.charge controller": lambda f: f.get("controller_present", False) is True,
    "solar.cloud cover": lambda f: f.get("cloud_cover", "clear") != "heavy",
    "solar.partial shading": lambda f: not f.get("shade", False),
    "solar.appliance priority": lambda f: f.get("panel_watts", 0) - f.get("appliance_watts", 0) >= f.get("battery_min_charge_watts", 0),
    "solar.battery bank": lambda f: f.get("panel_watts", 0) * f.get("sun_hours", 0) >= f.get("bank_ah", 0) * f.get("battery_voltage", 0),
    "solar.inverter loss": lambda f: not f.get("inverter_used", False),
    "solar.dawn dusk": lambda f: f.get("daylight", False) is True or f.get("sun") not in (None, "night"),
}


def evaluate(scenario: dict) -> int:
    """Resolve the causal chain against facts -> predicted P in {0,1}."""
    facts = scenario["facts"]
    for link in scenario["chain"]:
        check = CHECKS.get(link)
        if check is None:
            return 0  # unknown mechanism -> cannot validate -> fail closed
        if not check(facts):
            return 0
    return 1


def main() -> None:
    build_bank()
    scenarios = []
    with open(OUT, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                scenarios.append(json.loads(line))

    total = len(scenarios)
    brier = 0.0
    agree = 0
    disagreements = []
    for sc in scenarios:
        p = evaluate(sc)
        brier += (p - (1 if sc["expected"] else 0)) ** 2
        if p == (1 if sc["expected"] else 0):
            agree += 1
        else:
            disagreements.append((sc["id"], sc["chain"], sc["expected"], p, sc["truth_source"]))
    brier /= total

    print(f"TIER-2 CALIBRATION BANK  ({total} scenarios, 15 true / "
          f"{sum(1 for s in scenarios if not s['expected'])} false)")
    print(f"brier_score: {brier:.4f}  (target <= 0.15)")
    print(f"agreement:   {agree}/{total}")
    if disagreements:
        print("disagreements (evaluator vs seed-signpost wall physics):")
        for sid, chain, expected, p, truth in disagreements:
            print(f"  {sid}  chain={chain}  expected={expected}  predicted={p}")
            print(f"      truth: {truth}")
    else:
        print("disagreements: none - evaluator matches every cited truth")


if __name__ == "__main__":
    main()
