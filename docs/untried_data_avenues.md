# Data sources: what has been tried, and what has not

Compiled 2026-08-26, in answer to a direct question: *have all ways of getting
reliable Philippine job-posting data been tried?*

**No.** Thirteen candidate sources were evaluated and two are collected. The
avenues below were never evaluated at all, and one recorded exclusion turns out
to have been wrong.

---

## 0. Correction: PhilJobNet was excluded partly on a false premise

The national public employment portal — on subject-matter grounds the single
most desirable source for this study — was recorded as excluded for **two**
reasons: no public API, *and* a TLS certificate that did not validate, meaning
"the identity of the responding host could not be established."

The second reason was an artefact of probing the wrong hostname:

| URL probed | Result |
|---|---|
| `https://www.philjobnet.gov.ph/` | `CERTIFICATE_VERIFY_FAILED` — hostname mismatch |
| **`https://philjobnet.gov.ph/`** | **HTTP 200, TLS valid** |

The certificate is valid for the apex domain and not for `www.`. Re-checked on
the apex domain, PhilJobNet:

- answers HTTP 200 over a valid TLS connection — identity **is** establishable;
- serves **no robots.txt** (HTTP 404; RFC 9309 reads an absent robots.txt as no
  restrictions);
- declares **no** `Content-Signal` reservation;
- publishes **no** documented job API and embeds **no** schema.org `JobPosting`
  markup.

So the exclusion still stands, but on **one** ground rather than two: retrieval
would require HTML scraping, which this study does not do. `compliance_check.py`
has been corrected and the gate now records the accurate reason.

**Why this matters beyond bookkeeping.** "We could not verify who we were
talking to" and "they publish no machine-readable feed" are different findings
with different remedies. The first sounds like a dead end; the second is exactly
what an institutional request through the university to DOLE/BLE can fix. The
thesis was carrying a stronger exclusion than the evidence supported for its most
important source.

---

## 1. ATS vendors never evaluated

The candidate frame contained 8 ATS vendors. These were never considered.
`robots.txt` checked 2026-08-26 — **robots alone is not this project's standard**,
and each still needs the full gate (documented public API, ToS review, no auth,
no `ai-train` reservation) before any request is issued.

| Vendor | robots status | Blanket disallow | `ai-train=no` | Next step |
|---|---|---|---|---|
| **iCIMS** | 200 | no | none | Full gate. Large enterprise footprint. |
| **Manatal** | 200 | no | none | Full gate. **SEA/Philippine-focused vendor** — highest a-priori PH relevance. |
| **JazzHR** (`applytojob.com`) | 200 | no | none | Full gate. |
| **Comeet** | 200 | no | none | Full gate. |
| **Pinpoint** | 200 | no | none | Full gate. |
| **Rippling ATS** | 200 | no | none | Full gate. |
| SAP SuccessFactors | 200 | **YES** | — | **Exclude.** `Disallow: /` for all agents. |
| Workday | needs tenant subdomain | unknown | unknown | Cannot check generically; needs a real tenant. |
| Taleo / Oracle, Personio, Teamtailor, Jobvite, Zoho Recruit | 404 / unresolved | — | — | Needs vendor-specific host. |

**Workday deserves separate emphasis.** It is the dominant ATS among exactly the
employers this study most wants — Accenture, Concentrix, TELUS, Sutherland and
comparable large PH shared-service operations. Its career sites are served from
per-tenant hosts (`{tenant}.wd{N}.myworkdayjobs.com`), so no generic robots check
is possible; it must be evaluated against a specific known PH tenant. Given the
frame's current bias toward venture-backed tech employers, Workday is plausibly
the largest single blind spot in the corpus.

---

## 2. schema.org `JobPosting` markup — the strongest untried consent signal

Never considered, and it fits this project's ethics better than anything
currently collected.

Many employers embed `JobPosting` JSON-LD in their career pages **for the express
purpose of being machine-read** — it is the standard that powers job search
engines. A site publishing that markup is not merely tolerating automated
reading; it is formatted an invitation to it.

That is arguably a *clearer* consent signal than an undocumented vendor API, and
it is discoverable without guessing employer slugs.

Caveats to work through before adopting it: the markup sits on employer sites, so
each site's own robots.txt and terms govern; it is HTML retrieval rather than an
API call, which sits closer to the scraping line the study has drawn; and quality
varies. **Recommendation:** evaluate it explicitly and record the decision, so
the omission is a documented judgement rather than an oversight.

---

## 3. Official Philippine sources never contacted

| Source | What it offers | Status |
|---|---|---|
| **PhilJobNet (DOLE/BLE)** | Official national vacancies, exclusively PH | Reason corrected above; **request, don't scrape** |
| **DOLE Bureau of Local Employment** | JobsFit reports, labour-market intelligence | Never approached |
| **PSA** | Labour Force Survey microdata | Never approached — *validation baseline*, not postings |
| **TESDA** | Labour market intelligence reports | Never approached |
| **PEZA** | IT-BPM ecozone **locator company lists** | Never used — see §4 |
| **IBPAP** | Member directory | Never used — see §4 |
| **DICT** | ICT industry data | Never approached |

PSA is worth separating from the rest: it does not supply job postings, but it
supplies the **occupational distribution** against which an OJA corpus can be
checked for representativeness. Cedefop's work on OJA representativeness does
exactly this. It would let the thesis replace a hand-waved convenience-frame
caveat with a measured one.

---

## 4. Frame seeding — probably the cheapest large win

Not a new source, but a much better way to use the two already cleared.

The current frame is **2,622 guessed employer slugs**, of which 692 resolved live
and **36** advertise PH vacancies — a **1.4% hit rate**. The tokens were guessed
from company names, so most requests are wasted on employers that do not use
Greenhouse or Ashby at all.

Seeding from real Philippine employer registries instead would raise that rate
substantially:

- **PEZA IT-BPM ecozone locator lists** — this is very nearly the target
  population by definition;
- **IBPAP member directory** — the industry association's own membership;
- **PSE-listed companies**; BPO industry directories.

This also addresses the corpus's most acute statistical weakness. Five employers
currently hold **51%** of the 45 labelled postings, 13 employers contribute one
posting each, and employer-grouped CV leaves only ~4.4 employers per fold. **More
employers matter more than more postings** — 20 postings from 20 new employers
are worth more than 60 more from NICE.

Cost: one batch of requests to already-cleared hosts. No new consent question.

---

## 5. Direct employer permission — never attempted

Writing to Philippine employers for permission to use their published vacancies
in a non-commercial academic study has not been tried once. For a study whose
defining feature is consent, asking is the obvious untried move — and a granted
permission is a stronger artefact for Chapter III than any technical workaround.

Same for **Lever**, whose `ai-train=no` reservation cost ~2/3 of the pilot corpus.
A reservation of rights can be waived by the rights-holder. Nobody has asked.

---

## 6. Deliberately not pursued — but the reasoning should be recorded

| Avenue | Position |
|---|---|
| **Common Crawl / Wayback Machine** | Contains archived job pages. But re-using an archive does not inherit the original publisher's consent, and `ai-train=no` reservations would be laundered rather than honoured. Recommend documenting as considered and declined. |
| **Kaggle / HuggingFace job-posting datasets** | May contain PH postings, but provenance and consent are usually unstated — inconsistent with this project's standard. Same recommendation. |
| **Denylisted boards** (JobStreet, Indeed, LinkedIn, Kalibrr, Bossjob, Glassdoor) | Correctly excluded on ToS. Note that **Kalibrr and Bossjob are Philippine-operated** and would be ideal on subject matter — they belong on the permission-request list in §5, not merely on a denylist. |

---

---

## 7. Job boards and aggregators that permit collection — screened 2026-08-26

Screened with `src/survey_job_boards.py`, which fetches one file per host
(robots.txt) and reads nothing else. **It answers 2 of the study's 5 criteria.**
Nothing below is cleared; the shortlist is input to `compliance_check.py` and
`docs/tos_review.csv`, not a licence to collect.

### The problem that governs this whole category: consent laundering

Most aggregators — Jooble, Careerjet, Adzuna, Jobicy, Himalayas, Remotive — do
not originate postings. They **re-publish** them from employer sites and other
boards.

So an aggregator's permissive API does not establish consent for the underlying
posting. If a posting originates on a source that declines automated use, reading
it through an aggregator that does not repeat the restriction is exactly the move
this study refused to make with Lever: reading the same content through whichever
door happens to have no sign on it.

**This is the decisive consideration for the category, and it should be stated in
Chapter III.** An aggregator is acceptable only where it originates the listing,
or where its terms warrant that it has the right to sub-license. Otherwise the
project's own Lever precedent forbids it.

That mostly leaves boards where employers post *directly*.

### Screen results

| Source | Operator | robots verdict | Screen |
|---|---|---|---|
| **OnlineJobs.ph** | **PH** | target path not disallowed | **shortlist — direct-post board, large PH base** |
| **Mynimo** | **PH** | target path not disallowed | **shortlist — Cebu/Visayas coverage the ATS frame misses** |
| **Bossjob** | **PH** | `Allow:` rules only, no `Disallow`; `/onsite-job` and `/remote-job` explicitly allowed; no Content-Signal | **re-open** — robots is permissive; prior ToS read must be re-verified |
| WorkAbroad.ph | PH | not disallowed | shortlist, but overseas roles — likely out of scope |
| Jora Philippines | SEEK | not disallowed | shortlist; SEEK-owned, so check against JobStreet's terms |
| Kalibrr | PH | not disallowed | **robots permits — the ToS is the binding question**; re-verify |
| JobStreet PH | SEEK | not disallowed | robots permits; ToS prohibit — exclusion stands on ToS |
| Jooble | global | not disallowed | aggregator — laundering problem above |
| The Muse / Arbeitnow / Jobicy / Himalayas | US/DE/global | not disallowed | documented public APIs, but little PH content |
| **RemoteOK** | global | **declares `ai-train=no`** | **EXCLUDE** — same reservation that excluded Lever |
| Adzuna, Remotive, GrabJobs | — | robots.txt itself returns **403** | exclude: a bot filter refusing robots.txt is evidence of intent to block, not permission |
| Careerjet | UK/global | **`Disallow: /job/`, `/jobview/`** on the web host | HTML job pages off-limits; its separate documented API would need its own review against the sibling-host rule |
| bestjobs.ph | PH | TLS certificate fails on both apex and www | cannot establish identity |
| trabaho.com.ph, jobayan.com | PH | DNS does not resolve | likely defunct |

### Two host-naming errors this screen caught in itself

The same class of mistake as the PhilJobNet `www.` error, and worth recording
because it cuts both ways:

- **Bossjob**: `ph.bossjob.com` does not resolve; **`bossjob.ph` returns 200**.
  Recorded as unreachable when it is reachable.
- **Careerjet**: `careerjet.com.ph` fails TLS; `careerjet.com` returns 200.

The screen originally reported every failure as *"no robots.txt — RFC 9309:
unrestricted"*, which would have recorded unreachable hosts as hosts that permit
everything. It now distinguishes 404 (genuinely absent → unrestricted), 401/403
(refused → a bot filter, **not** consent), 5xx (RFC 9309 → disallowed) and
unreachable (policy cannot be established → blocked), and retries with and
without `www.`.

### Where this leads

The highest-value candidates are the **Philippine direct-post boards** —
OnlineJobs.ph, Mynimo, Bossjob, Kalibrr — because they originate their listings
(no laundering problem) and cover the local SMEs, provincial employers and
non-engineering BPO roles that an ATS-only frame structurally misses.

For all four the binding question is the **Terms of Service**, not robots.txt.
Two of them sit on the denylist on a ToS reading that predates this screen and
should be re-verified — and for a *non-commercial academic* use, a written
permission request is the appropriate route regardless of what the ToS says about
automated access generally.

The global remote-jobs APIs (Arbeitnow, Jobicy, Himalayas, The Muse) are cheap to
gate and legitimately open, but carry little Philippine content and would mostly
fail the PH-exclusivity rule. Low priority.

---

## Recommended order

| # | Action | Cost | Expected effect |
|---|---|---|---|
| 1 | Re-seed the frame from PEZA/IBBAP employer lists | 1 day | Largest yield gain; fixes employer concentration; no new consent question |
| 2 | Full gate on **Manatal** and **iCIMS** | half day | Manatal is PH/SEA-focused — highest a-priori relevance |
| 3 | Evaluate **Workday** against a known PH tenant | half day | Potentially the largest blind spot in the corpus |
| 4 | Permission letters: DOLE/PhilJobNet, Lever, Kalibrr, Bossjob | 1 day | Only route to a step change; strengthens Chapter III whatever the answer |
| 5 | Decide and **record** a position on schema.org `JobPosting` | half day | Turns an oversight into a documented judgement |
| 6 | Obtain PSA occupational distribution | 1 day | Converts the representativeness caveat from assertion to measurement |
| 7 | Gate the remaining ATS vendors (JazzHR, Comeet, Pinpoint, Rippling) | 1 day | Incremental |
| 8 | **ToS review + permission letters for the four PH direct-post boards** (OnlineJobs.ph, Mynimo, Bossjob, Kalibrr) | 2 days | **Highest-value new source category** — direct-post, no laundering problem, covers the SMEs and provincial employers the ATS frame misses |
| 9 | Record the consent-laundering position on aggregators in Chapter III | 2 hours | Turns a category refusal into a stated methodological principle |

Items 1–3 are technical and need no one's permission. Item 4 is the only route to
a step change in corpus size, and it requires writing letters, not code.
