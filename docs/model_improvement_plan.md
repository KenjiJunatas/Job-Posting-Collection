# Making the model work — prioritised improvement plan

Status as of 2026-08-26, after the first cumulative harvest.

| | |
|---|---|
| Ledger (all postings ever observed) | 189, 34 employers, 2 days |
| Labelled corpus | 45, 22 employers, 24×251 / 21×252 |
| Majority-class rate | 0.533 |
| Headline (body+ESCO, title masked) | acc **0.542** [0.476, 0.604], MCC **0.075** [−0.057, 0.203] |
| Measured turnover | **3 new postings/day**, 1 revision/day |

The model does not beat chance. Every item below is aimed at changing that, in
the order that the evidence says will actually move the number.

---

## Read this first: what is actually wrong

Two problems are usually confused, and they need different fixes.

**Problem 1 — there is not enough data.** n=45 against a 0.533 majority rate.
The power analysis says 133 labelled postings are needed to demonstrate 0.70
accuracy at 80% power. Nothing in §B or §C rescues a model at n=45.

**Problem 2 — the model is mis-specified for the data there is.** The headline
configuration builds up to ~30,000 TF-IDF features from 45 observations, and
fits 400 gradient-boosted trees of depth 4 to them. That is roughly 650
features per observation. Linear models already beat XGBoost on the same folds,
which is the expected result in that regime and is currently reported as an
aside rather than as a finding.

Problem 1 is the binding constraint and §A is the highest-value work. But §B
costs a day and is worth doing *now*, because the corpus will take months to
grow and there is no reason to spend that time fitting the wrong model.

### A correction to carry into Chapter V

The README and thesis narrative state that *"the learning curve is still rising
at n=45"*, supporting the claim that the limitation is quantity rather than
approach. The current run does not support it:

| n | mean accuracy | sd |
|---|---|---|
| 18 | 0.600 | 0.102 |
| 27 | 0.622 | 0.068 |
| 36 | 0.639 | 0.077 |
| 45 | **0.573** | 0.038 |

The curve rises to n=36 and then falls. The dip sits well inside the standard
deviations, so the honest reading is that **the learning curve is flat and
noisy, not rising** — it carries no evidence either way at this sample size.

This does not overturn the "quantity, not method" conclusion: that conclusion
rests on the power analysis, which is independent of the curve. But the curve
must stop being cited as evidence for it, or an examiner who reads the table
will find the claim contradicted by the study's own figure.

---

## §A — Corpus size (the binding constraint)

### A1. Daily accumulation — **done, now automated**
The permitted board population is small (~36 boards) and cannot ethically be
widened by much. What grows the corpus is time: vacancies turn over, so the
union across days is far larger than any single day.

Now measured rather than assumed: **3 new postings/day** across the permitted
boards, with 1 content revision. Retained postings do not vanish when a vacancy
closes; they are marked `status=closed` and stay in the ledger.

Naive projection from the observed rate, against the 133 needed:

| Horizon | New postings | Labelled (at the observed ~24% label yield) | Total labelled |
|---|---|---|---|
| 1 month | ~90 | ~22 | ~67 |
| 3 months | ~270 | ~65 | ~110 |
| **6 months** | **~540** | **~130** | **~175** |

Treat this as an upper bound. It assumes the daily rate holds, that new postings
are as label-yielding as current ones, and that hiring does not seasonally
contract. Re-derive it monthly from the ledger rather than trusting this table —
`first_seen_utc` makes the real curve computable at any time.

**The single most important consequence: start the clock now.** Six months of
accumulation is the critical path for the whole thesis, and every day not
collecting is a day added to the end.

### A2. Human adjudication — the fastest available gain
Of 50 in-scope postings, only **10** had both labellers commit. 35 were
title-only, 1 body-only, 3 neither. Cohen's κ = 0.783 rests on those 10.

Two distinct actions, often conflated:

- **Adjudicate the disagreement** (1 case, in `docs/adjudication_worksheet.csv`
  — the Delinea SRE posting, title says 251, body skills say 252). One row. Do
  it today.
- **Double-code a random 30–40 postings** to produce a defensible reliability
  estimate. κ on n=10 is not a reliability statistic anyone should report as one;
  its confidence interval is enormous. This is a Chapter III methods fix, not
  just a data fix.

### A3. Write to Lever — highest-yield single action
Lever supplied **297 of 412** pilot postings (~2/3) and is excluded because
`jobs.lever.co` declares `ai-train=no`. That is a reservation of rights, not a
technical barrier, and **a reservation can be waived by the rights-holder.**

Ask Lever, in writing, for permission for non-commercial academic use, through
the university and naming the thesis. A yes roughly triples the corpus at a
stroke and ends the sample-size problem outright. A no costs a letter and
becomes a documented, citable exclusion — which strengthens Chapter III either
way. Do not proceed on silence; only an explicit grant changes the disposition.

Same letter, separately, to **PhilJobNet via DOLE** through the university.
PhilJobNet is on subject-matter grounds the ideal source: exclusively
Philippine, officially operated. It is excluded for two fixable reasons (no
public API, TLS hostname does not validate) — both of which an institutional
request can address in a way that scraping never should.

### A4. Widen the sampling frame — real but diminishing
2,622 employer tokens have been tried; 692 resolved live; 36 advertise PH
vacancies (**1.4% yield**). Another 500 well-chosen tokens might add ~7 boards.
Worth doing once, as a batch, but it is not the answer — and note that each new
token is a request to a host, so the frame should be extended deliberately and
in bulk, not continuously.

---

## §B — Model specification (do this now; it is cheap)

### B1. Stop building 30,000 features from 45 observations
`features.py` builds word 1–2-grams (`min_df=2`), char_wb 3–5-grams
(`min_df=2`), and body 1–2-grams (`min_df=3, max_features=30000`). At n=45 this
is a pathological p≫n regime, and the char n-grams are the worst offender —
tens of thousands of dimensions carrying almost no occupational signal.

Recommended, in order of preference:

1. **Make the ESCO-skill view the primary feature space.** It has dozens of
   features, not thousands, every one of which is interpretable and defensible
   in Chapter IV as an occupational skill concept. This is the view whose
   dimensionality actually matches the sample size.
2. **Reduce the text view** with `TruncatedSVD` to 20–40 components before it
   reaches any classifier.
3. **Drop the char_wb n-grams** from the headline configuration. Keep them as a
   reported ablation so the decision is evidenced rather than assumed.

### B2. Report the linear model as primary
Linear models already beat XGBoost on the same folds. At 650 features per
observation that is not an anomaly to be explained away — it is the textbook
result, and reporting the weaker model as the headline invites the examiner's
obvious question.

Make **L2-regularised logistic regression the primary specification** and
XGBoost the comparison, with one sentence of justification: gradient boosting
needs many more observations than features to find interactions, and this corpus
inverts that ratio. `make_models()` already builds both, so this is a reporting
change plus a `best_config` key, not new modelling.

Also raise the regularisation. `LogisticRegression(C=1.0)` is weak for p≫n; try
C ∈ {0.01, 0.1, 1.0} — but see B3 before tuning anything.

### B3. If you tune, you must nest the tuning
Hyperparameters are currently **fixed** (`C=1.0`, `n_estimators=400`,
`max_depth=4`). That is a defensible choice and it keeps the current estimates
honest — there is no selection bias in them today.

The moment any hyperparameter is chosen by looking at CV scores, the reported
metric becomes optimistically biased and must be produced by **nested CV**, with
the inner loop inside the existing `StratifiedGroupKFold(employer)` so employer
leakage cannot re-enter through the tuning loop. At n=45 the inner folds will be
tiny and unstable, which is itself an argument for keeping hyperparameters fixed
and saying so explicitly in Chapter III.

### B4. Keep the employer-grouped splitter
`StratifiedGroupKFold` on employer is correct and non-obvious — several postings
share an employer and boilerplate, and a plain KFold would leak that template
across the split. Keep it, and state in Chapter III why it is there. It is
probably the single best methodological decision already in the code.

---

## §C — Labels

### C1. κ = 0.783 on n=10 is not a reliability estimate
See A2. Report it with its n stated in the same sentence, or replace it.

### C2. Add a third class instead of discarding 73 postings
The out-of-scope screen currently **discards 73 postings** — sales & marketing
(34), finance/HR/admin (16), clerical (11), ICT management (7), ICT technicians
(4). They are screened by an existing, documented rule, which means they are
already labelled data being thrown away.

Reframing the task as **3-class (251 / 252 / out-of-scope)** would:
- raise n from 45 to ~118 immediately, today, with no new collection;
- give a model that very likely **does** beat chance, because 251-vs-252 is a
  genuinely subtle distinction while ICT-vs-sales is not;
- let Chapter IV report a working classifier alongside the honest negative
  result on the hard binary task.

This is the strongest single option available before any new data arrives. It
changes the research question, so it is the supervisor's call — but a thesis
that reports "the coarse task works, the fine-grained task is under-powered"
is a substantially better thesis than one reporting only the second half.

### C3. The circularity is the deeper problem
Labels are title-derived and the model is scored on body text with the title
masked, which is the right control. But distant supervision means the ceiling is
the gazetteer's own accuracy, not the truth. **Only human labels break this.**
The negative control (title included: +0.129 accuracy, +0.272 MCC) measures the
contamination and must stay in the thesis as a control, never as a result.

---

## §D — Features and ESCO coverage

### D1. Document and patch the ESCO v1.2.0 gaps
ESCO has no 251/252 skill concept for **Linux, Docker, Kubernetes, React, or
firewall administration**, and assigns **MySQL/PostgreSQL to database
occupations** — which actively pushes backend developers toward 252 and is
almost certainly injecting label noise into the hardest cases.

Build a small, curated supplement mapping these to 251/252, keep it in a
separate file from the pinned ESCO artefacts, and report results **both with and
without** it. Presented that way it is a documented, reproducible extension
rather than a thumb on the scale — and it replicates Chiarello et al. (2021) on
Philippine data, which is a contribution in its own right.

### D2. Consider dense embeddings (only after §B)
A sentence-embedding model would turn each posting into ~384 dense dimensions
instead of 30,000 sparse ones — a far better match for n=45. Use it as a frozen
feature extractor only; the classifier still trains on your data.

Two caveats. First, do §B1 before this: SVD on ESCO features may get most of the
benefit with a fraction of the complexity and none of the dependency. Second,
check the embedding model's own licence for research use, and record it in
`source_compliance_log.csv` alongside the data sources — the project's consent
standard should apply to models as well as to corpora.

---

## Revised by the literature review (2026-08-26)

`docs/literature_review_applied.md` revises this plan in several places. The two
that change the strategy:

**The 0.70 power target is the wrong target, and the right one is out of reach.**
A comparable study hand-labelled 8,511 job ads and reached only 44–61% accuracy
at ISCO Level 4 — the granularity of 251 vs 252. Expert *human* coders agree at
only κ 0.40–0.56 at that level. So 0.70 is likely unreachable; but a realistic
0.62–0.65 target needs n = 276–506, and six months of daily collection yields
~175. **Daily collection alone cannot rescue the binary task.**

**The 3-class reframing (§C2) is now the recommended primary route**, not one
option among several. It needs n=98 for 0.80 accuracy and **118 postings are
already collected**. See literature review §1.3 for the arithmetic.

Other revisions: promote embeddings from §D2 into §B (the system that beat human
coders used XGBoost + sentence embeddings — this project's algorithm with a
different feature space); expect κ ≈ 0.40–0.56 rather than defending 0.783; feed
short spans rather than whole descriptions; use ESCO descriptions as augmentation
but never as substitute; do not build a hierarchical classifier; do not attempt
self-training until the base model beats the majority rate.

---

## Suggested order of work

| # | Action | Cost | Effect |
|---|---|---|---|
| 1 | Let the daily harvest run | zero, automated | +3/day; the critical path |
| 2 | Soften the learning-curve claim (§A intro) | 20 min | removes a self-contradiction |
| 3 | Adjudicate the 1 disagreement | 20 min | closes the open worksheet |
| 4 | **Decide on 3-class reframing (C2) with supervisor** | 1 meeting | **n: 45 → ~118 today; the only adequately-powered result available now** |
| 5 | Linear model primary + SVD/ESCO-only (B1, B2) | 1 day | fixes p≫n mis-specification |
| 6 | **Write to Lever and DOLE (A3)** | 1 day | **the only route by which the binary task can succeed as specified** |
| 7 | Double-code 30–40 postings (A2) | 2–3 days, 2 coders | defensible κ |
| 8 | ESCO supplement (D1) | 2 days | less label noise |
| 9 | Re-run power analysis monthly from the ledger | scripted | tracks actual progress |

Items 1–4 are the ones that change the thesis. Items 5–8 make it defensible.

---

## What must not change

- **The consent gate stays fail-closed.** It re-runs before every harvest, and a
  source that withdraws consent is dropped that morning without collection.
- **The leakage control stays a control.** Title-containing views are never
  reported as performance.
- **The negative result gets reported.** If the corpus reaches n=133 and the
  model still does not beat chance, that is the finding. A study that reports a
  null result honestly, having quantified its own power, is worth more than one
  that finds a signal by loosening its evaluation until one appears.
