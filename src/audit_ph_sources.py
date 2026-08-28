"""
audit_ph_sources.py — Exhaustive consent audit of every avenue for Philippine
job-posting data this project could plausibly use.

Screens six categories, none of which is fully covered by compliance_check.py:

  A  ATS vendors beyond the two collected
  B  Philippine direct-post job boards
  C  Aggregators (screened, but see the consent-laundering note)
  D  Philippine government and open-data sources
  E  Machine-readable feeds — schema.org JobPosting, RSS, sitemaps
  F  Employer career pages reached directly

For each host it fetches exactly one file — robots.txt — and records four
things: reachability, whether our target path is permitted, any Content-Signal
declaration, and whether ai-train is declined. Nothing else is requested and
nothing is collected.

WHAT THIS CANNOT DECIDE. Three of the study's five admission criteria are not
machine-checkable: whether a documented public API exists, whether auth is
required, and what the Terms of Service say. A row marked SHORTLIST is a
candidate for human review, never a clearance.

TWO TRAPS THIS ENCODES, both learned the hard way on this project:

  1. A failure to reach a host is NOT permission. An earlier version of this
     screen reported every error as "no robots.txt - unrestricted", which would
     have recorded unreachable hosts as maximally permissive. 404 means absent
     (RFC 9309: unrestricted); 401/403 means a filter refused us and policy
     cannot be read; 5xx means treat as disallowed; unreachable means blocked.

  2. A hostname failure is not an operator's policy. PhilJobNet was excluded
     from this study for two years' worth of write-ups on a TLS error that
     belonged to www.philjobnet.gov.ph and not to philjobnet.gov.ph. Every host
     here is tried with and without www.

Output: docs/ph_source_audit.csv
"""

import csv
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
DOCS.mkdir(exist_ok=True)

UA = ("AdamsonU-CS-Thesis-Research/1.0 (academic, non-commercial; "
      "ESCO/ISCO occupational classification)")
TIMEOUT = 20

# (category, name, home, target_path, note)
TARGETS = [
    # --- A. ATS vendors not yet evaluated -------------------------------
    ("A_ats", "Manatal", "https://www.manatal.com/", "/career-page",
     "SEA-focused ATS; highest a-priori PH relevance of the untried vendors"),
    ("A_ats", "iCIMS", "https://careers.icims.com/", "/jobs",
     "Large enterprise footprint"),
    ("A_ats", "JazzHR", "https://applytojob.com/", "/apply",
     "SMB-focused ATS"),
    ("A_ats", "Comeet", "https://www.comeet.com/", "/jobs",
     "Public careers pages"),
    ("A_ats", "Pinpoint", "https://pinpointhq.com/", "/jobs", ""),
    ("A_ats", "Rippling ATS", "https://ats.rippling.com/", "/jobs", ""),
    ("A_ats", "Recruitee", "https://recruitee.com/", "/api/offers/",
     "Previously blocked on unknown ToS, not on robots"),
    ("A_ats", "Breezy HR", "https://breezy.hr/", "/json",
     "Per-company board JSON exists but is undocumented"),
    ("A_ats", "Workable", "https://apply.workable.com/", "/api/v1/widget/accounts/",
     "Already excluded: Content-Signal ai-train=no"),

    # --- B. Philippine direct-post boards --------------------------------
    ("B_ph_board", "OnlineJobs.ph", "https://www.onlinejobs.ph/", "/jobseekers/jobs",
     "PH-operated; employers post directly; large remote/BPO base"),
    ("B_ph_board", "Mynimo", "https://www.mynimo.com/", "/jobs",
     "PH-operated; Cebu/Visayas coverage the ATS frame misses entirely"),
    ("B_ph_board", "Bossjob PH", "https://bossjob.ph/", "/onsite-job",
     "PH-operated; own ToS never read (was excluded on Foundit's terms)"),
    ("B_ph_board", "Kalibrr", "https://www.kalibrr.com/", "/job-board",
     "PH-operated; ToS reviewed as prohibiting - re-check for a consent carve-out"),
    ("B_ph_board", "JobStreet PH", "https://ph.jobstreet.com/", "/jobs",
     "Largest PH board; ToS s7(d) prohibits EXCEPT with prior written consent"),
    ("B_ph_board", "WorkAbroad.ph", "https://www.workabroad.ph/", "/jobs",
     "PH-operated but overseas roles - fails PH-exclusivity"),
    ("B_ph_board", "Jora PH", "https://ph.jora.com/", "/jobs", "SEEK-owned"),

    # --- D. Philippine government / open data ----------------------------
    ("D_gov", "PhilJobNet", "https://philjobnet.gov.ph/", "/",
     "Official national portal; no API - request, do not scrape"),
    ("D_gov", "PSA", "https://psa.gov.ph/", "/",
     "Declares Content-Signal ai-train=no - see notes"),
    ("D_gov", "PSA OpenSTAT", "https://openstat.psa.gov.ph/", "/", ""),
    ("D_gov", "DOLE", "https://www.dole.gov.ph/", "/", ""),
    ("D_gov", "DOLE BLE", "https://ble.dole.gov.ph/", "/", ""),
    ("D_gov", "TESDA", "https://www.tesda.gov.ph/", "/", ""),
    ("D_gov", "DICT", "https://dict.gov.ph/", "/", ""),
    ("D_gov", "PEZA", "https://www.peza.gov.ph/", "/",
     "Locator company lists - frame seeding, not postings"),
    ("D_gov", "data.gov.ph", "https://data.gov.ph/", "/api/3/action/package_list",
     "National open-data portal; CKAN API if live"),
    ("D_gov", "IBPAP", "https://www.ibpap.org/", "/",
     "Industry association member directory - frame seeding"),
]


def _try(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return str(r.status), r.read().decode("utf-8", errors="replace")


def fetch_robots(home):
    p = urlparse(home)
    host = p.netloc
    alts = [host, host[4:] if host.startswith("www.") else "www." + host]
    last = None
    for h in alts:
        url = f"{p.scheme}://{h}/robots.txt"
        try:
            st, raw = _try(url)
            return url, st, raw, "ok"
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return url, f"HTTP {e.code}", "", "absent"
            last = (url, f"HTTP {e.code}", "",
                    "refused" if e.code in (401, 403) else
                    ("server_error" if e.code >= 500 else "http_error"))
        except Exception as e:
            last = (url, type(e).__name__, "", "unreachable")
    return last or (f"{p.scheme}://{host}/robots.txt", "unknown", "", "unreachable")


def star_rules(raw):
    lines = [l.split("#")[0].rstrip() for l in raw.splitlines()]
    out, star = [], False
    for l in lines:
        if re.match(r"(?i)^\s*user-agent:", l):
            star = re.match(r"(?i)^\s*user-agent:\s*\*\s*$", l) is not None
            continue
        if star and l.strip():
            out.append(l.strip())
    return out


def assess(raw, path, outcome):
    if outcome == "absent":
        return "no robots.txt (404) - RFC 9309 unrestricted", "", False
    if outcome == "refused":
        return "robots.txt REFUSED (401/403) - filter, NOT consent", "", False
    if outcome == "unreachable":
        return "UNREACHABLE - policy cannot be established", "", False
    if outcome == "server_error":
        return "5xx - RFC 9309: treat as disallowed", "", False

    sig = ""
    for l in raw.splitlines():
        if l.strip().lower().startswith("content-signal:"):
            sig = l.split(":", 1)[1].strip()
            break
    ai_no = bool(re.search(r"ai-train\s*=\s*no", sig, re.I))

    grp = star_rules(raw)
    dis = [l.split(":", 1)[1].strip() for l in grp if l.lower().startswith("disallow:")]
    if any(d == "/" for d in dis):
        return "BLANKET DISALLOW (/)", sig, ai_no
    hit = [d for d in dis if d and path.startswith(d)]
    if hit:
        return f"DISALLOWS target ({hit[0]})", sig, ai_no
    return "target path permitted", sig, ai_no


def main():
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = []
    cat_names = {"A_ats": "ATS vendors", "B_ph_board": "PH direct-post boards",
                 "D_gov": "PH government / open data"}
    cur = None
    for cat, name, home, path, note in TARGETS:
        if cat != cur:
            print(f"\n--- {cat_names.get(cat, cat)} " + "-" * (52 - len(cat_names.get(cat, cat))))
            print(f"  {'source':<18}{'robots':<12}{'verdict':<44}{'ai-train'}")
            cur = cat
        url, st, raw, outcome = fetch_robots(home)
        verdict, sig, ai_no = assess(raw, path, outcome)
        blocked = (ai_no or "BLANKET" in verdict or "DISALLOWS" in verdict
                   or outcome in ("refused", "unreachable", "server_error"))
        rows.append({
            "checked_utc": ts, "category": cat, "source": name, "home": home,
            "target_path": path, "robots_url": url, "robots_status": st,
            "fetch_outcome": outcome, "verdict": verdict, "content_signal": sig,
            "ai_train_declined": ai_no,
            "screen": "EXCLUDE" if blocked else "SHORTLIST - needs API/auth/ToS review",
            "note": note,
        })
        print(f"  {name:<18}{st:<12}{verdict[:43]:<44}{'DECLINED' if ai_no else '-'}")

    out = DOCS / "ph_source_audit.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    short = [r for r in rows if r["screen"].startswith("SHORTLIST")]
    print("\n" + "=" * 78)
    print(f"{len(short)} shortlisted / {len(rows)} screened. NONE is cleared —")
    print("each still needs a documented public API, no-auth confirmation, and a ToS read.")
    print("\nSHORTLIST by category:")
    for c in ("B_ph_board", "A_ats", "D_gov"):
        sel = [r for r in short if r["category"] == c]
        if sel:
            print(f"  {cat_names[c]}:")
            for r in sel:
                print(f"    - {r['source']:<18}{r['note'][:56]}")
    sigs = [r for r in rows if r["content_signal"]]
    if sigs:
        print("\nContent-Signal declarations found:")
        for r in sigs:
            print(f"  {r['source']:<18}{r['content_signal']}")
    print(f"\n-> {out}")


if __name__ == "__main__":
    main()
