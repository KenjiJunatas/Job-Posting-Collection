# Every avenue for Philippine job-posting data: an exhaustive consent audit

Compiled 2026-08-26. Reproduce with `python src/audit_ph_sources.py`
(26 sources) and `python src/survey_job_boards.py` (20 sources).
Machine-readable results: `docs/ph_source_audit.csv`, `docs/board_survey.csv`.

## What this audit can and cannot decide

Each host was asked for exactly one file — `robots.txt` — which exists to be
fetched. Nothing else was requested and nothing was collected. That establishes
**2 of the study's 5 admission criteria**: whether the target path is permitted,
and whether a `Content-Signal` reservation applies.

The other three — a **documented public API**, **no authentication**, and the
**Terms of Service** — are not machine-decidable. Every "shortlist" below means
*a human must now review it*, never *cleared to collect*.

Two rules are encoded here because this project learned both the hard way:

- **A failure to reach a host is not permission.** 404 = absent (RFC 9309:
  unrestricted); 401/403 = a filter refused us and policy cannot be read; 5xx =
  treat as disallowed; unreachable = blocked.
- **A hostname failure is not an operator's policy.** Every host is tried with
  and without `www.`.

---

## 1. Three corrections to the existing record

### 1.1 PSA declines AI training — this refutes an earlier recommendation

The Philippine Statistics Authority publishes, in its `robots.txt`:

```
Content-Signal: search=yes,ai-train=no,use=reference
```

with the same Art. 4 EU 2019/790 express-reservation language that excluded
Lever. `openstat.psa.gov.ph` declares it too.

`docs/untried_data_avenues.md` §3 recommended obtaining PSA occupational
distributions. **That recommendation must be scoped, and the distinction is
sharp:**

- **Permitted:** citing PSA's *published aggregate statistics* in Chapters III
  and V as a representativeness benchmark. That is ordinary scholarly citation
  of a published figure, not collecting content to train a model.
- **Not permitted:** harvesting PSA content into the corpus, or using their text
  as training data. `ai-train=no` binds that squarely.

The thesis only ever needed the former, so the recommendation survives — but it
must be written as *cite the published figure*, not *collect from PSA*.

### 1.2 JobStreet's prohibition is conditional, not absolute

Verified 2026-08-26 at `ph.jobstreet.com/terms` (the previously recorded URL now
308-redirects to a 404):

> **§7(d)** "You may not use data mining, robots, screen scraping, or similar
> automated data gathering... **except with our prior written consent.**"

§9(b) bars automated access/collection; §7(b)(ii) bars aggregating content
"including expired job postings". The exclusion stands — but §7(d)'s carve-out
makes the largest Philippine board a **permission-request candidate**, not a
permanent exclusion. There is no research or non-commercial exemption, so
silence is not permission.

Note the tension the gate handles correctly: JobStreet's **robots.txt permits**
`/jobs` and `/job-search` and declares no Content-Signal. A robots-only
assessment would have admitted it. The ToS binds.

### 1.3 Bossjob was excluded on a different company's terms

`tos_review.csv` carried a single row, "Bossjob / Foundit (Monster) PH", citing
only `foundit.com.ph/terms`. **These are different operators** — `bossjob.ph` and
`foundit.com.ph` resolve as separate live sites.

Row split. Bossjob is now recorded `unknown` (which the gate treats as blocked)
with its own terms **unread**. This is a correction of the record, not a
clearance.

---

## 2. Results by category

### A. ATS vendors — 8 shortlisted, all pure desk work

| Vendor | robots | Content-Signal | Status |
|---|---|---|---|
| **Manatal** | path permitted | none | **Shortlist — SEA-focused, highest a-priori PH relevance** |
| iCIMS | path permitted | none | Shortlist — large enterprise footprint |
| JazzHR, Comeet, Pinpoint, Rippling | path permitted | none | Shortlist |
| Recruitee | path permitted | none | Shortlist — was blocked on *unknown* ToS, not on robots |
| Breezy HR | path permitted | none | Shortlist — board JSON exists but is undocumented |
| Workable | path permitted | **ai-train=no** | **Closed** |
| SmartRecruiters | `Disallow: /` | — | **Closed** |
| SAP SuccessFactors | `Disallow: /` | — | **Closed** |
| **Workday** | per-tenant hosts | unknown | **Untestable generically — needs a known PH tenant** |

**Workday remains the largest single blind spot.** It is the dominant ATS among
exactly the employers this study most wants — Accenture, Concentrix, TELUS,
Sutherland — and the current frame skews to venture-backed tech instead. It must
be evaluated against a specific PH tenant.

### B. Philippine direct-post boards — the highest-value category

These originate their listings, so they carry **no aggregator laundering
problem**, and they reach local SMEs, provincial employers and non-engineering
BPO roles that an ATS-only frame structurally cannot see.

| Board | robots | Binding question |
|---|---|---|
| **OnlineJobs.ph** | permitted, no signal | ToS unread |
| **Mynimo** | permitted, no signal | ToS unread. Cebu/Visayas coverage |
| **Bossjob PH** | permitted, no signal, `/onsite-job` explicitly allowed | ToS unread (see §1.3) |
| **Kalibrr** | permitted, no signal | ToS reviewed as prohibiting — **re-check for a JobStreet-style consent carve-out** |
| **JobStreet PH** | permitted, no signal | ToS prohibits *except with prior written consent* |
| Jora PH | permitted, no signal | SEEK-owned — check against JobStreet's terms |
| WorkAbroad.ph | permitted, no signal | Overseas roles — fails PH-exclusivity |

**For every one of these, robots.txt is not the obstacle. The ToS is.**

### C. Aggregators — closed as a category, on principle

Jooble, Careerjet, Adzuna, Jobicy, Himalayas, Remotive, The Muse, Arbeitnow,
GrabJobs, RemoteOK.

**Consent laundering is decisive.** Aggregators re-publish postings they did not
originate. A permissive aggregator API does not establish consent for the
underlying posting; reading a restricted posting through an unrestricted
aggregator is exactly the move this study refused with Lever.

Individually notable: **RemoteOK declares `ai-train=no`**. **Adzuna, Remotive and
GrabJobs return 403 on robots.txt itself** — a bot filter refusing us is evidence
of intent to block, not permission. **Careerjet disallows `/job/` and
`/jobview/`** on its web host.

An aggregator is acceptable only where it originates the listing or its terms
warrant a right to sub-license. **Record this position in Chapter III** — it
turns a category refusal into a stated methodological principle.

### D. Philippine government and open data — mostly unreachable remotely

| Source | Result |
|---|---|
| **PhilJobNet** | HTTP 200, valid TLS, no robots.txt (unrestricted), no Content-Signal — **but no API and no `JobPosting` markup** |
| **PSA / OpenSTAT** | 200, but **`ai-train=no`** (see §1.1) |
| TESDA | robots 404 → unrestricted; no job feed |
| DOLE, DOLE BLE, DICT | **403 / unreachable** — WAF; policy cannot be read remotely |
| PEZA, IBPAP, data.gov.ph | **unreachable** — all resolve in DNS, so they exist; the block is at the edge |

**These 403s were not circumvented, deliberately.** Spoofing a browser
User-Agent to get past a bot filter is precisely the circumvention this project
refuses, and it would contradict the Lever decision. A WAF block means policy
cannot be established remotely — which the gate treats as blocked.

The correct remedy for a government source is not a better crawler. It is a
letter from the university.

### E. Machine-readable feeds

Only **Mynimo** and **Bossjob** declare sitemaps (`sitemapindex.xml`,
`sitemap.xml`). A sitemap yields URLs, not structured job data, so it still
implies page scraping.

**schema.org `JobPosting` markup remains formally undecided.** Employers embed
that JSON-LD *specifically to be machine-read* — it is what powers job search
engines — which is arguably a clearer invitation than an undocumented vendor API.
It was not probed here because doing so requires fetching content pages from
sites whose ToS are unread, and the project's own rule forbids that. **It needs a
written policy decision, not another script.**

---

## 3. What is definitively closed

| Source | Ground |
|---|---|
| LinkedIn, Indeed PH, Glassdoor, Foundit PH | ToS prohibit; no consent carve-out found |
| Lever, Workable, RemoteOK | `Content-Signal: ai-train=no` |
| PSA *as training data* | `ai-train=no` (citation of published figures remains fine) |
| SmartRecruiters, SAP SuccessFactors | `robots.txt: Disallow: /` |
| Aggregators as a class | Consent laundering |

---

## 4. Ranked remaining avenues

| # | Action | Needs permission? | Value |
|---|---|---|---|
| 1 | **Re-seed the frame** from PEZA / IBPAP employer lists | No | Highest yield per effort. 1.4% → far higher; fixes the 5-employers-hold-51% concentration |
| 2 | **Full gate on Manatal + iCIMS** | No | Manatal is SEA-focused; best odds among untried ATS |
| 3 | **Evaluate Workday** against a known PH tenant | No | Largest blind spot; reaches the big BPO employers |
| 4 | **Read the ToS** of OnlineJobs.ph, Mynimo, Bossjob, Kalibrr | No | Unlocks the only category that reaches PH SMEs |
| 5 | **Permission letters**: DOLE/PhilJobNet, JobStreet, Lever, Kalibrr | **Yes** | Only route to a step change; JobStreet §7(d) and Lever's reservation are both waivable |
| 6 | **Decide and record** the schema.org `JobPosting` position | No | Turns an omission into a documented judgement |
| 7 | Gate JazzHR, Comeet, Pinpoint, Rippling, Recruitee | No | Incremental |

Items 1–4 and 6 are desk work requiring nobody's consent. **Item 5 is the only
route to a large corpus, and it is written in letters, not code.**

---

## 5. Limits of this audit — what it does *not* establish

Stated plainly, because "every possible way" is a strong claim and this is not
quite that:

- **One network vantage point.** The 403s from DOLE, DICT, PEZA, IBPAP and
  data.gov.ph may be geo- or ASN-based. **A researcher on a Philippine
  connection may well reach these normally**, and should re-run
  `audit_ph_sources.py` from a PH network before treating them as blocked.
- **No ToS was read except JobStreet's.** Every other ToS position is inherited
  from the earlier review or unknown. That is the single largest gap.
- **English-language sources only.**
- **Not covered:** university career-services boards, regional and provincial
  job boards, LGU employment offices, PESO (Public Employment Service Office)
  listings, industry-association job boards, professional-body boards, and
  employer career pages reached directly.
- **schema.org `JobPosting`** was not probed at all, for the ethical reason in
  §2E.
- Company-specific ATS tenants (Workday and similar) cannot be enumerated
  without a per-employer list — which is exactly what item 1 would produce.

So: this is an exhaustive audit of the categories a remote screen can reach, not
proof that no further avenue exists. The largest genuinely unexplored surfaces
are **PESO/LGU listings**, **university career services**, and **Workday
tenants**.
