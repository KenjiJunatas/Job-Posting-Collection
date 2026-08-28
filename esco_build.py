"""
esco_build.py — Build a reproducible, machine-generated substitute for the
hand-written "taxonomy-based labeling codebook" described in Section 3.3.

Pulls directly from the ESCO Web Service API and emits four frozen artifacts:

  1. esco_occupations.csv   one row per ESCO occupation under ISCO 251 / 252
  2. esco_gazetteer.csv     every preferred + alternative label -> ISCO group
  3. esco_skill_profiles.csv  group-level skill profile (251 vs 252) with
                              a discriminativeness weight per skill
  4. esco_manifest.json     version pin + counts + retrieval date (for Ch. 3)

Run once, commit the CSVs, and cite the manifest in the methodology. The model
pipeline should read the CSVs, never the live API, so results stay reproducible.

Usage:
    python esco_build.py --version v1.2.1 --out ./esco_ref

ESCO is reusable under Commission Decision 2011/833/EU (CC BY 4.0);
attribute the version recorded in esco_manifest.json.
"""

import argparse
import csv
import json
import math
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path

API = "https://ec.europa.eu/esco/api"
TARGET_GROUPS = {"C251": "251", "C252": "252"}

# Politeness: ESCO publishes no rate limit, so we self-limit and cache.
REQUEST_DELAY = 0.34  # ~3 req/s
_cache = {}


def get(path, **params):
    url = f"{API}{path}?" + urllib.parse.urlencode(params)
    if url in _cache:
        return _cache[url]
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "AdamsonU-CS-thesis/1.0 (academic research; contact: adviser email)"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    _cache[url] = data
    time.sleep(REQUEST_DELAY)
    return data


def walk_occupation(uri, isco4, group, version, out, seen):
    """ESCO nests occupations several levels deep (e.g. 2514.2.2), so recurse."""
    if uri in seen:
        return
    seen.add(uri)
    d = get("/resource/occupation", uri=uri, language="en", selectedVersion=version)
    links = d["_links"]
    desc = d.get("description", {}).get("en", {}) or {}
    out.append(
        {
            "group": group,
            "isco4": isco4,
            "code": d.get("code", ""),
            "title": d["title"],
            "uri": uri,
            "alt_labels": d.get("alternativeLabel", {}).get("en", []),
            "description": desc.get("literal", ""),
            "essential": [
                (s["title"], s.get("skillType", "").rsplit("/", 1)[-1])
                for s in links.get("hasEssentialSkill", [])
            ],
            "optional": [
                (s["title"], s.get("skillType", "").rsplit("/", 1)[-1])
                for s in links.get("hasOptionalSkill", [])
            ],
        }
    )
    for child in links.get("narrowerOccupation", []):
        walk_occupation(child["uri"], isco4, group, version, out, seen)


def walk_isco(code, group, version, out, seen):
    d = get(
        "/resource/concept",
        uri=f"http://data.europa.eu/esco/isco/{code}",
        language="en",
        selectedVersion=version,
    )
    links = d["_links"]
    for child in links.get("narrowerConcept", []):
        walk_isco(child["uri"].rsplit("/", 1)[-1], group, version, out, seen)
    for occ in links.get("narrowerOccupation", []):
        walk_occupation(occ["uri"], code.lstrip("C"), group, version, out, seen)


def build(version, outdir):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    records = []
    for isco_node, group in TARGET_GROUPS.items():
        seen = set()
        walk_isco(isco_node, group, version, records, seen)
        n = sum(1 for r in records if r["group"] == group)
        print(f"ISCO {group}: {n} ESCO occupations")

    # --- 1. occupations -----------------------------------------------------
    with open(outdir / "esco_occupations.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["group", "isco4", "esco_code", "title", "uri", "n_alt", "n_essential", "n_optional", "description"])
        for r in records:
            w.writerow([r["group"], r["isco4"], r["code"], r["title"], r["uri"],
                        len(r["alt_labels"]), len(r["essential"]), len(r["optional"]), r["description"]])

    # --- 2. gazetteer -------------------------------------------------------
    # Ambiguous labels (appearing under both groups) are kept but flagged, so
    # the labeling protocol can route them to human review instead of guessing.
    label_map = defaultdict(set)
    label_src = defaultdict(list)
    for r in records:
        for lab in [r["title"]] + r["alt_labels"]:
            key = lab.strip().lower()
            label_map[key].add(r["group"])
            label_src[key].append(r["code"])
    with open(outdir / "esco_gazetteer.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["label", "group", "ambiguous", "esco_codes"])
        for lab in sorted(label_map):
            groups = sorted(label_map[lab])
            w.writerow([lab, "|".join(groups), int(len(groups) > 1), "|".join(sorted(set(label_src[lab])))])
    n_amb = sum(1 for g in label_map.values() if len(g) > 1)
    print(f"gazetteer: {len(label_map)} labels ({n_amb} ambiguous across groups)")

    # --- 3. skill profiles --------------------------------------------------
    # Weight = how strongly a skill leans to one group. Essential skills count
    # double, matching ESCO's own distinction between essential and optional.
    counts = {"251": defaultdict(float), "252": defaultdict(float)}
    occ_n = {"251": 0, "252": 0}
    skill_type = {}
    for r in records:
        g = r["group"]
        occ_n[g] += 1
        for title, stype in r["essential"]:
            counts[g][title] += 2.0
            skill_type[title] = stype
        for title, stype in r["optional"]:
            counts[g][title] += 1.0
            skill_type.setdefault(title, stype)

    # Snapshot before the scoring loop — reading a defaultdict inserts keys.
    s251 = set(counts["251"])
    s252 = set(counts["252"])
    rows = []
    for s in s251 | s252:
        a = counts["251"][s] / max(occ_n["251"], 1)
        b = counts["252"][s] / max(occ_n["252"], 1)
        # log-odds with add-0.5 smoothing: >0 leans 251, <0 leans 252
        lean = math.log((a + 0.05) / (b + 0.05))
        rows.append((s, skill_type.get(s, ""), round(a, 4), round(b, 4), round(lean, 3)))
    rows.sort(key=lambda r: -abs(r[4]))
    with open(outdir / "esco_skill_profiles.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["skill", "skill_type", "prevalence_251", "prevalence_252", "log_odds_251_over_252"])
        w.writerows(rows)

    jaccard = len(s251 & s252) / len(s251 | s252)
    print(f"skills: |251|={len(s251)} |252|={len(s252)} shared={len(s251 & s252)} Jaccard={jaccard:.3f}")

    # --- 4. manifest --------------------------------------------------------
    manifest = {
        "esco_api": API,
        "esco_version_requested": version,
        "retrieved": date.today().isoformat(),
        "isco_groups": list(TARGET_GROUPS.values()),
        "n_occupations": {g: occ_n[g] for g in occ_n},
        "n_gazetteer_labels": len(label_map),
        "n_ambiguous_labels": n_amb,
        "n_skills": {"251": len(s251), "252": len(s252), "shared": len(s251 & s252)},
        "skill_jaccard": round(jaccard, 4),
        "licence": "Commission Decision 2011/833/EU (CC BY 4.0)",
    }
    (outdir / "esco_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nwrote 4 artifacts to {outdir.resolve()}")
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1.2.1", help="ESCO version to pin")
    ap.add_argument("--out", default="./esco_ref")
    a = ap.parse_args()
    build(a.version, a.out)
