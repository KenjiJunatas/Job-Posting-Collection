"""
survey_job_boards.py — Screen job boards and aggregators for consent, before any
of them is ever contacted for data.

This is a SCREEN, not a collector. It fetches exactly one file per host —
robots.txt, which exists to be fetched — and reads two things from it: whether
automated access to the job paths is permitted at all, and whether the operator
has declared a Content-Signal reservation such as ai-train=no.

It answers only two of the study's five admission criteria. The other three —
whether a *documented public* API exists, whether authentication is required,
and what the Terms of Service say — cannot be established by a machine and must
be reviewed by the researcher. Nothing here clears a source. It produces a
shortlist for compliance_check.py and docs/tos_review.csv.

The candidates are deliberately weighted toward Philippine-operated boards and
toward aggregators that publish developer APIs, because those are the two
categories the current frame misses entirely: it holds only ATS vendor boards,
which over-represent multinationals with engineering-led hiring.

Output: docs/board_survey.csv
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
TIMEOUT = 25

# (name, operator_country, home_url, path we would want, notes)
CANDIDATES = [
    # --- Philippine-operated boards -------------------------------------
    ("OnlineJobs.ph", "PH", "https://www.onlinejobs.ph/", "/jobseekers/jobs",
     "Philippine-operated, very large PH remote/BPO listing base"),
    ("Mynimo", "PH", "https://www.mynimo.com/", "/jobs",
     "Philippine-operated, strong Cebu/Visayas coverage the ATS frame misses"),
    ("BestJobs Philippines", "PH", "https://bestjobs.ph/", "/jobs",
     "Philippine-operated general board"),
    ("Trabaho.com.ph", "PH", "https://www.trabaho.com.ph/", "/jobs",
     "Philippine-operated general board"),
    ("WorkAbroad.ph", "PH", "https://www.workabroad.ph/", "/jobs",
     "Philippine-operated; overseas roles — likely out of scope, screened for the record"),
    ("Jobayan", "PH", "https://www.jobayan.com/", "/jobs",
     "Philippine-operated"),

    # --- Aggregators publishing developer APIs ---------------------------
    ("Careerjet", "UK/global", "https://www.careerjet.com.ph/", "/search/jobs",
     "Publishes a documented public search API; operates a .com.ph locale"),
    ("Jooble", "global", "https://ph.jooble.org/", "/jobs",
     "Publishes a documented API (key on request); PH locale"),
    ("Adzuna", "UK/global", "https://www.adzuna.com/", "/search",
     "Documented developer API with an academic/free tier; PH coverage must be verified"),
    ("The Muse", "US", "https://www.themuse.com/", "/api/public/jobs",
     "Documented public API, no key for basic use; PH coverage limited"),
    ("Arbeitnow", "DE", "https://www.arbeitnow.com/", "/api/job-board-api",
     "Free public job-board API, explicitly published for consumption"),
    ("Remotive", "global", "https://remotive.com/", "/api/remote-jobs",
     "Public remote-jobs API; PH-eligible remote roles only"),
    ("RemoteOK", "global", "https://remoteok.com/", "/api",
     "Public API; attribution requested"),
    ("Jobicy", "global", "https://jobicy.com/", "/api/v2/remote-jobs",
     "Free public API"),
    ("Himalayas", "global", "https://himalayas.app/", "/jobs/api",
     "Public jobs API; remote roles"),
    ("GrabJobs", "SG/SEA", "https://grabjobs.co/", "/philippines",
     "SEA-focused with a PH locale"),
    ("Jora Philippines", "AU/SEEK", "https://ph.jora.com/", "/jobs",
     "SEEK-owned; PH locale"),

    # --- Screened for the record; expected to fail -----------------------
    ("Kalibrr", "PH", "https://www.kalibrr.com/", "/job-board",
     "Philippine-operated and ideal on subject matter; ToS previously read as prohibiting"),
    ("Bossjob", "PH", "https://ph.bossjob.com/", "/jobs",
     "Philippine-operated; ToS previously read as restricting"),
    ("JobStreet Philippines", "SEEK", "https://ph.jobstreet.com/", "/jobs",
     "Largest PH board; ToS prohibit automated extraction — screened for the record"),
]


def _try(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return str(r.status), r.read().decode("utf-8", errors="replace")


def fetch_robots(home):
    """Fetch robots.txt, distinguishing four outcomes that are NOT the same.

    The first version of this function collapsed every failure into "no
    robots.txt — unrestricted", which is the same error that wrongly excluded
    PhilJobNet, running in the opposite direction: a host we could not reach was
    being recorded as a host that permits everything.

      200        -> parse it
      404 / 410  -> genuinely absent; RFC 9309 reads this as no restrictions
      401 / 403  -> access to robots.txt is itself refused. RFC 9309 lumps this
                    with 4xx, but a 403 on robots.txt in practice means a bot
                    filter is turning us away, which is evidence of an intent to
                    block automated access, not of permission. Recorded
                    separately and NOT read as consent.
      5xx        -> RFC 9309: treat as fully disallowed
      unreachable-> cannot establish anything; blocked, per the study's rule
                    that consent cannot be inferred from a host whose identity
                    or policy cannot be verified

    Also retries with and without the www. prefix, because a hostname mismatch
    is a property of the hostname, not of the operator's policy.
    """
    p = urlparse(home)
    host = p.netloc
    alts = [host]
    alts.append(host[4:] if host.startswith("www.") else "www." + host)

    last = None
    for h in alts:
        url = f"{p.scheme}://{h}/robots.txt"
        try:
            status, raw = _try(url)
            return url, status, raw, "ok"
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return url, f"HTTP {e.code}", "", "absent"
            if e.code in (401, 403):
                last = (url, f"HTTP {e.code}", "", "refused")
                continue
            last = (url, f"HTTP {e.code}", "", "server_error" if e.code >= 500 else "http_error")
            continue
        except Exception as e:
            last = (url, type(e).__name__, "", "unreachable")
            continue
    return last or (f"{p.scheme}://{host}/robots.txt", "unknown", "", "unreachable")


def star_group(raw):
    """The record applying to User-agent: * (the group we would fall under)."""
    lines = [l.split("#")[0].rstrip() for l in raw.splitlines()]
    out, in_star = [], False
    for l in lines:
        if re.match(r"(?i)^\s*user-agent:", l):
            in_star = re.match(r"(?i)^\s*user-agent:\s*\*\s*$", l) is not None
            continue
        if in_star and l.strip():
            out.append(l.strip())
    return out


def verdict(raw, want_path, outcome="ok"):
    if outcome == "absent":
        return "no robots.txt (404) — RFC 9309: unrestricted", False, ""
    if outcome == "refused":
        return "robots.txt REFUSED (401/403) — bot filter, not consent", False, ""
    if outcome == "unreachable":
        return "UNREACHABLE — policy cannot be established", False, ""
    if outcome == "server_error":
        return "5xx — RFC 9309: treat as fully disallowed", False, ""
    if not raw.strip():
        return "empty robots.txt — unrestricted", False, ""
    grp = star_group(raw)
    disallows = [l.split(":", 1)[1].strip() for l in grp
                 if l.lower().startswith("disallow:")]
    allows = [l.split(":", 1)[1].strip() for l in grp
              if l.lower().startswith("allow:")]
    sig = ""
    for l in raw.splitlines():
        if l.strip().lower().startswith("content-signal:"):
            sig = l.split(":", 1)[1].strip()
            break
    ai_no = bool(re.search(r"ai-train\s*=\s*no", sig, re.I))

    if any(d == "/" for d in disallows):
        return "BLANKET DISALLOW (/)", ai_no, sig
    hits = [d for d in disallows if d and want_path.startswith(d)]
    if hits:
        if any(a and want_path.startswith(a) and len(a) > len(max(hits, key=len))
               for a in allows):
            return f"allowed (Allow overrides {hits[0]})", ai_no, sig
        return f"DISALLOWS target path ({hits[0]})", ai_no, sig
    return "target path not disallowed", ai_no, sig


def main():
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = []
    print(f"{'source':<26}{'ctry':<8}{'robots':<10}{'verdict':<34}{'ai-train=no'}")
    print("-" * 92)
    for name, country, home, path, note in CANDIDATES:
        url, status, raw, outcome = fetch_robots(home)
        v, ai_no, sig = verdict(raw, path, outcome)
        blocked = ("BLANKET" in v or "DISALLOWS" in v or ai_no
                   or outcome in ("refused", "unreachable", "server_error"))
        rows.append({
            "checked_utc": ts, "source": name, "operator_country": country,
            "home": home, "intended_path": path, "robots_url": url,
            "robots_status": status, "fetch_outcome": outcome,
            "robots_verdict": v,
            "content_signal": sig, "ai_train_declined": ai_no,
            "screen_result": ("EXCLUDE" if blocked
                              else "SHORTLIST — needs API/ToS/auth review"),
            "notes": note,
        })
        print(f"{name:<26}{country:<8}{status:<10}{v[:33]:<34}{'YES' if ai_no else '-'}")

    out = DOCS / "board_survey.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    short = [r for r in rows if r["screen_result"].startswith("SHORTLIST")]
    excl = [r for r in rows if r["screen_result"] == "EXCLUDE"]
    print(f"\n{len(short)} shortlisted, {len(excl)} excluded on robots/Content-Signal alone")
    print("\nSHORTLIST — none of these is cleared. Each still needs:")
    print("  (a) a DOCUMENTED PUBLIC API,  (b) no authentication,  (c) a ToS review")
    for r in short:
        print(f"    {r['operator_country']:<8}{r['source']:<26}{r['notes'][:52]}")
    if excl:
        print("\nEXCLUDED on this screen:")
        for r in excl:
            print(f"    {r['source']:<26}{r['robots_verdict'][:44]}")
    print(f"\n-> {out}")


if __name__ == "__main__":
    main()
