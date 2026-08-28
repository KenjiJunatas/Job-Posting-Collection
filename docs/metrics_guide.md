# Metrics guide

What every number in Chapter IV means, why it was chosen, what it came out to, and how it can mislead.

All values below are from the current run: **45 labelled postings**, **22 employers**, headline configuration **body+esco / xgboost**, **5 x 5** employer-grouped cross-validation.

---

## 1. The starting point: the confusion matrix

Every classification metric here is computed from four counts. Pooling the out-of-fold predictions of the headline configuration gives:

| | predicted 251 | predicted 252 |
|---|---:|---:|
| **actually 251** | 79 (correct) | 41 (missed) |
| **actually 252** | 64 (false alarm) | 41 (correct) |

Read it row-wise: of the postings that really are 251, how many did the model call 251? Read it column-wise: of the postings the model called 251, how many really were?

Note the totals exceed the dataset size. Each posting is held out once per repeat, so with 5 repeats every posting contributes 5 predictions. That is deliberate — it is what makes the estimate less dependent on one lucky split — but it means these counts are predictions, not postings.

## 2. Accuracy

**What it is.** The share of predictions that were correct.

```
accuracy = (correct predictions) / (all predictions)
```

**This study.** 0.533

**Why it is not enough.** The majority class here accounts for 0.533 of the data. A model that ignores its input and always answers with the larger class scores 0.533. The measured 0.533 is therefore only +0.000 against doing nothing at all.

**Rule adopted in this study.** Accuracy is never reported without the majority-class rate printed beside it. An accuracy figure alone is uninterpretable.

## 3. Balanced accuracy

**What it is.** The average of the per-class recall values — how well the model does on 251, and how well on 252, averaged with equal weight.

```
balanced accuracy = (recall_251 + recall_252) / 2
```

**This study.** 0.524

**Why it is used.** It cannot be inflated by favouring the larger class. A model that always answers 251 gets recall 1.0 on 251 and 0.0 on 252, so balanced accuracy 0.50 — exactly chance, which is the honest verdict on such a model.

**How to read it.** 0.50 is chance for two classes. Anything close to 0.50 means the model is not distinguishing the classes.

## 4. Precision, recall, and F1 (per class)

**Precision** — of the postings the model assigned to a group, what share genuinely belonged there. Answers: *when it says 252, can I believe it?*

```
precision = true positives / (true positives + false positives)
```

**Recall** — of the postings that genuinely belong to a group, what share the model found. Answers: *how many did it miss?*

```
recall = true positives / (true positives + false negatives)
```

**F1** — the harmonic mean of the two, which is low unless both are reasonable. The harmonic mean is used rather than the ordinary average because it refuses to reward a model that maximises one at the other's expense.

```
F1 = 2 x (precision x recall) / (precision + recall)
```

**This study.**

| Class | Precision | Recall | F1 |
|---|---:|---:|---:|
| 251 Software & applications | 0.552 | 0.658 | 0.601 |
| 252 Database & network | 0.500 | 0.390 | 0.439 |

**Macro F1** averages the two F1 values with equal weight, so the smaller class counts as much as the larger. This study: **0.520**.

## 5. Matthews correlation coefficient (MCC) — the headline metric

**What it is.** The correlation between the predicted labels and the true labels, computed from all four cells of the confusion matrix.

```
        (TP x TN) - (FP x FN)
MCC = ---------------------------------------------
      sqrt((TP+FP)(TP+FN)(TN+FP)(TN+FN))
```

**Scale.** +1 is perfect agreement, 0 is exactly chance, -1 is perfect disagreement.

**This study.** 0.051, 95% CI [-0.081, +0.191]

**Why this is the headline metric.** MCC is the only common metric that requires the model to do well on *both* classes in *both* directions. It cannot be inflated by class imbalance, and it has a meaningful zero. Accuracy of 0.53 sounds like something; MCC of 0.05 with an interval containing zero states plainly that nothing has been demonstrated.

**How to read this study's value.** The interval includes 0, so the result is consistent with the model having no ability to separate the two groups. That is the study's central quantitative finding.

## 6. PR-AUC for the minority class

**What it is.** The area under the precision-recall curve, computed as the decision threshold sweeps from strict to permissive. It summarises performance across all thresholds rather than at the one default cut-point.

**This study (class 252).** 0.555

**Baseline.** For PR-AUC the no-skill baseline is the positive class's prevalence, here about 0.467. A value near that means the ranking carries no information.

## 7. Bootstrap confidence intervals

**What they are.** The pooled predictions are resampled with replacement 2,000 times; the metric is recomputed on each resample; the 2.5th and 97.5th percentiles of those 2,000 values form the interval.

**Why they matter here more than usual.** With a corpus this small, a point estimate's third decimal place is noise. The interval says how much of the number is signal.

**How to use them.** Two configurations differ meaningfully only if their intervals separate. If they overlap, the difference has not been demonstrated, whatever the point estimates say.

## 8. Cohen's kappa (label agreement, not model performance)

**What it is.** Agreement between two independent labellers, corrected for the agreement expected by chance.

```
kappa = (observed agreement - chance agreement) / (1 - chance agreement)
```

**This study.** 0.7826 between the title labeller and the independent skill labeller, on the 10 postings where both committed to a class (9 agreed, 1 disagreed).

**Conventional reading.** Below 0.20 slight, 0.21-0.40 fair, 0.41-0.60 moderate, 0.61-0.80 substantial, above 0.80 almost perfect.

**Important caveat.** This kappa is computed on a very small number of postings, so it is unstable. It is reported as evidence about ESCO's internal coherence across its occupation and skill pillars, not as validation of either labeller — and certainly not as a model score.

## 9. Leakage inflation (the negative control)

**What it measures.** How much the score rises when the model is given back the job title, which is the evidence the labels were derived from. Any rise is the model reconstructing its own labelling rule, not learning about the labour market.

**This study.**

| Configuration | Accuracy | MCC |
|---|---:|---:|
| Job title visible (contaminated) | 0.662 | 0.322 |
| Title masked (headline) | 0.533 | 0.051 |
| **Inflation** | **+0.129** | **+0.272** |

**Why this is reported.** The study's original design would have used the contaminated configuration and reported the higher figure as its result. The difference above is the size of that error.

## 10. Coverage and abstention

**What it is.** The model is allowed to decline the cases it is least confident about. *Coverage* is the share of postings it still answers on; accuracy is then measured only on those.

**This study.**

| Coverage | Postings answered | Accuracy |
|---:|---:|---:|
| 100% | 225 | 0.533 |
| 95% | 214 | 0.542 |
| 90% | 202 | 0.540 |
| 80% | 180 | 0.544 |
| 70% | 158 | 0.532 |
| 60% | 135 | 0.548 |
| 50% | 112 | 0.562 |

**How to read it.** A model with real but noisy signal gets *more* accurate as it declines its least confident cases — the curve should rise to the left. Here it is essentially flat, which means the model's confidence carries no information about whether it is right. This is a diagnostic, and it corroborates the near-zero MCC.

## 11. Statistical power and required sample size

**The question it answers.** Given how small this corpus is, could the study have detected a real effect if one existed? If not, a null result says nothing about the world — only about the sample size.

**Required corpus.** To distinguish a given accuracy from the majority-class rate of 0.533, with 80% power at a 5% two-sided significance level:

| Target accuracy | Labelled postings needed |
|---:|---:|
| 0.70 | 133 |
| 0.75 | 76 |
| 0.80 | 48 |
| 0.85 | 33 |
| 0.90 | 23 |

**This corpus has 45.** Reaching detectability at the modest target of 0.70 accuracy needs roughly 133 — about three times what a consent-first collection policy yielded.

**Learning curve.** The same configuration refitted on nested subsamples:

| Subsample n | Mean accuracy | SD |
|---:|---:|---:|
| 18 | 0.456 | 0.082 |
| 27 | 0.667 | 0.078 |
| 36 | 0.628 | 0.094 |
| 45 | 0.680 | 0.023 |

A curve that is still rising at the largest subsample means the limitation is quantity of data, not the approach. A flat curve would have meant the features carry no signal at any reachable sample size.

## 12. The baselines, and why they exist

A score means nothing on its own. Four comparators run on identical folds and identical features:

| Baseline | What it tests |
|---|---|
| Majority class | Whether the model beats ignoring the input entirely. |
| ESCO gazetteer rule | Whether the model beats the lookup table that produced its own labels. Scores 1.000 by construction, which is the point: it makes the circularity visible. |
| Logistic regression | Whether a linear model on the same features does as well. On small, wide data it often does. |
| Linear SVM | As above, with a different loss. |

**This study's ordering.** The linear models outperformed XGBoost on the same folds. That is the expected result when features vastly outnumber observations, and it is reported rather than hidden.

Full comparison across every model and feature view: `results/e1_summary.csv`, reproduced as Table 4 of the thesis.

## 13. Five ways these numbers could mislead

1. **Reading accuracy without the majority rate.** 0.533 looks like a result until you see 0.533.

2. **Reading a point estimate without its interval.** The headline MCC interval spans zero; the point estimate alone hides that.

3. **Reading a contaminated configuration as performance.** Any row whose feature view contains the job title is measuring rule recovery. In the thesis these are marked with a dagger.

4. **Reading the feature-importance table as a labour-market finding.** With more features than postings, the top of that table is employer writing style, not occupational structure.

5. **Reading the null result as evidence that the groups are inseparable.** The study is under-powered; it cannot distinguish a small effect from no effect, and it does not claim to.

## 14. Where each number lives

| File | Contents |
|---|---|
| `results/e1_summary.csv` | Every model x feature view, pooled out-of-fold, with bootstrap CIs |
| `results/e1_cv_folds.csv` | Per-fold results behind those aggregates |
| `results/e2_label_validity.csv` | Leakage control and corroborated subset |
| `results/e3_abstention.csv` | Coverage-accuracy trade-off |
| `results/e4_feature_importance.csv` | Gain importance with class lean |
| `results/e5_power.csv` | Learning curve and required sample sizes |
| `results/best_config.json` | Headline configuration, confusion matrix, class balance |
| `data/processed/attrition.json` | Per-stage sample counts and kappa |