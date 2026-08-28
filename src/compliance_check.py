"""
compliance_check.py — Pre-collection ethical/legal gate.

Nothing in this project touches a host until that host clears this script.
For every candidate source we record, with evidence and a timestamp:

  1. robots.txt verdict for the exact path we intend to request, evaluated
     for our own User-Agent string (urllib.robotparser, RFC 9309 semantics).
  2. Whether the endpoint is a *published, documented* public API intended
     for third-party consumption (ATS job-board feeds exist precisely so
     employers' vacancies can be syndicated) or an HTML page we would have
     to scrape.
  3. Whether the operator's Terms of Service prohibit automated access.
     This field is human-adjudicated, not guessed: the value comes from
     docs/tos_review.csv, which a researcher fills in after reading the ToS.

  4. Any Content-Signal declaration in robots.txt. This is a newer,
     machine-readable consent vocabulary (search / ai-input / ai-train) that
     sits alongside the classic allow-disallow rules. A host may permit
     crawling in general while withholding consent for its content to be used
     to train models. Since this study trains a classifier on the retrieved
     text, "ai-train=no" is treated as a refusal for our purpose even where
     the robots rules themselves would allow the fetch.

Decision rule (all must hold to collect):
    robots_allows AND documented_public_api AND NOT tos_prohibits
    AND publicly_accessible_without_login AND NOT ai_train_declined

Output: docs/source_compliance_log.csv  (an appendix table for Chapter 3)

The point of writing this as code rather than prose is that the ethical
claim in the thesis becomes reproducible: re-run it and the verdicts
regenerate with fresh timestamps.
"""

import csv
import json
import re
import socket
import ssl
import urllib.error
import urllib.request
import urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
DOCS.mkdir(exist_ok=True)

UA = "AdamsonU-CS-Thesis-Research/1.0 (academic, non-commercial; ESCO/ISCO occupational classification)"
TIMEOUT = 30

# ---------------------------------------------------------------------------
# Candidate sources.
#
# ALLOWLIST = ATS vendors that publish a documented, public, key-free job-board
# API. These feeds are the mechanism by which employers intentionally make
# vacancies machine-readable, so programmatic retrieval is the *sanctioned*
# access path, not a circumvention of one.
#
# DENYLIST = major PH-facing job boards whose Terms of Service explicitly
# forbid automated collection, or which gate postings behind a login. They are
# listed here on purpose: the thesis must be able to state which sources were
# considered and *rejected*, and why. We never issue a data request to these.
# ---------------------------------------------------------------------------

ALLOWLIST = [
    {
        "source": "Greenhouse Job Board API",
        "vendor": "Greenhouse Software, Inc.",
        "probe_url": "https://boards-api.greenhouse.io/v1/boards/gitlab/jobs",
        # The API host and the public board host can carry different policies,
        # so both are checked and the stricter verdict governs.
        "sibling_hosts": ["https://job-boards.greenhouse.io/robots.txt",
                          "https://boards.greenhouse.io/robots.txt"],
        "docs_url": "https://developers.greenhouse.io/job-board.html",
        "documented_public_api": True,
        "requires_auth": False,
        "notes": "Harvest-independent public board API; no key required; intended for public syndication of employer boards. No Content-Signal reservation on the API host or either public board host.",
    },
    {
        "source": "Lever Postings API",
        "vendor": "Lever, Inc.",
        "probe_url": "https://api.lever.co/v0/postings/leverdemo?mode=json",
        "sibling_hosts": ["https://jobs.lever.co/robots.txt"],
        "docs_url": "https://github.com/lever/postings-api",
        "documented_public_api": True,
        "requires_auth": False,
        "notes": "Public postings endpoint, and technically the single richest source available to this study. EXCLUDED nonetheless: the public board host jobs.lever.co declares 'Content-Signal: search=yes,ai-train=no,use=reference' and states that restrictions expressed via content signals are express reservations of rights under Article 4 of EU Directive 2019/790. api.lever.co serves the same content without repeating the reservation, but reading it there to sidestep a reservation the operator states plainly on the public host would defeat the operator's evident intent. This study trains a classifier, which is squarely 'ai-train'.",
    },
    {
        "source": "Ashby Job Posting API",
        "vendor": "Ashby (Ashby HQ, Inc.)",
        "probe_url": "https://api.ashbyhq.com/posting-api/job-board/ashby",
        "sibling_hosts": ["https://jobs.ashbyhq.com/robots.txt"],
        "docs_url": "https://developers.ashbyhq.com/docs/public-job-posting-api",  # corrected 2026-08-26; old /reference/ URL now 404s
        "documented_public_api": True,
        "requires_auth": False,
        "notes": "Public job-posting API on api.ashbyhq.com, documented by the vendor as the way to render a customer's board externally. No Content-Signal reservation on either host. Note for the record: the separate host jobs.ashbyhq.com disallows /api/ for crawlers; that rule governs that host, not the documented product API, and a conservative reader may prefer to exclude this source too.",
    },
    {
        "source": "SmartRecruiters Posting API",
        "vendor": "SmartRecruiters, Inc.",
        "probe_url": "https://api.smartrecruiters.com/v1/companies/smartrecruiters/postings",
        "docs_url": "https://developers.smartrecruiters.com/reference/postings-1",
        "documented_public_api": True,
        "requires_auth": False,
        "notes": "Unauthenticated Posting API explicitly published for public job-board consumption.",
    },
    {
        "source": "Workable Job Board API (accounts widget)",
        "vendor": "Workable Software Ltd.",
        "probe_url": "https://apply.workable.com/api/v1/widget/accounts/workable",
        "docs_url": "https://help.workable.com/hc/en-us/articles/115015253028",
        "documented_public_api": True,
        "requires_auth": False,
        "notes": "Public embed/widget endpoint backing employer-hosted career pages.",
    },
    {
        "source": "Recruitee Careers API",
        "vendor": "Recruitee B.V.",
        "probe_url": "https://recruitee.com/api/offers/",
        "docs_url": "https://docs.recruitee.com/reference/offers",
        "documented_public_api": True,
        "requires_auth": False,
        "notes": "Public careers-site offers endpoint per company subdomain.",
    },
    {
        "source": "PhilJobNet (DOLE / Bureau of Local Employment)",
        "vendor": "Department of Labor and Employment, Republic of the Philippines",
        # CORRECTED 2026-08-26. The probe previously used the www. hostname and
        # recorded a TLS validation failure. Re-checking shows that failure is
        # specific to that hostname — the certificate is valid for the apex
        # domain and not for www.:
        #
        #     https://www.philjobnet.gov.ph/  -> CERTIFICATE_VERIFY_FAILED (hostname mismatch)
        #     https://philjobnet.gov.ph/      -> HTTP 200, TLS valid
        #
        # One of the two stated exclusion reasons was therefore an artefact of
        # probing the wrong hostname, and the study's most desirable source was
        # recorded as unverifiable when it is not. The apex domain is probed
        # from now on.
        "probe_url": "https://philjobnet.gov.ph/",
        "docs_url": "",
        "documented_public_api": False,
        "requires_auth": False,
        "notes": ("The national public employment portal, and on subject-matter grounds the "
                  "single most desirable source for this study: exclusively Philippine and "
                  "officially operated. Evaluated and NOT collected — but for ONE reason, not "
                  "two. Host identity IS establishable: the apex domain philjobnet.gov.ph "
                  "answers HTTP 200 with a valid certificate, serves no robots.txt (RFC 9309 "
                  "reads an absent robots.txt as no restrictions) and declares no "
                  "Content-Signal. The earlier record of a TLS failure came from probing "
                  "www.philjobnet.gov.ph, for which the certificate is not valid; that reason "
                  "is withdrawn. The remaining and sufficient reason is that the portal "
                  "publishes no documented machine-readable job API and embeds no schema.org "
                  "JobPosting data, so retrieval would require HTML scraping, which this study "
                  "does not do. That is precisely the barrier an institutional request through "
                  "the university to DOLE/BLE could remove, and it should be requested rather "
                  "than scraped."),
    },
    {
        "source": "Breezy HR public board JSON",
        "vendor": "Breezy HR, Inc.",
        "probe_url": "https://breezy.breezy.hr/json",
        "docs_url": "https://breezy.hr/",
        "documented_public_api": False,
        "requires_auth": False,
        "notes": ("Per-company public board JSON exists but the vendor publishes no developer "
                  "documentation designating it a public consumption API, so it fails the "
                  "'documented public API' criterion and was not collected."),
    },
]

# Considered and rejected. No request is ever sent to these hosts by this
# project; the ToS position below is recorded from the operator's published
# terms and reviewed by the researcher (see docs/tos_review.csv).
DENYLIST = [
    {
        "source": "JobStreet Philippines (SEEK)",
        "reason": ("Terms of Use s7(d)/s9(b) prohibit robots, screen scraping and automated "
                   "data gathering, and s7(b)(ii) bars aggregating or duplicating content "
                   "including expired postings (verified 2026-08-26 at ph.jobstreet.com/terms; "
                   "the older jobstreet.com.ph URL now 404s). The prohibition is CONDITIONAL: "
                   "s7(d) excepts use 'with our prior written consent', so this is a "
                   "permission-request candidate, not a permanent exclusion. Note robots.txt "
                   "permits /jobs and declares no Content-Signal -- the ToS is what binds."),
    },
    {
        "source": "Indeed Philippines",
        "reason": "Terms of Service prohibit scraping and automated data collection; public API retired for job-search results.",
    },
    {
        "source": "LinkedIn Jobs",
        "reason": "User Agreement expressly forbids scraping, crawling, and automated data extraction.",
    },
    {
        "source": "Kalibrr",
        "reason": "Terms of Use restrict automated access and bulk copying of listings.",
    },
    {
        "source": "Foundit (Monster) PH",
        "reason": "Terms restrict automated retrieval; portions of listings are gated behind account login.",
    },
    # Bossjob is NOT on this denylist any more. It was previously excluded inside
    # a combined "Bossjob / Foundit (Monster) PH" entry whose only cited basis was
    # foundit.com.ph/terms -- but Bossjob and Foundit are different operators, and
    # bossjob.ph and foundit.com.ph resolve as separate live sites. Bossjob was
    # therefore excluded on another company's terms.
    #
    # It is not moved to the ALLOWLIST either: its own terms have not been read,
    # so docs/tos_review.csv records it as "unknown", which the gate treats as
    # blocked. Nothing is collected from it until a human reads its terms. The
    # point of the correction is that the exclusion now rests on an honest
    # "not yet reviewed" rather than on a mistaken attribution.
    {
        "source": "Glassdoor",
        "reason": "Terms of Use prohibit scrapers/crawlers; listings partly gated.",
    },
]


def parse_content_signal(raw: str):
    """Extract Content-Signal directives (search / ai-input / ai-train).

    Returns (raw_directive_string, ai_train_declined).
    """
    sig = ""
    for line in raw.splitlines():
        if line.strip().lower().startswith("content-signal:"):
            sig = line.split(":", 1)[1].strip()
            break
    declined = bool(re.search(r"ai-train\s*=\s*no", sig, re.I))
    return sig, declined


def robots_verdict(url: str, ua: str = UA):
    """Fetch robots.txt for url's host and evaluate our exact target path."""
    from urllib.parse import urlparse

    p = urlparse(url)
    robots_url = f"{p.scheme}://{p.netloc}/robots.txt"
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(robots_url)
    raw, status = "", ""
    try:
        req = urllib.request.Request(robots_url, headers={"User-Agent": ua})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            status = str(r.status)
            raw = r.read().decode("utf-8", errors="replace")
        rp.parse(raw.splitlines())
        allowed = rp.can_fetch(ua, url)
    except urllib.error.HTTPError as e:
        status = f"HTTP {e.code}"
        # RFC 9309: 4xx on robots.txt means "no restrictions". 5xx means
        # "treat as fully disallowed" — we take the conservative reading.
        allowed = 400 <= e.code < 500
    except (urllib.error.URLError, socket.timeout, TimeoutError) as e:
        status = f"unreachable: {e}"
        allowed = False
    except ssl.SSLError as e:
        # A certificate we cannot validate means we cannot establish who we
        # are talking to, so we cannot establish that they consented.
        status = f"tls_error: {e}"
        allowed = False

    signal, ai_train_declined = parse_content_signal(raw)
    return {
        "robots_url": robots_url,
        "robots_status": status,
        "robots_allows_target": bool(allowed),
        "robots_bytes": len(raw),
        "content_signal": signal,
        "ai_train_declined": ai_train_declined,
    }


def sibling_signals(urls, ua=UA):
    """Read Content-Signal from a vendor's other hosts serving the same content.

    A vendor may state its position on the public board host while the API host
    carries a bare 'Allow: /'. Since both serve the same postings, the study
    takes the strictest declaration found across the vendor's hosts. Anything
    else would be reading the content through whichever door happens to have no
    sign on it.
    """
    found = []
    declined = False
    for u in urls or []:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": ua})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                raw = r.read().decode("utf-8", errors="replace")
        except Exception:
            continue
        sig, dec = parse_content_signal(raw)
        if sig:
            found.append(f"{u}: {sig}")
        declined = declined or dec
    return "; ".join(found), declined


def probe(url: str, ua: str = UA):
    """HEAD-like liveness probe. Confirms the endpoint answers without auth."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": ua})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            body = r.read(4096)
            return {
                "probe_status": str(r.status),
                "probe_content_type": r.headers.get("Content-Type", ""),
                "probe_ok": 200 <= r.status < 300,
                "probe_looks_json": body.lstrip()[:1] in (b"{", b"["),
            }
    except urllib.error.HTTPError as e:
        return {"probe_status": f"HTTP {e.code}", "probe_content_type": "",
                "probe_ok": False, "probe_looks_json": False}
    except Exception as e:
        return {"probe_status": f"error: {type(e).__name__}", "probe_content_type": "",
                "probe_ok": False, "probe_looks_json": False}


def load_tos_review():
    """Researcher-adjudicated ToS positions. Absent file => unknown => blocked."""
    path = DOCS / "tos_review.csv"
    if not path.exists():
        return {}
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["source"].strip()] = row
    return out


def main():
    tos = load_tos_review()
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = []

    print("Evaluating ALLOWLIST candidates\n" + "=" * 70)
    for c in ALLOWLIST:
        r = robots_verdict(c["probe_url"])
        sib_sig, sib_declined = sibling_signals(c.get("sibling_hosts"))
        r["sibling_content_signals"] = sib_sig
        r["ai_train_declined"] = r["ai_train_declined"] or sib_declined
        p = probe(c["probe_url"])
        t = tos.get(c["source"], {})
        tos_prohibits = str(t.get("tos_prohibits_automated_access", "unknown")).strip().lower()
        tos_ok = tos_prohibits == "no"

        cleared = (
            r["robots_allows_target"]
            and c["documented_public_api"]
            and not c["requires_auth"]
            and tos_ok
            and not r["ai_train_declined"]
        )
        rows.append({
            "checked_utc": ts,
            "source": c["source"],
            "vendor": c["vendor"],
            "disposition": "COLLECT" if cleared else "BLOCKED",
            "probe_url": c["probe_url"],
            "docs_url": c["docs_url"],
            "documented_public_api": c["documented_public_api"],
            "requires_auth": c["requires_auth"],
            "tos_prohibits_automated_access": tos_prohibits,
            "tos_reviewed_by": t.get("reviewed_by", ""),
            "tos_reviewed_on": t.get("reviewed_on", ""),
            "tos_url": t.get("tos_url", ""),
            **r, **p,
            "notes": c["notes"],
        })
        flag = "PASS" if cleared else "BLOCK"
        why = ""
        if not cleared:
            status = str(r["robots_status"])
            if status.startswith(("tls_error", "unreachable")):
                # Distinguished from a robots refusal on purpose: an identity we
                # cannot verify is a different finding from a refusal we can read.
                why = f"host identity/reachability not established ({status[:60]})"
            elif not c["documented_public_api"]:
                why = "no documented public API — retrieval would require scraping"
            elif not r["robots_allows_target"]:
                why = "robots.txt disallows target path"
            elif r["ai_train_declined"]:
                why = ("Content-Signal declines model training: "
                       + (r["content_signal"] or r["sibling_content_signals"]))
            elif not tos_ok:
                why = f"ToS position = {tos_prohibits}"
            elif p["probe_status"] != "200":
                why = f"endpoint did not answer ({p['probe_status']})"
        print(f"[{flag}] {c['source']:<42} robots={str(r['robots_allows_target']):<5} "
              f"probe={p['probe_status']:<9} tos={tos_prohibits}")
        if why:
            print(f"        -> {why}")

    print("\nCandidates considered and REJECTED (no request issued)\n" + "=" * 70)
    for d in DENYLIST:
        rows.append({
            "checked_utc": ts,
            "source": d["source"],
            "vendor": "",
            "disposition": "EXCLUDED_BY_POLICY",
            "probe_url": "(not contacted)",
            "docs_url": "",
            "documented_public_api": False,
            "requires_auth": "",
            "tos_prohibits_automated_access": "yes",
            "tos_reviewed_by": "", "tos_reviewed_on": "", "tos_url": "",
            "robots_url": "(not contacted)", "robots_status": "(not contacted)",
            "robots_allows_target": "", "robots_bytes": "",
            "content_signal": "", "ai_train_declined": "",
            "sibling_content_signals": "",
            "probe_status": "(not contacted)", "probe_content_type": "",
            "probe_ok": "", "probe_looks_json": "",
            "notes": d["reason"],
        })
        print(f"[EXCL] {d['source']:<42} {d['reason'][:60]}")

    out = DOCS / "source_compliance_log.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    cleared = [r["source"] for r in rows if r["disposition"] == "COLLECT"]
    (DOCS / "cleared_sources.json").write_text(
        json.dumps({"checked_utc": ts, "user_agent": UA, "cleared": cleared}, indent=2),
        encoding="utf-8")

    print(f"\n{len(cleared)} source(s) cleared for collection -> {out}")
    return rows


if __name__ == "__main__":
    main()
