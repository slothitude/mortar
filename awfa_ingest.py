"""AWFA ingest step 2 — manual -> firstaid wall patches (owner: "mortar first
aid with images", 2026-12-10).

Reads the AWFA First Aid E-Manual Vs7.4 text layer + the OpenCV figure
inventory (awfa_extract.py) and distills the treatment topics into
firstaid.seed.json patches:

  patch = {object, object_keywords, action, action_keywords, signposts,
           images, provenance}

- signposts are EXTRACTIVE: sentences from the manual's own care/treatment
  text, clause-split on "; ", length-bounded. Nothing is invented here; the
  wall's provenance carries the manual as source.
- images: figure files whose page falls inside the topic's page range
  (logical names; the console maps them to served assets).
- patches whose object already exists in the curated seed are SUPERSEDED
  (the manual replaces folk-seed entries; the superseded list is printed).
- every patch carries explicit per-patch provenance — the seed's old
  seed-level provenance would otherwise leak onto the manual patches.

Run:  python awfa_ingest.py   -> rewrites agents/firstaid.seed.json (git
tracked; revert restores) and rebuilds the wall via mortar.build_agent_wall.
"""
import json
import os
import re
import sys

import fitz

import mortar

HERE = os.path.dirname(os.path.abspath(__file__))
SEED_PATH = os.path.join(HERE, "agents", "firstaid.seed.json")
INVENTORY = os.path.join(HERE, "data", "awfa_images.json")
PDF_DEFAULT = r"C:\Users\aaron\Downloads\AWFA First Aid E-Manual Vs7.4.pdf"

AWFA_PROV = {"source": "AWFA First Aid E-Manual Vs7.4 (owner-supplied PDF)",
             "confidence": "documented"}
OLD_PROV = {"source": "seed", "confidence": "curated"}

HEADER_RE = re.compile(r"AWFA First Aid E-Manual Vs7\.4|^\s*\d+ of 131\s*$")

# the PDF's text layer uses cp1252-ish glyphs that fitz hands back raw, and
# hard-wraps sentences at column width — normalize glyphs, then re-join
# continuation lines (a line without terminal punctuation followed by a
# lowercase start is the SAME sentence; species name-lists join into one
# overlong line and fall out of the length window on their own)
FIXES = [("�", ""), ("’", "'"), ("‘", "'"),
         ("“", '"'), ("”", '"'), ("—", "-"), ("–", "-")]


def _fix(s):
    for a, b in FIXES:
        s = s.replace(a, b)
    return s


def join_lines(lines):
    """Re-merge PDF hard-wraps: a line that doesn't end a sentence and is
    followed by a lowercase-starting line continues that sentence."""
    out, buf = [], ""
    for ln in lines:
        ln = _fix(ln)
        if not buf:
            buf = ln
        elif buf[-1] in ".:;?!":
            out.append(buf)
            buf = ln
        elif ln[:1].islower():
            buf += " " + ln
        else:
            out.append(buf)
            buf = ln
    if buf:
        out.append(buf)
    return out

# the treatment topics worth a wall entry. pages = inclusive TOC range;
# care = the subsection heading whose text becomes the signposts (falls back
# to the whole topic range when the range has no such heading).
TOPICS = [
    dict(object="cpr", action="resuscitate", pages=(33, 36), care="Cardiopulmonary Resuscitation (CPR)",
         object_keywords=["cpr", "resuscitation", "cardiopulmonary resuscitation", "not breathing", "no pulse"],
         action_keywords=["resuscitate", "compressions", "rescue breaths", "revive", "30:2"]),
    dict(object="drsabcd", action="assess", pages=(25, 31), care=None,
         object_keywords=["drsabcd", "danger", "response", "send for help", "airway", "primary survey"],
         action_keywords=["assess", "check response", "open airway", "scene safety"]),
    dict(object="defibrillator", action="use", pages=(35, 39), care="Defibrillation",
         object_keywords=["aed", "defibrillator", "automatic external defibrillator", "defib pads"],
         action_keywords=["use", "shock", "pads", "attach"]),
    dict(object="choking", action="clear", pages=(40, 42), care=None,
         object_keywords=["choking", "airway obstruction", "blocked airway", "foreign body"],
         action_keywords=["clear", "back blows", "chest thrusts", "cough", "obstruction"]),
    dict(object="heart attack", action="treat", pages=(43, 45), care="Heart Attack",
         object_keywords=["heart attack", "myocardial infarction", "chest pain", "cardiac"],
         action_keywords=["treat", "rest", "call 000", "angina"]),
    dict(object="stroke", action="recognise", pages=(46, 47), care="Signs and symptoms",
         object_keywords=["stroke", "fast", "face droop", "drooping", "arm weakness", "weak", "speech difficulty", "slurred", "numb", "paralysis"],
         action_keywords=["recognise", "signs", "symptoms", "fast test"]),
    dict(object="stroke", action="treat", pages=(46, 48), care="Care and treatment",
         object_keywords=["stroke", "fast test"],
         action_keywords=["treat", "care", "call 000", "recovery position"]),
    dict(object="seizure", action="treat", pages=(48, 50), care="Epileptic Seizures",
         object_keywords=["seizure", "fit", "convulsion", "epilepsy", "febrile convulsion"],
         action_keywords=["treat", "protect", "recovery position", "time it"]),
    dict(object="asthma", action="treat", pages=(51, 55), care="Care and treatment",
         object_keywords=["asthma", "wheeze", "puffer", "inhaler", "spacer", "asthma attack"],
         action_keywords=["treat", "puffer", "spacer", "4 puffs", "salbutamol"]),
    dict(object="anaphylaxis", action="treat", pages=(56, 60), care="Care and treatment",
         object_keywords=["anaphylaxis", "allergic reaction", "epipen", "anapen", "adrenaline autoinjector", "swelling", "hives", "kid", "child", "throat", "tongue", "swollen"],
         action_keywords=["treat", "autoinjector", "adrenaline", "inject", "call 000"]),
    dict(object="diabetes", action="treat", pages=(61, 63), care=None,
         object_keywords=["diabetes", "hypoglycaemia", "hyperglycaemia", "low blood sugar", "hypo"],
         action_keywords=["treat", "sugar", "glucose", "sweet drink"]),
    dict(object="drowning", action="treat", pages=(64, 64), care="Care and treatment",
         object_keywords=["drowning", "near drowning", "water rescue", "pool", "pulled out", "underwater", "breathing"],
         action_keywords=["treat", "rescue", "cpr", "resuscitate"]),
    dict(object="electric shock", action="treat", pages=(65, 65), care="Care and treatment",
         object_keywords=["electric shock", "electrocution", "live wire", "power lines"],
         action_keywords=["treat", "disconnect", "power", "cpr"]),
    dict(object="heat illness", action="treat", pages=(66, 68), care=None,
         object_keywords=["heat exhaustion", "heat stroke", "heat cramps", "dehydration", "hyperthermia", "overheating"],
         action_keywords=["treat", "cool", "shade", "water", "fan"]),
    dict(object="hypothermia", action="treat", pages=(69, 69), care="Care and treatment",
         object_keywords=["hypothermia", "cold exposure", "freezing", "low temperature", "shivering", "wet", "water", "fell in"],
         action_keywords=["treat", "warm", "blanket", "dry", "shelter"]),
    dict(object="hyperventilation", action="treat", pages=(70, 70), care="Care and treatment",
         object_keywords=["hyperventilation", "overbreathing", "panic breathing"],
         action_keywords=["treat", "calm", "reassure", "breathe"]),
    dict(object="sprain", action="treat", pages=(71, 73), care="Sprains",
         object_keywords=["sprain", "strain", "soft tissue injury", "twisted ankle", "rice"],
         action_keywords=["treat", "rest", "ice", "compression", "elevate", "rice"]),
    dict(object="fracture", action="treat", pages=(74, 76), care="Fractures",
         object_keywords=["fracture", "broken bone", "dislocation", "break", "wrist", "arm", "leg", "fall"],
         action_keywords=["treat", "immobilise", "sling", "splint", "do not move"]),
    dict(object="spinal injury", action="treat", pages=(77, 78), care="Care and treatment",
         object_keywords=["spinal injury", "spine", "neck injury", "back injury", "paralysis"],
         action_keywords=["treat", "immobilise", "do not move", "head", "call 000"]),
    dict(object="head injury", action="treat", pages=(79, 80), care="Care and treatment",
         object_keywords=["head injury", "concussion", "skull", "dazed", "unconscious after bump", "confused", "fell", "hit his head"],
         action_keywords=["treat", "monitor", "recovery position", "call 000"]),
    dict(object="crush injury", action="treat", pages=(81, 81), care="Care and treatment",
         object_keywords=["crush injury", "crushed", "pinned", "trapped"],
         action_keywords=["treat", "release", "15 minutes", "call 000"]),
    dict(object="eye injury", action="treat", pages=(83, 84), care="Major eye injuries",
         object_keywords=["eye injury", "eye", "puncture", "cut eye", "object in eye", "welder's flash", "chemical", "splash", "splashed"],
         action_keywords=["treat", "cover", "do not remove", "eye"]),
    dict(object="burn", action="treat", pages=(85, 87), care="Care and treatment",
         object_keywords=["burn", "scald", "burnt skin", "burned skin", "chemical burn", "burn depth"],
         action_keywords=["treat", "cool water", "20 minutes", "cover", "burn aid"]),
    dict(object="bleeding", action="treat", pages=(88, 92), care="External Bleeding",
         object_keywords=["bleeding", "haemorrhage", "nosebleed", "severe bleeding", "blood loss", "amputation", "embedded object"],
         action_keywords=["treat", "pressure", "bandage", "elevate", "tourniquet", "stop"]),
    dict(object="abdominal injury", action="treat", pages=(93, 94), care="Care and treatment",
         object_keywords=["abdominal injury", "evisceration", "organs exposed", "abdominal wound"],
         action_keywords=["treat", "knees", "cover", "do not touch", "call 000"]),
    dict(object="shock", action="treat", pages=(95, 95), care="Care and treatment",
         object_keywords=["shock", "pale", "clammy", "rapid weak pulse", "faint"],
         action_keywords=["treat", "lie down", "legs", "warmth", "reassure"]),
    dict(object="poisoning", action="treat", pages=(98, 99), care="Care and treatment",
         object_keywords=["poison", "poisoning", "swallowed", "overdose", "toxic", "pills"],
         action_keywords=["treat", "poisons information", "13 11 26", "call", "vomit"]),
    dict(object="snake bite", action="treat", pages=(100, 102), care="Care and treatment",
         object_keywords=["snake bite", "snakebite", "snake", "venomous bite", "bit", "bitten"],
         action_keywords=["treat", "pressure bandage", "immobilise", "bandage", "do not wash"]),
    dict(object="spider bite", action="treat", pages=(102, 104), care="Care and treatment",
         object_keywords=["spider bite", "spider", "funnel web", "redback", "white tail", "bit", "bitten"],
         action_keywords=["treat", "pressure", "bandage", "ice", "call 000"]),
    dict(object="insect sting", action="treat", pages=(104, 109), care="Care and treatment",
         object_keywords=["bee sting", "wasp", "jellyfish", "box jellyfish", "bluebottle", "stonefish", "blue ringed octopus", "sting", "stung", "irukandji", "kid", "child", "children", "bee", "wasp"],
         action_keywords=["treat", "sting", "vinegar", "hot water", "ice", "remove"]),
    dict(object="child cpr", action="resuscitate", pages=(117, 118), care="CPR on Children and Infants",
         object_keywords=["child cpr", "infant cpr", "baby resuscitation", "child resuscitation", "infant"],
         action_keywords=["resuscitate", "compressions", "breaths", "child", "infant"]),
]

MAX_SIGNPOSTS = 9          # per patch — the stitch reads in order
MIN_CHARS, MAX_CHARS = 25, 150

# CURATED FIGURE LISTS (owner: "switch the image mapping from page ranges to
# curated per-patch figure lists", 12-10) — every one of the 113 extracted
# figures was reviewed on contact sheets and assigned by hand. Page ranges
# leaked neighbours (the snake patch showed the funnel-web from p102's
# spider section); these lists leak nothing. Keys = (object, action).
# File stems match awfa_extract.py's p{page:03d}-{i}.png naming.
CURATED_FIGURES = {
    ("drsabcd", "assess"): ["p025-0", "p027-0", "p028-0", "p029-0", "p030-0",
                            "p030-1", "p031-0", "p032-0", "p032-1", "p032-2"],
    ("cpr", "resuscitate"): ["p033-0", "p033-1", "p034-0", "p034-1"],
    ("defibrillator", "use"): ["p036-0", "p038-0", "p038-1", "p039-0", "p039-1"],
    ("choking", "clear"): ["p040-0", "p041-0", "p042-0"],
    ("heart attack", "treat"): ["p043-0", "p043-1"],
    ("stroke", "recognise"): ["p046-0", "p046-1"],
    ("asthma", "treat"): ["p051-0", "p051-1", "p052-0", "p052-1",
                          "p053-0", "p053-1", "p054-0", "p054-1"],
    ("anaphylaxis", "treat"): ["p056-0", "p056-1", "p057-0", "p057-1", "p057-2",
                               "p058-0", "p058-1", "p059-0", "p059-1", "p059-2",
                               "p060-0"],
    ("diabetes", "treat"): ["p062-0"],
    ("drowning", "treat"): ["p064-0", "p064-1"],
    ("sprain", "treat"): ["p071-0", "p072-0", "p073-0", "p073-1"],
    ("fracture", "treat"): ["p074-0", "p074-1"],
    ("spinal injury", "treat"): ["p077-0"],
    ("burn", "treat"): ["p085-0"],
    ("bleeding", "treat"): ["p088-0", "p089-0", "p090-0", "p091-0", "p091-1", "p091-2"],
    ("abdominal injury", "treat"): ["p093-0", "p094-0", "p094-1"],
    ("shock", "treat"): ["p095-0"],
    ("snake bite", "treat"): ["p100-0", "p100-1", "p101-0"],
    ("spider bite", "treat"): ["p102-0", "p103-0", "p103-1", "p103-2", "p103-3"],
    ("insect sting", "treat"): ["p104-0", "p104-1", "p105-0", "p105-1", "p106-0",
                                "p106-1", "p107-0", "p107-1", "p107-2", "p108-0",
                                "p108-1", "p109-0"],
    ("child cpr", "resuscitate"): ["p116-0", "p118-0", "p118-1"],
}
# deliberately unassigned: admin/anatomy sheets (p5-p24), sharps (p110),
# childcare charts (p115-p127) — they belong to no treatment topic.


def page_text(doc, pno):
    """One PDF page's text, header/footer stripped, blank lines dropped."""
    lines = []
    for ln in doc[pno - 1].get_text().splitlines():
        ln = ln.strip()
        if not ln or HEADER_RE.search(ln):
            continue
        lines.append(ln)
    return lines


def section_text(doc, pages, care):
    """Lines for a topic's page range, cut to the care subsection when the
    heading is present; table-ish numeric rows dropped."""
    lines = []
    for p in range(pages[0], pages[1] + 1):
        lines.extend(page_text(doc, p))
    if care:
        for i, ln in enumerate(lines):
            if ln.strip().upper().startswith(care.upper()[:24]):
                lines = lines[i + 1:]
                break
    out = []
    for ln in lines:
        if re.match(r"^\W*$", ln):
            continue
        digits = sum(ch.isdigit() for ch in ln)
        if len(ln) > 6 and digits / len(ln) > 0.35:
            continue                        # table rows / numeric dumps
        if ln.endswith(":"):
            continue                        # list headers, not steps
        out.append(ln)
    return join_lines(out)


def signposts_from(lines):
    """Extractive: clause-split on '; ', keep sentence-shaped lines, cap."""
    out = []
    for ln in lines:
        for clause in re.split(r";\s*", ln):
            c = clause.strip().rstrip(". ")
            if not (MIN_CHARS <= len(c) <= MAX_CHARS):
                continue
            if " " not in c:
                continue                    # fragments, headings
            # the wall convention lowercases the opening word (the stitcher
            # re-capitalizes) — but never touch acronyms (CPR, AED, ARC)
            if not c[:2].isupper():
                c = c[0].lower() + c[1:]
            out.append(c)
        if len(out) >= MAX_SIGNPOSTS:
            break
    return out[:MAX_SIGNPOSTS]


def main():
    doc = fitz.open(PDF_DEFAULT)
    inventory = json.load(open(INVENTORY, encoding="utf-8"))
    by_page = {}
    for e in inventory:
        by_page.setdefault(e["page"], []).append(e["file"])

    seed = json.load(open(SEED_PATH, encoding="utf-8"))
    # idempotent: prior AWFA patches are regenerated from the PDF each run
    old_patches = [p for p in seed["patches"]
                   if not str(p.get("provenance", {}).get("source", "")).startswith("AWFA")]
    superseded = {p["object"] for p in old_patches} & {t["object"] for t in TOPICS}
    kept_old = []
    for p in old_patches:
        if p["object"] in superseded:
            continue
        p["provenance"] = p.get("provenance", dict(OLD_PROV))
        kept_old.append(p)

    new_patches = []
    for t in TOPICS:
        lines = section_text(doc, t["pages"], t["care"])
        sps = signposts_from(lines)
        if len(sps) < 3:
            print(f"!! {t['object']}/{t['action']}: only {len(sps)} signposts "
                  f"from p{t['pages']} — check anchors", file=sys.stderr)
        stems = {e["file"][:-4] for e in inventory}
        imgs = []
        for stem in CURATED_FIGURES.get((t["object"], t["action"]), []):
            if stem not in stems:
                print(f"!! {t['object']}/{t['action']}: figure {stem} not in "
                      f"inventory - dropped", file=sys.stderr)
                continue
            imgs.append(stem + ".png")
        new_patches.append({
            "object": t["object"],
            "object_keywords": t["object_keywords"],
            "action": t["action"],
            "action_keywords": t["action_keywords"],
            "signposts": sps,
            "images": imgs,
            "provenance": dict(AWFA_PROV),
        })

    seed["patches"] = kept_old + new_patches
    seed["provenance"] = {"source": "mixed (curated seed + AWFA E-Manual v7.4)",
                          "confidence": "documented"}
    with open(SEED_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(seed, f, indent=2, ensure_ascii=False)
        f.write("\n")

    wall_path, n = mortar.build_agent_wall(SEED_PATH)
    print(f"superseded curated objects: {sorted(superseded)}")
    print(f"patches: {len(kept_old)} curated kept + {len(new_patches)} awfa = {len(seed['patches'])}"
          f" | wall: {wall_path} ({n} patches)")


if __name__ == "__main__":
    main()
