"""
employer_consent.py — Extend the consent gate to the EMPLOYER's own host.

The gap this closes
-------------------
compliance_check.py checks the ATS vendor: Greenhouse, Ashby, and their sibling
board hosts. That is what excluded Lever — jobs.lever.co declared
`ai-train=no`, and reading the same postings through api.lever.co would have
defeated a reservation the operator published plainly.

But a posting has TWO parties with a claim on it, and only one was being
checked. The vendor operates the pipe; the **employer authored the posting and
owns the content**. Many employers serve their own board on their own domain —
in this corpus jobs.solarwinds.com, www.five9.com, www.netskope.com,
www.payoneer.com and others — and an employer can declare a reservation there
that the vendor's API host knows nothing about.

That is the Lever situation exactly, one level down. And it was live:

    www.payoneer.com  ->  Content-Signal: search=yes,ai-train=no,use=reference

Five Payoneer postings were sitting in the corpus, retrieved through
Greenhouse's API, while Payoneer's own careers host declined AI training. The
study's own stated principle forbids that. Reading an employer's posting through
a vendor's unmarked door is the same act as reading Lever's through api.lever.co.

So: every employer-controlled host that appears in a posting's canonical
source_url is checked for a Content-Signal reservation, and postings from a
declining employer are excluded.

Conservative on unreachable hosts
---------------------------------
If an employer host cannot be reached, or refuses robots.txt with 401/403, its
policy cannot be established. Consistent with the treatment of PhilJobNet's
unverifiable identity, that is BLOCKED, not permitted. RFC 9309 would read a 4xx
as "no restrictions"; this study is deliberately stricter, because the question
here is consent, not crawl-legality.

Results are cached in docs/employer_consent_cache.json so each host is asked at
most once per refresh window — one request per employer, not per posting.

Usage:
    python src/employer_consent.py            # report on the current ledger
    python src/employer_consent.py --purge    # remove declining employers' rows
"""

import argparse
import csv
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
RAW = ROOT / "data" / "raw"
LEDGER = RAW / "postings_ledger.csv"
CACHE = DOCS / "employer_consent_cache.json"

UA = ("AdamsonU-CS-Thesis-Research/1.0 (academic, non-commercial; "
      "ESCO/ISCO occupational classification)")
TIMEOUT = 20

# Hosts operated by the ATS vendors themselves. Those are already covered by
# compliance_check.py; this module exists for everything else.
VENDOR_HOSTS = ("greenhouse.io", "ashbyhq.com", "lever.co", "workable.com",
                "smartrecruiters.com", "recruitee.com", "breezy.hr")


def is_employer_host(host: str) -> bool:
    return bool(host) and not any(v in host for v in VENDOR_HOSTS)


def check_host(host: str) -> dict:
    """Fetch robots.txt and read any Content-Signal. Tries apex and www."""
    alts = [host, host[4:] if host.startswith("www.") else "www." + host]
    last = None
    for h in alts:
        url = f"https://{h}/robots.txt"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                raw = r.read().decode("utf-8", errors="replace")
                status, outcome = str(r.status), "ok"
                break
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                raw, status, outcome = "", f"HTTP {e.code}", "absent"
                break
            # A 30x surfacing as an HTTPError means urllib gave up — in practice a
            # redirect loop. Classified as refused, not as an obscure "http_error":
            # www.thunes.com returns 403 and thunes.com loops indefinitely, and
            # both amount to "we cannot read this operator's policy".
            last = ("", f"HTTP {e.code}",
                    "refused" if e.code in (401, 403) or 300 <= e.code < 400
                    else "http_error")
        except Exception as e:
            last = ("", type(e).__name__, "unreachable")
    else:
        raw, status, outcome = last if last else ("", "unknown", "unreachable")

    sig = ""
    for line in raw.splitlines():
        if line.strip().lower().startswith("content-signal:"):
            sig = line.split(":", 1)[1].strip()
            break
    ai_declined = bool(re.search(r"ai-train\s*=\s*no", sig, re.I))

    # 'absent' (a real 404) is the only failure read as permission.
    blocked = ai_declined or outcome in ("refused", "unreachable", "http_error")
    reason = ""
    if ai_declined:
        reason = f"Content-Signal declines ai-train: {sig}"
    elif outcome == "refused":
        reason = f"robots.txt refused ({status}) — policy cannot be established"
    elif outcome in ("unreachable", "http_error"):
        reason = f"host not reachable ({status}) — policy cannot be established"

    return {"host": host, "robots_status": status, "outcome": outcome,
            "content_signal": sig, "ai_train_declined": ai_declined,
            "blocked": blocked, "reason": reason,
            "checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def load_cache():
    if CACHE.exists():
        try:
            return json.loads(CACHE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def employer_hosts_in_ledger():
    if not LEDGER.exists():
        return {}
    csv.field_size_limit(10 ** 9)
    out = {}
    with open(LEDGER, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            u = r.get("source_url") or ""
            if not u.startswith("http"):
                continue
            h = urlparse(u).netloc
            if is_employer_host(h):
                out.setdefault(h, []).append(r)
    return out


def refresh(hosts, cache, force=False):
    for h in hosts:
        if h in cache and not force:
            continue
        cache[h] = check_host(h)
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    return cache


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--purge", action="store_true",
                    help="remove rows whose employer host declines or cannot be verified")
    ap.add_argument("--refresh", action="store_true", help="re-check every host")
    args = ap.parse_args()

    by_host = employer_hosts_in_ledger()
    if not by_host:
        print("no employer-controlled hosts in the ledger")
        return 0

    cache = refresh(sorted(by_host), load_cache(), force=args.refresh)

    print("EMPLOYER-HOST CONSENT CHECK")
    print("=" * 74)
    print(f"  {'host':<28}{'n':>4}  {'robots':<11}{'verdict'}")
    blocked_rows = 0
    blocked_hosts = []
    for h in sorted(by_host, key=lambda k: -len(by_host[k])):
        c = cache[h]
        n = len(by_host[h])
        v = "BLOCKED — " + c["reason"] if c["blocked"] else "ok"
        print(f"  {h:<28}{n:>4}  {c['robots_status']:<11}{v[:52]}")
        if c["blocked"]:
            blocked_rows += n
            blocked_hosts.append(h)

    print(f"\n  {len(blocked_hosts)} host(s) blocked, covering {blocked_rows} posting(s)")

    if not args.purge:
        if blocked_hosts:
            print("\n  Run with --purge to remove them from the ledger.")
        return 0

    if not blocked_hosts:
        print("  nothing to purge")
        return 0

    csv.field_size_limit(10 ** 9)
    with open(LEDGER, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        flds, rows = rd.fieldnames, list(rd)
    keep, dropped = [], []
    for r in rows:
        h = urlparse(r.get("source_url") or "").netloc
        (dropped if (is_employer_host(h) and cache.get(h, {}).get("blocked")) else keep).append(r)

    bak = LEDGER.with_suffix(".csv.bak-preconsent")
    if not bak.exists():
        LEDGER.replace(bak)
    else:
        bak = None
    with open(LEDGER, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=flds)
        w.writeheader(); w.writerows(keep)

    log = DOCS / "employer_consent_exclusions.csv"
    with open(log, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["excluded_utc", "host", "board_token", "posting_id",
                    "job_title", "source_url", "reason"])
        for r in dropped:
            h = urlparse(r.get("source_url") or "").netloc
            w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), h,
                        r.get("board_token"), r.get("posting_id"),
                        r.get("job_title"), r.get("source_url"),
                        cache.get(h, {}).get("reason", "")])

    print(f"\n  purged {len(dropped)} posting(s); ledger {len(rows)} -> {len(keep)}")
    if bak:
        print(f"  previous ledger kept at {bak.name}")
    print(f"  exclusions logged -> {log}")
    print("\n  next: python src/ledger_to_interim.py && python src/build_dataset.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
