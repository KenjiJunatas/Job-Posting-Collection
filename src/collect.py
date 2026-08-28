"""
collect.py — Retrieve full Philippine job postings from the cleared ATS boards.

Reads data/raw/board_registry.csv (produced by discover_boards.py), keeps the
boards that advertise Philippine vacancies, and pulls the complete posting
record from each. Every API response is written verbatim to
data/raw/snapshots/ before any parsing, so the dataset is auditable and the
downstream pipeline is reproducible without re-contacting any host — which is
also the polite arrangement: hosts are hit once, not once per experiment.

Philippine-exclusivity is enforced twice: once at board level (discovery) and
again per posting here. A posting is retained only if its location string
resolves to the Philippines. "Remote - APAC" and similar supranational strings
are NOT accepted as Philippine, because they do not evidence a Philippine work
location; they are recorded with a reason code and dropped.

Output:
  data/raw/snapshots/*.json     verbatim API responses (provenance)
  data/interim/postings_raw.csv one row per retained Philippine posting
  data/interim/collection_report.json
"""

import csv
import html
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from discover_boards import HOST_DELAY, LIMITERS, UA, looks_philippine  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
SNAP = RAW / "snapshots"
INTERIM = ROOT / "data" / "interim"
for d in (SNAP, INTERIM):
    d.mkdir(parents=True, exist_ok=True)

TIMEOUT = 45

# Supranational / non-PH-evidencing location strings. Present so that the
# exclusion is a documented rule rather than an accident of matching.
SUPRANATIONAL = [
    "remote - apac", "apac", "asia pacific", "asia-pacific", "southeast asia",
    "sea region", "emea", "global", "anywhere", "worldwide", "remote - global",
    "remote worldwide", "multiple locations", "various",
]


def strip_html(s: str) -> str:
    """HTML -> readable plain text, preserving list-item boundaries."""
    if not s:
        return ""
    s = html.unescape(html.unescape(s))          # Greenhouse double-escapes
    s = re.sub(r"(?i)<\s*(br|/p|/div|/li|/tr|/h[1-6])\s*/?\s*>", "\n", s)
    s = re.sub(r"(?i)<\s*li[^>]*>", "\n• ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"[ \t\xa0]+", " ", s)
    s = re.sub(r"\n\s*\n\s*\n+", "\n\n", s)
    return s.strip()


def ph_verdict(loc: str):
    """(is_philippine, reason). Applied per posting, after board-level filter."""
    if not loc or not loc.strip():
        return False, "no_location_string"
    low = loc.lower().strip()
    if looks_philippine(low):
        return True, "ph_location_matched"
    if any(t in low for t in SUPRANATIONAL):
        return False, "supranational_not_ph_evidencing"
    return False, "non_ph_location"


def fetch(url):
    LIM = LIMITERS
    host = "greenhouse" if "greenhouse" in url else "ashby"
    LIM[host].wait()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8", errors="replace"))


# --- per-ATS record normalisers --------------------------------------------
# Each returns a list of dicts on the common schema demanded by Chapter 3 §3.2.2.

def norm_greenhouse(token, payload):
    out = []
    for j in payload.get("jobs", []):
        body = strip_html(j.get("content", ""))
        out.append({
            "ats": "greenhouse",
            "board_token": token,
            "posting_id": str(j.get("id", "")),
            "job_title": (j.get("title") or "").strip(),
            "company_name": j.get("company_name") or token,
            "job_location": ((j.get("location") or {}).get("name") or "").strip(),
            "posted_date": j.get("first_published") or j.get("updated_at") or "",
            "department": " | ".join(d.get("name", "") for d in j.get("departments", [])),
            "employment_type": "",
            "description_text": body,
            "duties_text": "",
            "qualifications_text": "",
            "source_url": j.get("absolute_url", ""),
        })
    return out


def norm_ashby(token, payload):
    out = []
    for j in payload.get("jobs", []):
        out.append({
            "ats": "ashby",
            "board_token": token,
            "posting_id": str(j.get("id", "")),
            "job_title": (j.get("title") or "").strip(),
            "company_name": token,
            "job_location": (j.get("location") or "").strip(),
            "posted_date": j.get("publishedAt") or "",
            "department": " | ".join(x for x in [j.get("department"), j.get("team")] if x),
            "employment_type": j.get("employmentType") or "",
            "description_text": j.get("descriptionPlain") or strip_html(j.get("descriptionHtml", "")),
            "duties_text": "",
            "qualifications_text": "",
            "source_url": j.get("jobUrl", ""),
        })
    return out


ENDPOINTS = {
    "greenhouse": (lambda t: f"https://boards-api.greenhouse.io/v1/boards/{t}/jobs?content=true", norm_greenhouse),
    "ashby":      (lambda t: f"https://api.ashbyhq.com/posting-api/job-board/{t}", norm_ashby),
}

FIELDS = ["ats", "board_token", "posting_id", "job_title", "company_name",
          "job_location", "posted_date", "department", "employment_type",
          "description_text", "duties_text", "qualifications_text",
          "source_url", "retrieved_utc", "ph_reason"]


def main():
    reg_path = RAW / "board_registry.csv"
    if not reg_path.exists():
        sys.exit("board_registry.csv missing — run discover_boards.py first")

    with open(reg_path, newline="", encoding="utf-8") as f:
        boards = [r for r in csv.DictReader(f) if r["has_ph"] == "1"]
    print(f"{len(boards)} boards with Philippine vacancies\n" + "=" * 70, flush=True)

    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    kept, drop_reasons, per_board = [], {}, []

    for i, b in enumerate(boards, 1):
        ats, token = b["ats"], b["board_token"]
        url_fn, norm = ENDPOINTS[ats]
        try:
            payload = fetch(url_fn(token))
        except Exception as e:
            print(f"  !! {ats}/{token}: {type(e).__name__} {e}", flush=True)
            continue

        (SNAP / f"{ats}__{token}.json").write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        recs = norm(token, payload)
        n_ph = 0
        for r in recs:
            ok, reason = ph_verdict(r["job_location"])
            if not ok:
                drop_reasons[reason] = drop_reasons.get(reason, 0) + 1
                continue
            r["retrieved_utc"] = ts
            r["ph_reason"] = reason
            kept.append(r)
            n_ph += 1
        per_board.append({"ats": ats, "board_token": token,
                          "n_returned": len(recs), "n_ph_kept": n_ph})
        print(f"[{i:>3}/{len(boards)}] {ats:<11} {token:<24} {n_ph:>4} PH / {len(recs):>4}", flush=True)

    out = INTERIM / "postings_raw.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(kept)

    report = {
        "collected_utc": ts,
        "user_agent": UA,
        "host_delays_seconds": HOST_DELAY,
        "n_boards_contacted": len(boards),
        "n_postings_retained_ph": len(kept),
        "drop_reasons": drop_reasons,
        "per_board": sorted(per_board, key=lambda r: -r["n_ph_kept"]),
        "sources_excluded_by_policy": [
            "Lever (jobs.lever.co Content-Signal: ai-train=no -- express reservation under Art. 4, EU Directive 2019/790)",
            "SmartRecruiters (robots.txt: User-agent:* Disallow:/)",
            "Workable (Content-Signal: ai-train=no)",
            "PhilJobNet/DOLE (no public API; TLS hostname could not be validated)",
            "JobStreet PH, Indeed PH, LinkedIn, Kalibrr, Bossjob/Foundit, Glassdoor (ToS prohibit automated access)",
        ],
    }
    (INTERIM / "collection_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nretained {len(kept)} Philippine postings -> {out}")
    print("drop reasons:", drop_reasons)


if __name__ == "__main__":
    main()
