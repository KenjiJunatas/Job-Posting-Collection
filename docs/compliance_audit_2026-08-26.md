# Meticulous compliance and ethics audit

Conducted 2026-08-26. Scope: does this project, as it actually runs, violate any
Terms of Service, consent signal, or ethical commitment it has made?

**Headline: one real violation was found in the live corpus, and remediated.**
Everything else checks out, with three residual concerns recorded below.

---

## 1. Violation found and remediated

### 1.1 What happened

The consent gate checked the **ATS vendor** — Greenhouse, Ashby, and their
sibling board hosts. That is the check that excluded Lever.

It never checked the **employer**. A posting has two parties with a claim on it:
the vendor operates the pipe, but the employer authored the content. Many
employers serve their board from their own domain, and the corpus records those
as the canonical `source_url`:

```
jobs.solarwinds.com  17    www.payoneer.com   5
www.five9.com        10    www.thunes.com     4
www.netskope.com      9    www.okta.com       2
www.workato.com       6    www.riotgames.com  1
```

Checking those hosts found:

| Host | Postings | Finding |
|---|---|---|
| **www.payoneer.com** | 5 | **`Content-Signal: search=yes,ai-train=no,use=reference`** |
| **www.thunes.com** | 4 | `www` → 403 Forbidden; apex → infinite redirect loop. Policy cannot be established |

**Payoneer declares the identical reservation that excluded Lever.** Five
Payoneer postings had been retrieved through Greenhouse's API while Payoneer's
own careers host declined AI training. That is exactly the act the study refused
when it dropped Lever and ~2/3 of its pilot corpus: *reading an operator's
content through whichever door happens to have no sign on it.*

The study's own principle condemned this. It was simply never applied one level
down, to the employer.

### 1.2 Remediation

- `src/employer_consent.py` added. It checks every employer-controlled host in
  the ledger for a Content-Signal reservation, caches per host (one request per
  employer, not per posting), and blocks postings from declining employers.
- Unreachable or `401`/`403`/redirect-looping hosts are treated as **blocked**,
  not permitted. RFC 9309 would read a 4xx as "no restrictions"; this study is
  deliberately stricter, because the question is consent, not crawl-legality.
- **9 postings purged** (5 Payoneer + 4 Thunes). Ledger 189 → 180.
- Exclusions logged to `docs/employer_consent_exclusions.csv`; prior ledger kept
  at `postings_ledger.csv.bak-preconsent`.

### 1.3 Effect on results

| | Before | After |
|---|---|---|
| Ledger | 189 | 180 |
| Analysis corpus | 177 | 169 |
| **Labelled (binary)** | **45** (24/21) | **44** (24/20) |
| Employers | 22 | 21 |
| Three-class | 126 | 119 |

One labelled posting was lost, from Thunes. Payoneer contributed none — all five
had already been screened out as sales/service roles.

**This must be disclosed in the thesis**, not silently absorbed. The corpus
shrank for an ethical reason, and that is the same kind of fact as the Lever
exclusion — arguably the study's most citable finding.

---

## 2. The two collected sources, re-verified from primary documents

### 2.1 Greenhouse — clean

**API status confirmed.** The vendor's own open-source documentation
(`github.com/grnhse/greenhouse-api-docs`) documents
`GET /v1/boards/{token}/jobs` as unauthenticated for read; authentication is
required only for `POST` applications. No rate limit and no usage restriction are
stated.

**The one prohibition found, and why it does not apply.** The *My Greenhouse
User Agreement* bars "automated means, including spiders, robots, crawlers, or
similar means or processes to access or use the Services". But it defines its own
scope: *"This User Agreement sets forth the terms and conditions of your use of
**My Greenhouse** (the 'Services')"* — a job-seeker account product at
`my.greenhouse.io`.

**This project never contacts `my.greenhouse.io`.** It reads
`boards-api.greenhouse.io`. On the agreement's own scope clause, it does not
govern the Job Board API.

*Recorded honestly:* this is a scope argument, and the acceptance clause is
browsewrap ("or ACCESSING THE SERVICES"). It is a reasonable reading, not a
certainty.

**robots.txt:** `boards-api.greenhouse.io` = `Disallow: /embed/` only; the path
used is permitted. `job-boards.greenhouse.io` and `boards.greenhouse.io` permit
the board paths. No Content-Signal on any of the three.

**Gap noted:** `greenhouse.io/terms` now 301s to `greenhouse.com/terms`, which
returns **404**. No general site Terms of Use could be located.

### 2.2 Ashby — permitted, but the record must be more precise than "no"

**Customer Terms of Service bind only customers** — entities that "completed a
purchase via an Order" or "logged into the Service". This project is neither.
Those terms contain **no** prohibition on automated access, bots, scrapers or
data mining.

**The public API documentation contains no terms at all** — no terms of use, no
rate limits, no attribution requirement, no restriction on third-party use. The
recorded docs URL had also gone stale (`/reference/introduction-to-the-job-posting-api`
now 404s; current is `/docs/public-job-posting-api`).

So the accurate characterisation is **an absence of prohibition, not an
affirmative grant** — and `tos_review.csv` has been updated to say exactly that
rather than a bare "no".

**Caveat for Chapter III.** The documentation's stated use case is *"If you host
your own careers page, you can use this data to populate it."* Building a
research corpus is narrower than that permission contemplates. Ashby neither
permits nor forbids research use in writing. This should be disclosed, not
glossed.

**robots.txt:** `api.ashbyhq.com` returns **401**. The sibling `jobs.ashbyhq.com`
disallows `/api/` but **permits** the posting paths the study records as
`source_url`.

---

## 3. Technical conduct

| Check | Result |
|---|---|
| User-Agent | `AdamsonU-CS-Thesis-Research/1.0 (academic, non-commercial; ESCO/ISCO occupational classification)` — honest, identifiable, states purpose and non-commercial status. **Never spoofed.** |
| Rate limiting | 0.35 s/host ≈ 2.9 req/s. Neither Greenhouse nor Ashby declares a `Crawl-delay`. Daily load is 36 requests. |
| robots paths | Verified for the exact paths requested, not just the domain |
| Auth circumvention | None. Only unauthenticated endpoints; no login, no key, no paywall |
| WAF/bot filters | **Not circumvented.** DOLE, DICT, PEZA and others returned 403; browser-UA spoofing was considered and rejected as the same circumvention the Lever decision refused |
| Reprocessing | `--reprocess` rebuilds from stored snapshots, so corrections cost hosts nothing |
| Personal data | Zero found in 189 postings; redaction runs at ingestion. See `privacy_impact_assessment.md` |

---

## 4. Residual concerns — unresolved, and stated rather than buried

### 4.1 135 postings whose employer host is never checked

`employer_consent.py` can only check employers that serve their board on their
own domain. For postings whose canonical URL is vendor-hosted —
`job-boards.greenhouse.io` (74), `jobs.ashbyhq.com` (42),
`boards.eu.greenhouse.io` (19) — **the employer's own domain is never
identified or checked.**

Those employers may declare reservations on their corporate sites that this
project cannot see. Resolving it requires mapping each `board_token` to the
employer's actual domain, which is inference, not fact.

**Honest position: the employer-consent check is partial. It covers 45 of 180
postings.** That limitation belongs in Chapter III.

### 4.2 An asymmetry in how 401/403 on robots.txt is treated

`api.ashbyhq.com` returns 401 for robots.txt, and the project relies on RFC 9309
(4xx → no restrictions) to proceed. But `survey_job_boards.py` and
`employer_consent.py`, written today, treat 401/403 as *"a filter refused us;
policy cannot be established"* and block.

**The same signal is being read two ways** — permissively for a source the
project uses, strictly for sources it does not. That is not defensible as
stated.

Suggested resolution, which does not change any outcome: rest Ashby's admission
on the two independent grounds that do hold — a vendor-documented public
unauthenticated API, and a sibling host (`jobs.ashbyhq.com`) that serves robots
and permits the posting paths — and stop relying on the 401 at all. Then apply
the strict reading uniformly.

### 4.3 Copyright and institutional review

- **Copyright.** Job advertisements are copyrightable text. The study reproduces
  them into a research corpus. No fair-use / fair-dealing analysis exists in the
  project documents. Under the PH IP Code, research and private study exceptions
  are the relevant provisions and should be addressed explicitly rather than
  assumed.
- **Ethics board.** The PIA states it does not replace institutional review.
  **No record of an ethics-board submission or approval exists in this repo.**
  For a thesis this is normally required, and its absence is the largest
  procedural gap remaining.

---

## 5. Verdict

**Does the project violate any ToS?** Not as it now stands. Greenhouse's only
automation prohibition is scoped to a product this project never touches;
Ashby's customer terms do not bind it and its API publishes no restrictions.

**Did it violate a consent signal?** **Yes — Payoneer's `ai-train=no`, on 5
postings, for one day.** Found, purged, and the gap closed in code.

**Was anything circumvented?** No. No authentication, no paywall, no bot filter,
no UA spoofing, no robots rule.

**Is anything still unresolved?** Three things, all recorded above: the partial
employer check (§4.1), the 401 asymmetry (§4.2), and copyright / ethics-board
review (§4.3).

The honest summary for a supervisor: *the project's stated standard is stricter
than common practice, and it was applied to vendors but not to employers. Applying
it consistently cost 9 postings and one labelled row. The remaining gaps are
documented rather than closed.*

---

## Reproduce

```bash
python src/compliance_check.py            # vendor gate
python src/employer_consent.py            # employer gate (--purge to enforce)
python src/audit_ph_sources.py            # 26-source consent screen
python src/verify_provenance.py --online  # corpus is real
python src/test_privacy.py                # redactor regression
```
