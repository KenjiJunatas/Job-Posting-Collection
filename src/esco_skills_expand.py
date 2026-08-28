"""
esco_skills_expand.py — Build an ESCO skill *lexicon* with surface forms.

esco_build.py records which ESCO skills attach to which ISCO group, but it
stores only each skill's preferred label. Preferred labels are written in
ESCO's formal register ("implement ICT network diagnostic tools") and almost
never appear verbatim in an employer's advertisement. Matching on them alone
gives high precision and near-zero recall, which would make the study's
"ESCO-based skill features" mostly empty columns.

This script walks the same 251/252 occupation set, collects every skill URI,
and retrieves each skill's preferred label **plus its alternative labels** —
ESCO's own record of the other ways a concept is expressed. Those alternative
labels are the bridge between taxonomy language and job-ad language, and using
them keeps the feature set genuinely ESCO-derived rather than a hand-written
keyword list dressed up as a taxonomy.

Output: esco_ref/esco_skill_lexicon.csv
        columns: skill_uri, pref_label, surface_form, skill_type,
                 prevalence_251, prevalence_252, log_odds_251_over_252
        one row per surface form (preferred + each alternative label)
"""

import csv
import json
import math
import time
import urllib.parse
import urllib.request
import argparse
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

API = "https://ec.europa.eu/esco/api"

# The ESCO version and output directory were hardcoded here while esco_build.py
# took them as CLI arguments. That is a reproducibility hazard: the gazetteer and
# the skill lexicon are built by different scripts, so changing the version in one
# and not the other silently produces a corpus whose occupation gazetteer and
# skill lexicon come from DIFFERENT taxonomy versions, with nothing to flag it.
# Both are now arguments, and build_dataset asserts the two manifests agree.
DEFAULT_VERSION = "v1.2.1"
OUT = ROOT / "esco_ref"
VERSION = DEFAULT_VERSION
TARGET_GROUPS = {"C251": "251", "C252": "252"}
DELAY = 0.34
UA = "AdamsonU-CS-Thesis-Research/1.0 (academic, non-commercial; ESCO/ISCO occupational classification)"

_cache = {}


def get(path, **params):
    url = f"{API}{path}?" + urllib.parse.urlencode(params)
    if url in _cache:
        return _cache[url]
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    _cache[url] = data
    time.sleep(DELAY)
    return data


def walk_occupation(uri, group, out, seen):
    if uri in seen:
        return
    seen.add(uri)
    d = get("/resource/occupation", uri=uri, language="en", selectedVersion=VERSION)
    links = d["_links"]
    ess = [(s["uri"], s["title"], s.get("skillType", "").rsplit("/", 1)[-1])
           for s in links.get("hasEssentialSkill", [])]
    opt = [(s["uri"], s["title"], s.get("skillType", "").rsplit("/", 1)[-1])
           for s in links.get("hasOptionalSkill", [])]
    out.append({"group": group, "essential": ess, "optional": opt})
    for child in links.get("narrowerOccupation", []):
        walk_occupation(child["uri"], group, out, seen)


def walk_isco(code, group, out, seen):
    d = get("/resource/concept", uri=f"http://data.europa.eu/esco/isco/{code}",
            language="en", selectedVersion=VERSION)
    links = d["_links"]
    for child in links.get("narrowerConcept", []):
        walk_isco(child["uri"].rsplit("/", 1)[-1], group, out, seen)
    for occ in links.get("narrowerOccupation", []):
        walk_occupation(occ["uri"], group, out, seen)


def main():
    global OUT, VERSION
    ap = argparse.ArgumentParser(description="Build the ESCO skill lexicon.")
    ap.add_argument("--version", default=DEFAULT_VERSION,
                    help="ESCO version to pin (must match esco_build.py)")
    ap.add_argument("--out", default=str(ROOT / "esco_ref"),
                    help="output directory")
    a = ap.parse_args()
    VERSION, OUT = a.version, Path(a.out)
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"ESCO version {VERSION} -> {OUT}")

    records = []
    for node, group in TARGET_GROUPS.items():
        walk_isco(node, group, records, set())
        print(f"ISCO {group}: {sum(1 for r in records if r['group']==group)} occupations", flush=True)

    # group-level prevalence, essential weighted double (mirrors esco_build.py)
    counts = {"251": defaultdict(float), "252": defaultdict(float)}
    occ_n = {"251": 0, "252": 0}
    meta = {}
    for r in records:
        g = r["group"]
        occ_n[g] += 1
        for uri, title, st in r["essential"]:
            counts[g][uri] += 2.0
            meta[uri] = (title, st)
        for uri, title, st in r["optional"]:
            counts[g][uri] += 1.0
            meta.setdefault(uri, (title, st))

    uris = sorted(set(counts["251"]) | set(counts["252"]))
    print(f"\nretrieving alternative labels for {len(uris)} skills "
          f"(~{len(uris)*DELAY/60:.1f} min)", flush=True)

    rows = []
    for i, uri in enumerate(uris, 1):
        title, stype = meta[uri]
        try:
            d = get("/resource/skill", uri=uri, language="en", selectedVersion=VERSION)
            alts = d.get("alternativeLabel", {}).get("en", []) or []
        except Exception:
            alts = []
        a = counts["251"][uri] / max(occ_n["251"], 1)
        b = counts["252"][uri] / max(occ_n["252"], 1)
        lean = math.log((a + 0.05) / (b + 0.05))
        forms = {title.strip().lower()} | {x.strip().lower() for x in alts if x.strip()}
        for form in sorted(forms):
            rows.append({
                "skill_uri": uri,
                "pref_label": title,
                "surface_form": form,
                "is_alt": int(form != title.strip().lower()),
                "skill_type": stype,
                "prevalence_251": round(a, 4),
                "prevalence_252": round(b, 4),
                "log_odds_251_over_252": round(lean, 3),
            })
        if i % 100 == 0:
            print(f"  {i}/{len(uris)} skills, {len(rows)} surface forms", flush=True)

    path = OUT / "esco_skill_lexicon.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    n_alt = sum(r["is_alt"] for r in rows)
    print(f"\n{len(uris)} skills -> {len(rows)} surface forms "
          f"({n_alt} alternative labels, {len(rows)-n_alt} preferred)")
    print(f"-> {path}")

    (OUT / "esco_lexicon_manifest.json").write_text(json.dumps({
        "esco_version": VERSION, "retrieved": date.today().isoformat(),
        "n_skills": len(uris), "n_surface_forms": len(rows),
        "n_alternative_labels": n_alt,
        "occupations_walked": occ_n,
        "licence": "Commission Decision 2011/833/EU (CC BY 4.0)",
    }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
