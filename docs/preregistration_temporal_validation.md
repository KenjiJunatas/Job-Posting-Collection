# Pre-registration: temporal validation of the body/logreg configuration

**Written 2026-08-26, BEFORE the confirming data exists.** That is the entire
point of the document. Everything below is fixed now, in writing, and must not
be revised after the confirmation set is collected.

---

## 1. Why this document exists

On 2026-08-26 an exploratory grid over 21 leakage-free view × model combinations
found a configuration that substantially outperforms the pre-registered headline:

| Configuration | Accuracy | Majority | MCC |
|---|---|---|---|
| `body+esco` / xgboost (pre-registered headline) | 0.542 | 0.533 | 0.074, CI spans zero |
| **`body` / logreg (best exploratory)** | **0.707** | 0.533 | **0.424, CI excludes zero** |

That is a large effect, and it was predicted in advance by the literature: with
~2,800 features and 45 observations, linear models should beat gradient boosting.
The improvement is systematic rather than a single lucky cell — logistic
regression beat XGBoost on 6 of 7 leakage-free views.

**But it was selected after seeing the results, from 21 candidates.** The
reported confidence interval does not account for that selection. Promoting it
to headline on the strength of the run that discovered it would reintroduce
exactly the optimistic bias this study was rebuilt to eliminate — the same class
of error as the original proposal's circular evaluation, differently dressed.

So it is not promoted. It is pre-registered and tested prospectively.

## 2. What makes this feasible here

Most student projects cannot do prospective validation because their data is a
single frozen scrape. This one can, because `daily_harvest.py` accumulates
postings with a `first_seen_utc` stamp, and `ledger_to_interim.py --as-of`
reconstructs the corpus as it stood on any past date.

That yields a genuine temporal holdout: **train on postings first seen on or
before 2026-08-26; test on postings first seen strictly after.** The test
postings do not exist yet. They cannot have influenced any choice made today.

Temporal validation is strictly stronger than cross-validation. Cross-validation
answers "would this generalise to other postings from the same week?"; temporal
validation answers "does it generalise to vacancies that had not been written
when the model was specified?" — which is the question a labour-market
information system actually faces.

## 3. The frozen specification

Fixed as of 2026-08-26 and not to be altered:

| Element | Value |
|---|---|
| **Primary configuration** | view `body`, model `logreg` |
| Feature space | TF-IDF, word 1–2 grams, `min_df=3`, `max_features=30000`, sublinear tf, English stop words, over the body with the job title **masked** |
| Model | `LogisticRegression(max_iter=2000, C=1.0, class_weight="balanced")` |
| **Secondary (pre-registered comparison)** | view `body_svd` / logreg — same signal at 40 dimensions |
| **Control (must be reported)** | `body+esco` / xgboost — the original headline |
| **Leakage control (must be reported)** | any title-containing view, reported as a negative control only |
| Labels | title-derived, per the existing codebook; unchanged |
| Metrics | accuracy, balanced accuracy, macro F1, MCC |
| Intervals | posting-clustered bootstrap, 2,000 resamples |
| Seed | 20260517 |

**Hyperparameters are fixed and will not be tuned.** If any tuning is introduced
later it must be nested inside the training data only, and disclosed.

## 4. Hypotheses

Stated as directional predictions with explicit falsification conditions.

**H1 (primary).** On postings first seen after 2026-08-26, `body`/logreg achieves
accuracy above the majority-class rate of the test set, with a posting-clustered
95% MCC interval excluding zero.
*Falsified if* the MCC interval includes zero.

**H2.** `body`/logreg outperforms `body+esco`/xgboost on MCC.
*Falsified if* the original headline matches or beats it.

**H3.** Adding ESCO skill features degrades performance — i.e. `body` beats
`body+esco` for the same learner. Motivated by the documented ESCO v1.2.0
coverage gaps (no 251/252 concept for Linux, Docker, Kubernetes, React, firewall
administration; MySQL/PostgreSQL assigned to database occupations).
*Falsified if* `body+esco` ≥ `body` on MCC.

**H4.** `body_svd` (40 components) performs within 0.05 MCC of `body` (~2,800
features), i.e. the signal is low-dimensional.
*Falsified if* the gap exceeds 0.05 MCC.

## 5. Stopping rule

The confirmation set is collected until **either**:

- **at least 40 newly labelled postings** have accumulated (measured turnover
  ~3 new postings/day at ~24% label yield ⇒ roughly 8–10 weeks); **or**
- **2026-12-31**, whichever comes first.

The test set is then evaluated **once**. No interim evaluations. No looking at
test performance before the stopping rule is met — checking early and stopping
on a good result is the same error as selecting from 21 configurations.

Corpus growth may be monitored freely; that is a count, not a result.

## 6. Analysis procedure

```bash
# training corpus, exactly as it stood on the pre-registration date
python src/ledger_to_interim.py --as-of 2026-08-26
python src/build_dataset.py
# -> train split

# full corpus at evaluation time; test = first_seen_utc > 2026-08-26
python src/ledger_to_interim.py --all
python src/build_dataset.py
python src/model_temporal.py       # to be written; evaluates the frozen spec once
```

Employer grouping is retained: any employer appearing in training is excluded
from the test set, so the comparison is not inflated by shared boilerplate. This
will shrink the test set and that is accepted.

## 7. What gets reported either way

**If H1 holds**, the thesis reports a prospectively validated classifier that
beats chance on postings collected after its specification was frozen — a
markedly stronger claim than any cross-validated result, and one that few
undergraduate theses can make.

**If H1 fails**, the thesis reports that an exploratory configuration which
looked strong under cross-validation did not survive temporal validation. That
is a genuine and publishable methodological finding about occupation
classification on small corpora, and it is *more* informative than the original
null result because it identifies over-fitting to a specific week's postings as
the mechanism.

Both outcomes are written up. This document is the evidence that the outcome was
not chosen after the fact.

## 8. Deviations

Any departure from this document must be recorded here, dated, with the reason,
**before** the test set is evaluated.

| Date | Deviation | Reason |
|---|---|---|
| — | none | — |
