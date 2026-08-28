# Philippine IT-BPM Job Postings → ESCO/ISCO 251 vs 252

Undergraduate thesis project, BS Computer Science, Adamson University.

Classifies Philippine IT-BPM online job postings into ISCO-08 unit groups
**251** (Software and Applications Developers and Analysts) and **252**
(Database and Network Professionals), using ESCO-derived features and XGBoost.

The deliverable is
`XGBoost-Based Binary Classification ... (Revised).docx` — Chapters I–V,
references, and six appendices. Every number in it is injected from the result
files at build time; none is typed by hand.

---

## Two things that make this build different from the original proposal

**1. Consent decides the dataset, not feasibility.** Every candidate source
passes through `src/compliance_check.py` before it is contacted. The gate checks
robots.txt for the exact path requested, whether a documented public API exists,
whether authentication is required, the operator's terms of service, and any
`Content-Signal` declaration — read across *all* of a vendor's hosts, not just
the one being queried.

Of 14 candidate sources, **2 were admitted** (Greenhouse, Ashby), 6 blocked and
6 excluded by operator policy. The most
consequential exclusion was Lever, which supplied ~2/3 of the pilot corpus: its
public board host declares `ai-train=no`, an express reservation of rights under
Art. 4 of EU Directive 2019/790. This study trains a classifier, so Lever was
dropped and the data already retrieved from it was deleted.

**The same rule now applies to employers, not only to ATS vendors.** A
2026-08-26 audit found that `www.payoneer.com` declares the identical
`ai-train=no` reservation while 5 of its postings were being read through
Greenhouse's API — the Lever situation one level down, and a violation of this
study's own stated principle. Those postings and 4 more from a host whose policy
could not be established were purged, and `src/employer_consent.py` now enforces
the check at ingestion. The corpus fell from 45 to **44** labelled postings as a
result. See `docs/compliance_audit_2026-08-26.md`.

**2. The evaluation is not circular.** The original design labelled each posting
from its job title, then fed the job title to the classifier — making the target
a deterministic function of an input. Here the labels are title-derived and the
model sees only the body text with the title masked out. The contaminated
configuration is still run, as a **negative control**, and the inflation is
measured.

See `docs/methodology_review.md` for all ten defects found in the original
proposal and what was done about each.

---

## Headline results

*Regenerated 2026-08-28 from the result files. Every figure below is the
posting-clustered one.*

| | |
|---|---|
| Cumulative ledger | 186 postings, 32 employers (154 unique after dedup) |
| Labelled corpus | 47 postings, 22 employers, 23×251 / 24×252 |
| Majority-class rate | 0.511 |
| Headline (body+ESCO / XGBoost, title masked) | acc 0.617 [0.519, 0.715], MCC 0.234 [+0.032, +0.431] |
| Best leakage-free cell (body / logreg) | acc 0.698 [0.583, 0.804], MCC 0.405 [+0.174, +0.606] |
| Leakage control (title / linSVM) | acc 0.796, MCC 0.598 |
| Corpus needed for 0.70 accuracy (80% power) | ~104 postings |

**The pre-registered headline's MCC interval now excludes zero for the first
time** — but only just, and by two postings. The accuracy interval floor
(0.519) barely clears the 0.511 majority rate, so accuracy on its own still
cannot be claimed. Treat this as a signal that has begun to appear, not as an
established result.

The leakage control was re-read on 2026-08-28. Under XGBoost the title-view
inflation has collapsed to +0.009 accuracy / +0.042 MCC — because the masked
model improved, not because the title stopped leaking. Under linSVM the title
view still scores 0.796 / MCC 0.598 against body/logreg's 0.698 / 0.405, so
leakage is undiminished in the linear family. Title-containing views remain a
negative control and must never be reported as performance.

An exploratory grid over leakage-free configurations shows this is partly a
**model-specification** problem, not only a sample-size one. At the same n=47,
`body`/logreg reaches accuracy 0.698, MCC 0.405 with an interval excluding zero.
Linear models beat XGBoost on most views (textbook p≫n: ~30,000 TF-IDF features
for 47 observations), and the ESCO skill features hurt every model family —
body/logreg MCC 0.405 → body+esco/logreg 0.054; body/xgboost 0.251 →
body+esco/xgboost 0.234. The pre-registered headline is the one configuration
that takes both losing choices, and Chapter V says so plainly.

That configuration is **not** promoted to headline: it was selected from 31
candidates after seeing results. It is frozen in
`docs/preregistration_temporal_validation.md` (as `body`/logreg) and will be
tested on postings that do not yet exist. Note also that all confidence
intervals were found to be ~1.9× too narrow before 2026-08-26 (predictions were
resampled instead of postings); this is fixed throughout, including in E6 as of
2026-08-28, and the conclusions survive the correction.

Note on the learning curve: at n=47 it runs 0.600 (n=19), 0.579 (n=28), 0.689
(n=38), 0.694 (n=47), with the standard deviation collapsing 0.123 → 0.035. It
is now rising from n=28 rather than flat — this supersedes the earlier "flat
and noisy" reading. It is still four points on 47 postings and should be shown
with its error bars, not quoted as a trend. The power analysis carries the
sample-size argument on its own. See `docs/model_improvement_plan.md`.

**The three-class task (E6, n=124) does not work, and this is now certain.**
The interval bug that inflated its precision was fixed on 2026-08-28
(`model_3class.py` now resamples postings, not predictions); intervals widened
by a mean factor of 1.96 and **every** MCC interval in
`results/e6_3class_summary.csv` now straddles zero. Best cell esco/xgboost:
accuracy 0.569 against a 0.621 majority rate — below the trivial baseline —
balanced accuracy 0.388, MCC 0.098 [−0.026, +0.226]. The earlier claim that E6
"carries signal" is retracted. What E6 does yield is the error decomposition:
ICT read as out-of-scope 172, out-of-scope read as ICT 74, 251↔252 confusion
only 21 (8.9% of ICT postings). **Scope detection, not the 251/252 distinction,
is the bottleneck** — the most useful negative result in the study.

Read `docs/metrics_guide.md` (Appendix F) before interpreting any of these.

---

## Reproducing

```bash
pip install pandas numpy scikit-learn xgboost matplotlib python-docx scipy lxml

python src/compliance_check.py      # consent gate  -> docs/source_compliance_log.csv
python esco_build.py                # ESCO occupations, gazetteer, skill profiles
python src/esco_skills_expand.py    # skill lexicon with alternative labels
python src/discover_boards.py       # find employer boards with PH vacancies
python src/collect.py               # retrieve postings + verbatim snapshots
python src/build_dataset.py         # dedup, screen, label, agreement
python src/model.py                 # experiments E1–E5 + leakage-free grid
python src/model_3class.py          # E6: 251 / 252 / out-of-scope
python src/figures.py               # figures from result files
python src/build_docs.py            # codebook, data dictionary, reproducibility
python src/build_metrics_note.py    # metrics guide
python src/build_thesis.py          # assemble the .docx

python src/test_location_rule.py    # 51 regression cases for PH-exclusivity
python src/test_privacy.py          # 37 regression cases for the redactor
python src/test_adjudication_merge.py  # 6 cases: human coding survives a rebuild
python src/verify_provenance.py --online   # proves the corpus is real (see below)
python src/compliance_check.py      # vendor consent gate
python src/employer_consent.py      # EMPLOYER consent gate (--purge to enforce)
```

Steps 4–5 hit the network. Everything downstream runs from
`data/raw/snapshots/`, so the analysis can be re-run without contacting any host
again.

---

## Layout

```
src/                 pipeline, one stage per file
  compliance_check.py    consent gate — run first, gates everything
  discover_boards.py     sampling frame + PH-location rule
  collect.py             retrieval; writes verbatim API snapshots
  label.py               two information-disjoint labellers
  features.py            three separable feature views
  model.py               E1–E5, baselines, bootstrap CIs, power
  thesis_text.py         prose, with {placeholders} for measured values
  build_thesis.py        assembles the .docx; fails loudly on unfilled values

  daily_harvest.py       unattended daily collection; re-runs the consent gate
                         before every harvest and fails closed
  privacy.py             redaction at ingestion; keeps corporate contact points,
                         removes person-identifying ones
  ledger_to_interim.py   selects a slice of the cumulative ledger for analysis
  model_3class.py        E6: the three-class task, with error decomposition
  test_privacy.py        37 regression cases for the redactor
  verify_provenance.py   full-corpus audit: every analysed posting traces to
                         verbatim raw bytes that still match the origin server
  employer_consent.py    checks the EMPLOYER's own host for a Content-Signal
                         reservation, not just the ATS vendor's; enforced at
                         ingestion by daily_harvest.py
  audit_ph_sources.py    consent screen over 26 PH data avenues (ATS, PH boards,
                         government/open data); reads only robots.txt
  survey_job_boards.py   consent screen over 20 job boards and aggregators

run_daily.ps1        scheduler entry point
setup_schedule.ps1   register / status / run-now / remove the scheduled task

data/raw/snapshots/YYYY-MM-DD/   dated verbatim API responses (180-day retention)
data/raw/postings_ledger.csv     cumulative corpus, one row per posting ever seen
data/processed/      dataset.csv, attrition.json
esco_ref/            pinned ESCO v1.2.0 artefacts + manifests
results/             e1–e5 outputs, best_config.json
figures/             generated PNGs
logs/daily/          per-run audit records + append-only trail
docs/                compliance log, codebook, data dictionary, metrics guide,
                     methodology review, adjudication worksheet,
                     privacy_impact_assessment.md, model_improvement_plan.md
```

---

## Known limitations

- **n = 47.** A direct consequence of the consent policy. Not enough to support
  the classification claims; the power analysis quantifies the shortfall. Daily
  collection is now automated and accumulating (see below).
- **Convenience frame.** ATS-published boards over-represent multinationals and
  offshore delivery centres, under-represent local SMEs and government. No
  representativeness claim is made. Employer concentration is acute: 5 employers
  hold 51% of the labelled corpus and 13 contribute one posting each.
- **The source search is not exhaustive.** 46 sources were screened on
  2026-08-26 (`docs/ph_data_sources_exhaustive.md`). 17 remain shortlisted and
  none is cleared — each needs a documented public API, a no-auth confirmation
  and a ToS read. Workday, dominant among large PH BPO employers, cannot be
  screened without a tenant and is the largest blind spot. PESO/LGU listings and
  university career services were not covered at all.
- **Distant supervision.** Labels come from the ESCO gazetteer, not human
  coders. `docs/adjudication_worksheet.csv` holds the disagreements awaiting
  human adjudication — the first recommendation in Chapter V.
- **ESCO coverage gaps.** Re-tested against **v1.2.1** on 2026-08-26 with
  `src/esco_version_diff.py`, which corrected two claims that were wrong as
  originally stated:
  - **No 251/252 concept for Docker, Kubernetes or React** — confirmed absent in
    both v1.2.0 and v1.2.1.
  - **MySQL/PostgreSQL lean to 252** (log-odds −1.95, unchanged between
    versions) — confirmed; this pushes backend developers toward 252.
  - **Linux and firewall administration were NOT absent.** v1.2.0 already held
    Linux forms (`kali linux`, `db.linux`) and 14 firewall forms including
    `define firewall rules`. The original claim overstated the gap. What is
    defensible is narrower: ESCO covers *specific products* rather than general
    Linux systems administration, and every matching form leans 252.

  This still replicates Chiarello et al. (2021) on Philippine data, and now does
  so against the **current** release rather than a superseded one.

## Daily collection (automated since 2026-08-26)

The permitted board population is small and cannot ethically be widened much.
What grows the corpus is *time*: vacancies turn over, so the union across days
far exceeds any single day. Measured rate: **3 new postings/day, 1 revision/day.**

```powershell
.\setup_schedule.ps1              # register: daily 07:00, Windows Task Scheduler
.\setup_schedule.ps1 -Status      # next run, last result, recent log
.\setup_schedule.ps1 -RunNow      # trigger one run
.\setup_schedule.ps1 -Remove      # unregister (data untouched)
```

Every run **re-verifies consent before contacting any host** and aborts rather
than collect from a source that has withdrawn it. Postings are upserted into
`data/raw/postings_ledger.csv` — cumulative, never overwritten — with
`first_seen_utc`, `last_seen_utc`, `times_seen`, a content hash, and
`duplicate_of` marking content-identical requisitions.

To fold accumulated postings into the analysis:

```bash
python src/ledger_to_interim.py    # --all (default) | --open | --as-of YYYY-MM-DD
python src/build_dataset.py
python src/model.py
```

That fold is deliberately manual: which slice of a longitudinal corpus to
analyse is a research decision, not plumbing. The lag it creates is made loud
instead of automated away. `ledger_to_interim.py` records each cut in
`data/interim/selection.json`; every morning's `logs/daily/harvest_*.json`
carries a `pipeline_lag` block; and `build_dataset.py`, `model.py` and
`model_3class.py` refuse to run against a corpus older than the ledger. Pass
`--allow-stale` to work on an earlier state on purpose, and run
`python src/freshness.py` to see the current lag.

`python src/daily_harvest.py --reprocess YYYY-MM-DD` rebuilds the ledger from
stored snapshots without contacting any host — use it after changing a parsing
or privacy rule.

See `docs/applied_changes_2026-08-26.md` for what was implemented from the
literature review and which recommendations the tests **refuted**,
`docs/preregistration_temporal_validation.md` for the frozen specification
awaiting prospective test,
`docs/privacy_impact_assessment.md` for the data-protection assessment,
`docs/model_improvement_plan.md` for the prioritised plan to make the model work,
and `docs/literature_review_applied.md` for what the comparable literature says
and what this project should take from it — including why the 0.70 power target
is the wrong one and why the 3-class reframing is now the recommended route.

---

## Next steps, in priority order

1. Complete the human adjudication in `docs/adjudication_worksheet.csv` with two
   coders and report inter-coder kappa. Coding entered there is carried across
   rebuilds; a row the labellers later come to agree on keeps its human label in
   `docs/adjudication_retired.csv` rather than being dropped.
2. Re-run the pipeline weekly for six months — the permitted board population is
   small but its postings turn over, so the corpus grows without contacting a
   single new source.
3. Write to Lever and to the Philippine job boards requesting academic-use
   permission. Highest-yield single action available.
4. Approach PhilJobNet through the university to DOLE. It is the ideal source
   for this question and should be requested, not scraped.
