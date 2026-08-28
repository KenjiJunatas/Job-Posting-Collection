# Privacy Impact Assessment

**Project.** XGBoost-Based Binary Classification of Philippine IT-BPM Online Job
Postings into ESCO/ISCO ICT Occupational Groups 251 and 252.
Undergraduate thesis, BS Computer Science, Adamson University.

**Assessed.** 2026-08-26, on introduction of automated daily collection.

**Frameworks considered.** RA 10173 (Data Privacy Act of 2012, Philippines) and
its IRR; NPC issuances on research processing; GDPR Arts. 5, 6, 89 and Art. 4 of
EU Directive 2019/790 (text-and-data-mining reservations), which applies because
some sources are EU-operated.

> This is the researcher's own assessment of a student project. It is not legal
> advice and does not replace review by the university's ethics board or a
> qualified data protection officer. It is written to be *checkable*: every
> control below is implemented in code and produces evidence in a log file.

---

## 1. Why automation raises the question now

Until 2026-08-25 collection was a manual, one-off act supervised at every step.
From 2026-08-26 it runs unattended, daily, under Windows Task Scheduler.

That changes the risk profile in three specific ways, and each is answered by a
control rather than by an assurance:

| Change | Risk | Control |
|---|---|---|
| No human sees each run | A source withdraws consent and collection continues regardless | §3 — consent gate re-runs before every harvest and fails closed |
| Data accumulates indefinitely | Storage limitation breached by default | §5 — 180-day snapshot retention, enforced automatically |
| Volume grows | Incidental personal data accumulates unnoticed | §4 — redaction at ingestion, counted and logged every run |

---

## 2. What is processed

**Data collected.** Employer-authored job vacancy records retrieved from two
documented public ATS APIs (Greenhouse, Ashby): job title, location, department,
employment type, posting date, vacancy description, and a public source URL.

**Nature of the data.** These records are *about vacancies and employers*, not
about identifiable individuals. They are published by employers for the express
purpose of public syndication — that is what an ATS public board API is for.

**Empirical check, not assumption.** The redactor scanned all 189 postings
collected on 2026-08-25/26 and found **zero** items of personal data. Every
apparent hit in the first pass was a false positive, and each is now a
regression test in `src/test_privacy.py`:

- 1,762 phantom "contact names" across 260 distinct strings — a case-sensitivity
  defect matching `contact center software`, `contact us to`, `your recruiter`.
- Three 8-digit requisition IDs, repeated 93 times each, matched as landlines.
- 25 links to an employer's own corporate Instagram, matched as personal profiles.

**Finding for Chapter III:** the permitted collection surface is *structurally*
free of personal data. Postings reached through a vendor's public board API are
employer-authored vacancy records; the personal contact details that appear on
some job boards are largely an artefact of scraped HTML pages, which this study
does not use. Consent-based source selection turns out to carry a privacy
dividend that was not its original purpose.

**No data subject is targeted, profiled, or contacted.** No applicant data, no
CVs, no account-gated content, and no attempt to identify any individual is made
at any stage.

---

## 3. Lawfulness and consent (Control 1: fail-closed gate)

Collection is confined to sources that pass `src/compliance_check.py`, which
requires **all** of:

1. `robots.txt` permits the exact path requested, for our declared User-Agent;
2. the endpoint is a documented public API intended for third-party consumption;
3. no authentication is required (no access control is circumvented);
4. the operator's Terms of Service do not prohibit automated access — human
   adjudicated in `docs/tos_review.csv`, never guessed;
5. no `Content-Signal` reservation declines `ai-train`, read across **every**
   host the vendor serves the same content from.

Of 13 candidate sources, 2 are admitted and 11 excluded. Lever is excluded
despite supplying ~2/3 of the pilot corpus, because `jobs.lever.co` declares
`ai-train=no` — an express reservation under Art. 4 of EU 2019/790. Reading the
same postings through `api.lever.co`, which does not repeat the reservation,
would defeat the operator's plainly stated intent and is not done.

**The gate re-runs at the start of every daily harvest.** A source cleared
yesterday and refusing today is dropped that morning, with the reason recorded.
If no source clears, the run aborts having contacted nothing. This is the single
most important property of the automation: consent is re-verified, not
remembered.

**Where personal data were hypothetically processed**, the basis would be
legitimate interests in scientific research (RA 10173 §12(f); GDPR Art. 6(1)(f)
with Art. 89 safeguards), with data minimisation applied as the primary
safeguard. In practice §2 shows the question does not arise: the minimisation
control removes such data before storage.

---

## 4. Data minimisation (Control 2: redaction at ingestion)

`src/privacy.py` runs on every record **before it reaches disk**. It draws a
deliberate distinction rather than scrubbing indiscriminately:

**Retained — corporate, not personal.** Role-based mailboxes (`careers@`,
`recruiting@`, `hr@`, `privacy@`) identify a function, not a person, and are
published by the employer to be contacted. An employer's own social handle is
treated the same way, matched against the board token and company name.

**Removed — person-identifying.** `firstname.lastname@` mailboxes, mobile and
landline numbers, LinkedIn `/in/` profiles, third-party social handles, and
named individuals offered as the vacancy contact.

Philippine name forms are handled explicitly: surname particles (*Dela Cruz*,
*De los Santos*, *Del Rosario*), honorifics (*Engr.*, *Atty.*), and generational
suffixes. A pattern that redacted `Juan Dela` and left `Cruz` standing would be
worse than none — it would look handled and would not be.

**Over-redaction is treated as a defect, not as caution.** Redacting
`contact center` from a Philippine IT-BPM corpus would corrupt the study's
subject matter. `src/test_privacy.py` asserts in both directions — 37 cases,
with the *keep* cases deliberately outnumbering the *redact* cases — and runs
as a regression suite because the redactor operates unattended.

Every run logs redaction **counts, never values**, to
`logs/daily/harvest_YYYY-MM-DD.json`.

---

## 5. Storage limitation (Control 3: automatic retention)

| Store | Contents | Retention |
|---|---|---|
| `data/raw/snapshots/YYYY-MM-DD/` | Verbatim API responses, unredacted | **180 days**, then deleted automatically |
| `data/raw/postings_ledger.csv` | Redacted, minimised, cumulative | Life of the study |
| `data/processed/dataset.csv` | Analysis corpus | Life of the study |
| `logs/daily/` | Run records, counts only | Life of the study |

Verbatim snapshots exist because provenance requires them — a reader must be
able to verify the corpus reflects what the host actually returned. Provenance
does not require keeping them forever. Deletion is enforced in code
(`enforce_retention`) on every run, not left to the operator.

---

## 6. Proportionality of load on the source

One request per board per day, per-host rate limiting, a declared and
identifying User-Agent, and a resumable attempt log so known-404 employer tokens
are never re-requested. 36 boards/day is a negligible load on an API built for
public syndication.

The `--reprocess` mode reprocesses stored snapshots without contacting any host,
so correcting a parsing or privacy rule — as was done twice on 2026-08-26 —
costs the operators nothing.

---

## 7. Rights, and how to act on a request

No personal data is held (§2), so subject-rights requests are unlikely to arise.
Should an individual identify themselves in the corpus:

1. Locate the row in `postings_ledger.csv` (searchable by employer and title).
2. Delete the row and the corresponding entries in any dated snapshot.
3. Re-run `ledger_to_interim.py`, `build_dataset.py`, `model.py` to regenerate
   the analysis without it. The pipeline is fully reproducible from the ledger,
   so erasure propagates completely and verifiably.
4. Record the action in `logs/daily/`.

Should an **operator** object to collection, the correct response is to add the
source to the denylist in `compliance_check.py` and delete data already
retrieved from it — the procedure already followed for Lever.

---

## 8. Residual risks

| Risk | Assessment |
|---|---|
| Redactor misses a novel personal-data form | Low impact, non-zero likelihood. Mitigated by regression tests and per-run counts; new forms should be added to `test_privacy.py` as found. |
| A vendor changes its terms between daily runs | Mitigated: the gate re-runs before every harvest. Window of exposure is at most one day. |
| Unredacted snapshots persist for 180 days | Accepted, and bounded. Provenance requires them; retention is enforced in code. |
| Cumulative corpus enables employer-level inference | Accepted. Employer-level analysis is the study's declared purpose, and employers are not data subjects. |
| Scheduled task runs while researcher is unaware of a policy change | Mitigated by the fail-closed gate; `logs/daily/harvest.log` is the review surface. |

---

## 9. Review

Reassess if any of the following occurs: a new source is added; the redactor's
rules change; retention changes; the research question changes such that
personal data becomes relevant; or six months elapse.

**Next scheduled review: 2027-02-26.**
