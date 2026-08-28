# Applied changes and what they showed — 2026-08-26

Implementation of the recommendations in `docs/literature_review_applied.md`.
Three of them were tested and **two were refuted by the test.** Those two are
reported first, because a recommendation that fails its own check is the most
useful thing in this document.

---

## 1. Refuted: span extraction does not help — the gain was injected

**Recommendation.** Rolland et al. (2023) find longer job descriptions *decrease*
coding reliability; ESCOXLM-R performs better on short spans. So feed only
occupation-relevant sentences rather than whole bodies.

**Implemented** as a `spans` view in `features.py`, keeping sentences that
contain an ESCO skill form or a requirement cue. First result looked like a clean
confirmation: **MCC 0.518** against 0.427 for the unextracted body.

**It was not a confirmation.** The cue list contained the verbs `develop*`,
`design*`, `maintain*`, `administer*`, `configure*`, `implement*`,
`troubleshoot*`, `deploy*` — which are precisely the terms distinguishing
software development from infrastructure administration, i.e. the 251/252
boundary itself. Ablating the list:

| Span variant | MCC |
|---|---|
| Full body, no extraction | **0.427** |
| Spans: ESCO-skill sentences only | 0.288 |
| Spans: structural cues only | 0.242 |
| Spans: structural cues + ESCO skills | 0.184 |
| Spans: first list, **including the verbs** | 0.518 |

Every neutral variant is **worse** than no extraction at all. The entire apparent
gain came from a hand-built discriminative lexicon — a rule-based classifier
smuggled into preprocessing. Reporting it as "span extraction improves
performance" would have been false.

**Resolution.** The verbs are removed; the cue list is structural only. The view
is kept and reported as a **failed replication**: two independent papers predict
that shorter occupation-relevant text helps, and on this corpus it does not.

**Lesson for the thesis.** This is worth a paragraph in Chapter V. A preprocessing
step that encodes the researcher's own knowledge of the target boundary is a
leakage-adjacent failure that no cross-validation will catch, because the
information never crosses the train/test split — it is baked into the feature
extractor. The only defence is ablation against a neutral baseline.

---

## 2. Refuted: the 3-class reframing does not beat its baseline

**Recommendation.** Reframe as 251 / 252 / out-of-scope, using the 81 postings
the out-of-scope screen discards. Power analysis said n=98 suffices for 0.80
accuracy against a 0.643 majority, and 126 rows were available. The literature
predicted coarse-level classification runs ~77% versus 44–61% at unit-group
level.

**Implemented** as `dataset_3class.csv` (build_dataset.py) and `src/model_3class.py`,
with identical discipline to E1: title masked, employer-grouped CV, fixed
hyperparameters.

**Result: it does not beat the majority baseline.**

| | Accuracy | Majority | Balanced acc | MCC |
|---|---|---|---|---|
| Best 3-class (`body+esco`/logreg) | 0.632 | **0.643** | 0.480 | 0.261 |
| Best 3-class by accuracy (`body`/linsvm) | 0.652 | **0.643** | 0.360 | 0.133 |

No configuration's accuracy interval clears the majority rate. My predicted 0.80
was wrong by a wide margin.

**But it is not a pure null.** Every configuration's MCC interval excludes zero,
and balanced accuracy reaches 0.480 against a 0.333 chance level — the model
learns real structure; it simply cannot beat a classifier that always says
"out-of-scope" when 64% of rows are out-of-scope.

**Why the prediction failed — and this is the interesting part.** The error
decomposition inverts the assumption behind the recommendation:

| Error type | Count |
|---|---|
| ICT posting misread as out-of-scope | 114 |
| Out-of-scope misread as ICT | 79 |
| **251 ↔ 252 confusion (assumed to be the hard part)** | **39** (17.3% of ICT postings) |

The ICT/non-ICT boundary is **harder** on this data than the 251/252 boundary —
the reverse of what the literature-based reasoning assumed. The explanation is
specific to this corpus: out-of-scope labels come from a **title-based** screen,
while the model reads the **masked body**. A sales role at a software company has
a body full of software-company language. The coarse distinction lives in the
title, which the leakage discipline forbids the model from seeing.

**Lesson.** Borrowing a result from the literature ("coarse tasks are easier")
without checking that the *label-generating process* transfers is unsound. Here
it did not.

**Keep it.** `model_3class.py` stays, reported as E6, with the error
decomposition. It is a well-motivated experiment with a clear negative outcome
and a mechanism, which is a legitimate contribution.

---

## 3. Confirmed, and it is the substantial finding: the model was mis-specified

**Recommendation.** With ~2,800 features and 45 observations, prefer regularised
linear models over 400 gradient-boosted trees.

**Result — this one holds, and the effect is large:**

All intervals below are **posting-clustered** (the corrected bootstrap of §4.1),
not the optimistic prediction-level ones.

**UPDATED after the employer-consent purge (n=45 → 44).** These are the figures
that stand; the n=45 versions are superseded.

**FINAL figures**, from the first run whose input corpus is byte-reproducible
and whose thread count is pinned. Earlier tables in this document quoted
`body`/logreg at 0.727 / MCC 0.448; that came from a run whose title-masking
order was still process-dependent, so it is superseded. The masking is now
deterministic (longest phrase first), which changes the masked body text and
therefore the TF-IDF features slightly.

| Configuration | Accuracy | Majority | MCC | MCC 95% CI |
|---|---|---|---|---|
| `body+esco` / xgboost (pre-registered headline) | 0.600 | 0.545 | 0.179 | [−0.032, +0.383] **spans zero** |
| **`body` / linsvm** | **0.709** | 0.545 | **0.413** | **[+0.164, +0.642] excludes zero** |
| `body_svd` (40 dims) / linsvm | 0.709 | 0.545 | 0.413 | [+0.164, +0.642] excludes zero |
| **`body` / logreg** | **0.709** | 0.545 | **0.412** | **[+0.162, +0.651] excludes zero** |
| `body_svd` (40 dims) / logreg | 0.709 | 0.545 | 0.412 | [+0.162, +0.651] excludes zero |
| `svd+esco` / xgboost | 0.645 | 0.545 | 0.278 | [+0.080, +0.467] |
| `spans` / linsvm | 0.618 | 0.545 | 0.237 | [−0.016, +0.482] **spans zero** |

Both linear learners now tie at 0.709 / MCC ≈ 0.41. The conclusion is unchanged
and, if anything, cleaner: the headline cannot be distinguished from chance, a
correctly specified linear model on title-masked body text clearly can, the ESCO
features hurt, 40 SVD dimensions match 2,800 sparse ones exactly, and span
extraction remains a failed replication.

Losing 9 postings to the consent purge did not weaken the finding: `body`/logreg
is marginally *stronger* at n=44 (MCC 0.448) than at n=45 (0.424), and the
headline still cannot be distinguished from chance.

The ordering is systematic, not a single lucky cell: every body-based linear
configuration clears zero and the headline does not. Note the last row — under
corrected intervals the span views span zero, independently confirming §1.

Two separable effects, both predicted in advance:

1. **Linear beats boosted trees** — on 6 of 7 leakage-free views. Textbook p≫n.
2. **The ESCO features actively hurt.** `body`/logreg 0.424 versus
   `body+esco`/logreg 0.138. This corroborates the documented ESCO v1.2.0
   coverage gaps: no 251/252 concept for Linux, Docker, Kubernetes, React or
   firewall administration, and MySQL/PostgreSQL assigned to database
   occupations, which mislabels backend developers toward 252.

`body_svd` matches `body` exactly at **40 dimensions instead of ~2,800**,
confirming the signal is low-dimensional and that the sparse view was mostly
noise.

**This overturns the study's central diagnosis.** The thesis says the limitation
is corpus size. On this evidence the limitation was **model specification**: at
the same n=45, a correctly specified model moves from chance to accuracy 0.707
and an MCC interval clearly excluding zero. The corpus was never the whole story.

**It is not promoted to headline.** It was selected from 21 configurations after
seeing results, and its interval does not account for that. See
`docs/preregistration_temporal_validation.md` — it is frozen and will be tested
prospectively on postings that do not yet exist.

---

## 4. Fixed: two real defects found while testing

### 4.1 Confidence intervals were ~1.9× too narrow across the whole thesis

`bootstrap_ci` resampled *predictions*. With 5 repeats of cross-validation, 45
postings produce 225 predictions, and resampling those independently treats each
posting as five independent observations. Its docstring claimed "bootstrap CI
over postings", which is what it should have done and did not.

Measured on `body`/logreg:

| Configuration | Prediction-level (as shipped) | **Posting-level (correct)** |
|---|---|---|
| `body`/logreg MCC | [+0.303, +0.540] | **[+0.192, +0.643]** |
| headline MCC | [−0.048, +0.211] | **[−0.143, +0.320]** |
| headline accuracy | [0.480, 0.609] | **[0.436, 0.667]** |

Widths roughly **1.9×** larger throughout.

**Every interval in the thesis was overstated by ~1.9×.** `bootstrap_ci` now
takes a `clusters` argument and resamples postings, carrying all of a posting's
predictions with it; both intervals are reported so the correction is visible.

All substantive conclusions survive: the headline MCC interval still spans zero,
and `body`/logreg still excludes it.

### 4.2 The XGBoost adapter was silently broken for 3 classes

`XGBStringLabels._encode` computes `y == "252"`, collapsing "251" and "OOS" into
class 0 and making "OOS" unpredictable. Inherited unchanged, the 3-class variant
scored **0.189 accuracy — below random**, because it could never emit the
majority class. Overridden in `XGB3`; XGBoost now scores 0.633–0.638, in line
with the other learners.

Worth noting how it surfaced: a below-random score is not a weak model, it is a
broken one, and it was caught by asking why rather than recording the number.

---

### 4.3 A reproducibility scare, TWO wrong diagnoses, and the real defect

Two runs returned headline accuracy 0.605 vs 0.600 and MCC 0.189 vs 0.179.

**First diagnosis — wrong.** The gap was attributed to `n_jobs=4` making
XGBoost's histogram build non-deterministic. Testing it directly refuted that:

    four fits at n_jobs=4 -> 1 distinct probability vector (deterministic)
    four fits at n_jobs=1 -> 1 distinct probability vector (deterministic)
    n_jobs=4 vs n_jobs=1  -> DIFFERENT vectors from each other

XGBoost is deterministic for a fixed thread count. Both runs used `n_jobs=4`, so
threading cannot have been the cause.

**Second diagnosis — also wrong.** The gap was then attributed to two runs
reading `dataset.csv` while it was rebuilt between them. That was a real defect
(fixed in §4.4), but not the cause either.

**Real cause: `build_dataset.py` was non-deterministic.** Two consecutive runs
on identical input produced different output files. Pinning `PYTHONHASHSEED`
made it stable, which identified the mechanism — **Python randomises string
hashing per process, so iterating a `set` of strings gives a different order on
every run.** Three sites were affected:

| Site | Effect |
|---|---|
| `build_title_evidence`: `for t in set(c["251"]) \| set(c["252"])` | evidence dict insertion order varies |
| `BodyLabeller.__init__`: `sorted(evidence, key=len, reverse=True)` | length-only sort leaves equal-length forms in dict order; **in a regex alternation the first matching branch wins**, so a different ESCO skill is recorded |
| `mask_title`: `for phrase in {...} \| set(terms(nt))` | masking is destructive, so order changes the masked body |
| `TitleLabeller.label`: `for t in set(terms(nt))` | evidence string order varies |

**How bad was it, measured rather than assumed.** Three runs were compared
row-by-row:

    same set of postings across runs : True
    same LABELS across runs          : True
    labelled counts                  : [44, 44, 44]
    columns that differ between runs : ['labelA_evidence']

**The corpus and the labels were never affected** — only a human-readable
diagnostic string. So no published result was wrong. But the file was not
byte-reproducible, which is enough to make an examiner doubt everything else.

Fixed by making every ordering total and explicit (`sorted()` with a tie-breaking
key). `dataset.csv` now hashes identically across consecutive runs with no
`PYTHONHASHSEED` set.

**What the test did establish, and is still worth acting on.** The result
*depends on* `n_jobs` even though it is deterministic within one setting. A seed
alone therefore does not make the study reproducible across machines: a reader
whose environment picks a different default thread count gets different numbers.
`n_jobs` is now pinned to 1 in `model.py` and `model_3class.py` — the value that
does not depend on the host's core count.

**The linear path was never in question.** An isolated harness confirms
`body`/logreg returns 0.7273 / MCC 0.4485 across repeated passes and is unchanged
when the input rows are permuted, which also rules out fold-assignment
sensitivity.

Recorded at length because the sequence matters more than the outcome: a
plausible explanation was adopted, written into a source comment as fact, and
only then tested — and it was wrong. The test cost two minutes.

### 4.4 `build_dataset.py` wrote `dataset.csv` non-atomically

A run that read `dataset.csv` while `build_dataset.py` was rewriting it would
silently analyse a truncated corpus. This is how the discrepancy above was first
noticed — two model runs were left executing while the dataset was rebuilt
between them. `write_ledger()` in `daily_harvest.py` was already defensive about
exactly this; `build_dataset.py` was not. Both `dataset.csv` and
`dataset_3class.csv` now write to a temp file and rename.

## 5. Files changed

| File | Change |
|---|---|
| `src/features.py` | `spans` view (structural cues only, after ablation), `body_svd` view, `spans+esco`, `svd+esco` |
| `src/model.py` | posting-clustered `bootstrap_ci`; `report_leakage_free_grid` (exploratory, does not set headline); power grid extended to 0.60/0.62/0.65 |
| `src/build_dataset.py` | writes `data/processed/dataset_3class.csv` |
| `src/model_3class.py` | **new** — E6, with error decomposition and power |
| `docs/preregistration_temporal_validation.md` | **new** — frozen spec for prospective test |

## 6. What did not change, deliberately

- The **pre-registered headline** stays `body+esco`/xgboost. Promoting a
  post-hoc winner is the error this study exists to avoid.
- The **binary task** stays the primary research question; the 3-class
  experiment is additive.
- The **consent gate**, redaction, and daily harvest are untouched.
