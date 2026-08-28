"""
build_metrics_note.py — Generate docs/metrics_guide.md.

A standalone, plain-language explanation of every metric the study reports:
what it measures, how it is computed, why this study uses it, what value it
took here, and how it can mislead. Written for a reader (a panellist, an
adviser, a teammate) who needs to interpret Chapter IV without reconstructing
the statistics from scratch.

Values are read from results/ so the note always matches the current run.
"""

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
PROC = ROOT / "data" / "processed"
DOCS = ROOT / "docs"


def main():
    best = json.loads((RESULTS / "best_config.json").read_text(encoding="utf-8"))
    att = json.loads((PROC / "attrition.json").read_text(encoding="utf-8"))
    e1 = pd.read_csv(RESULTS / "e1_summary.csv")
    e2 = pd.read_csv(RESULTS / "e2_label_validity.csv")
    e3 = pd.read_csv(RESULTS / "e3_abstention.csv")
    e5 = pd.read_csv(RESULTS / "e5_power.csv")

    hm = best["headline_metrics"]
    cm = best["confusion_matrix"]
    maj = best["majority_class_rate"]
    n = best["n_labelled"]
    lk = e2[e2.check == "leakage_control"].iloc[0]
    req = e5[e5.kind == "required_n"].set_index("target_accuracy")["n_required"].to_dict()

    tp_251, fn_251 = cm[0][0], cm[0][1]
    fp_251, tn_251 = cm[1][0], cm[1][1]

    L = []
    A = L.append

    A("# Metrics guide\n")
    A("What every number in Chapter IV means, why it was chosen, what it came "
      "out to, and how it can mislead.\n")
    A(f"All values below are from the current run: **{n} labelled postings**, "
      f"**{best['n_employers']} employers**, headline configuration "
      f"**{best['headline_view']} / xgboost**, "
      f"**{best['n_repeats']} x {best['n_splits']}** employer-grouped "
      f"cross-validation.\n")
    A("---\n")

    # ---------------------------------------------------------------- basics
    A("## 1. The starting point: the confusion matrix\n")
    A("Every classification metric here is computed from four counts. Pooling "
      "the out-of-fold predictions of the headline configuration gives:\n")
    A("| | predicted 251 | predicted 252 |")
    A("|---|---:|---:|")
    A(f"| **actually 251** | {tp_251} (correct) | {fn_251} (missed) |")
    A(f"| **actually 252** | {fp_251} (false alarm) | {tn_251} (correct) |")
    A("")
    A("Read it row-wise: of the postings that really are 251, how many did the "
      "model call 251? Read it column-wise: of the postings the model called "
      "251, how many really were?\n")
    A("Note the totals exceed the dataset size. Each posting is held out once "
      "per repeat, so with 5 repeats every posting contributes 5 predictions. "
      "That is deliberate — it is what makes the estimate less dependent on one "
      "lucky split — but it means these counts are predictions, not postings.\n")

    # -------------------------------------------------------------- accuracy
    A("## 2. Accuracy\n")
    A("**What it is.** The share of predictions that were correct.\n")
    A("```\naccuracy = (correct predictions) / (all predictions)\n```\n")
    A(f"**This study.** {hm['accuracy']:.3f}\n")
    A(f"**Why it is not enough.** The majority class here accounts for "
      f"{maj:.3f} of the data. A model that ignores its input and always "
      f"answers with the larger class scores {maj:.3f}. The measured "
      f"{hm['accuracy']:.3f} is therefore only "
      f"{hm['accuracy'] - maj:+.3f} against doing nothing at all.\n")
    A("**Rule adopted in this study.** Accuracy is never reported without the "
      "majority-class rate printed beside it. An accuracy figure alone is "
      "uninterpretable.\n")

    # ------------------------------------------------------ balanced accuracy
    A("## 3. Balanced accuracy\n")
    A("**What it is.** The average of the per-class recall values — how well "
      "the model does on 251, and how well on 252, averaged with equal weight.\n")
    A("```\nbalanced accuracy = (recall_251 + recall_252) / 2\n```\n")
    A(f"**This study.** {hm['balanced_accuracy']:.3f}\n")
    A("**Why it is used.** It cannot be inflated by favouring the larger "
      "class. A model that always answers 251 gets recall 1.0 on 251 and 0.0 "
      "on 252, so balanced accuracy 0.50 — exactly chance, which is the honest "
      "verdict on such a model.\n")
    A("**How to read it.** 0.50 is chance for two classes. Anything close to "
      "0.50 means the model is not distinguishing the classes.\n")

    # ----------------------------------------------------- precision / recall
    A("## 4. Precision, recall, and F1 (per class)\n")
    A("**Precision** — of the postings the model assigned to a group, what "
      "share genuinely belonged there. Answers: *when it says 252, can I "
      "believe it?*\n")
    A("```\nprecision = true positives / (true positives + false positives)\n```\n")
    A("**Recall** — of the postings that genuinely belong to a group, what "
      "share the model found. Answers: *how many did it miss?*\n")
    A("```\nrecall = true positives / (true positives + false negatives)\n```\n")
    A("**F1** — the harmonic mean of the two, which is low unless both are "
      "reasonable. The harmonic mean is used rather than the ordinary average "
      "because it refuses to reward a model that maximises one at the other's "
      "expense.\n")
    A("```\nF1 = 2 x (precision x recall) / (precision + recall)\n```\n")
    A("**This study.**\n")
    A("| Class | Precision | Recall | F1 |")
    A("|---|---:|---:|---:|")
    A(f"| 251 Software & applications | {hm['precision_251']:.3f} | "
      f"{hm['recall_251']:.3f} | {hm['f1_251']:.3f} |")
    A(f"| 252 Database & network | {hm['precision_252']:.3f} | "
      f"{hm['recall_252']:.3f} | {hm['f1_252']:.3f} |")
    A("")
    A("**Macro F1** averages the two F1 values with equal weight, so the "
      "smaller class counts as much as the larger. "
      f"This study: **{hm['macro_f1']:.3f}**.\n")

    # ------------------------------------------------------------------- MCC
    A("## 5. Matthews correlation coefficient (MCC) — the headline metric\n")
    A("**What it is.** The correlation between the predicted labels and the "
      "true labels, computed from all four cells of the confusion matrix.\n")
    A("```\n"
      "        (TP x TN) - (FP x FN)\n"
      "MCC = ---------------------------------------------\n"
      "      sqrt((TP+FP)(TP+FN)(TN+FP)(TN+FN))\n"
      "```\n")
    A("**Scale.** +1 is perfect agreement, 0 is exactly chance, -1 is perfect "
      "disagreement.\n")
    A(f"**This study.** {hm['mcc']:.3f}, "
      f"95% CI [{hm['mcc_ci_lo']:+.3f}, {hm['mcc_ci_hi']:+.3f}]\n")
    A("**Why this is the headline metric.** MCC is the only common metric that "
      "requires the model to do well on *both* classes in *both* directions. "
      "It cannot be inflated by class imbalance, and it has a meaningful zero. "
      "Accuracy of 0.53 sounds like something; MCC of 0.05 with an interval "
      "containing zero states plainly that nothing has been demonstrated.\n")
    A("**How to read this study's value.** The interval includes 0, so the "
      "result is consistent with the model having no ability to separate the "
      "two groups. That is the study's central quantitative finding.\n")

    # ---------------------------------------------------------------- PR-AUC
    if "pr_auc_252" in hm:
        A("## 6. PR-AUC for the minority class\n")
        A("**What it is.** The area under the precision-recall curve, computed "
          "as the decision threshold sweeps from strict to permissive. It "
          "summarises performance across all thresholds rather than at the one "
          "default cut-point.\n")
        A(f"**This study (class 252).** {hm['pr_auc_252']:.3f}\n")
        A(f"**Baseline.** For PR-AUC the no-skill baseline is the positive "
          f"class's prevalence, here about {1 - maj:.3f}. A value near that "
          "means the ranking carries no information.\n")

    # --------------------------------------------------------- bootstrap CIs
    A("## 7. Bootstrap confidence intervals\n")
    A("**What they are.** The pooled predictions are resampled with "
      "replacement 2,000 times; the metric is recomputed on each resample; the "
      "2.5th and 97.5th percentiles of those 2,000 values form the interval.\n")
    A("**Why they matter here more than usual.** With a corpus this small, a "
      "point estimate's third decimal place is noise. The interval says how "
      "much of the number is signal.\n")
    A("**How to use them.** Two configurations differ meaningfully only if "
      "their intervals separate. If they overlap, the difference has not been "
      "demonstrated, whatever the point estimates say.\n")

    # ------------------------------------------------------------ kappa
    kappa = att.get("7_cohens_kappa")
    A("## 8. Cohen's kappa (label agreement, not model performance)\n")
    A("**What it is.** Agreement between two independent labellers, corrected "
      "for the agreement expected by chance.\n")
    A("```\nkappa = (observed agreement - chance agreement) / (1 - chance agreement)\n```\n")
    A(f"**This study.** {kappa} between the title labeller and the "
      f"independent skill labeller, on the "
      f"{att.get('6_both_labellers_committed')} postings where both committed "
      f"to a class ({att.get('6_agreed')} agreed, {att.get('6_disagreed')} "
      f"disagreed).\n")
    A("**Conventional reading.** Below 0.20 slight, 0.21-0.40 fair, 0.41-0.60 "
      "moderate, 0.61-0.80 substantial, above 0.80 almost perfect.\n")
    A("**Important caveat.** This kappa is computed on a very small number of "
      "postings, so it is unstable. It is reported as evidence about ESCO's "
      "internal coherence across its occupation and skill pillars, not as "
      "validation of either labeller — and certainly not as a model score.\n")

    # ----------------------------------------------------- leakage inflation
    A("## 9. Leakage inflation (the negative control)\n")
    A("**What it measures.** How much the score rises when the model is given "
      "back the job title, which is the evidence the labels were derived from. "
      "Any rise is the model reconstructing its own labelling rule, not "
      "learning about the labour market.\n")
    A("**This study.**\n")
    A("| Configuration | Accuracy | MCC |")
    A("|---|---:|---:|")
    A(f"| Job title visible (contaminated) | {lk['title_accuracy']:.3f} | "
      f"{lk['title_mcc']:.3f} |")
    A(f"| Title masked (headline) | {lk['masked_accuracy']:.3f} | "
      f"{lk['masked_mcc']:.3f} |")
    A(f"| **Inflation** | **{lk['accuracy_inflation']:+.3f}** | "
      f"**{lk['mcc_inflation']:+.3f}** |")
    A("")
    A("**Why this is reported.** The study's original design would have used "
      "the contaminated configuration and reported the higher figure as its "
      "result. The difference above is the size of that error.\n")

    # ------------------------------------------------------------- abstention
    A("## 10. Coverage and abstention\n")
    A("**What it is.** The model is allowed to decline the cases it is least "
      "confident about. *Coverage* is the share of postings it still answers "
      "on; accuracy is then measured only on those.\n")
    A("**This study.**\n")
    A("| Coverage | Postings answered | Accuracy |")
    A("|---:|---:|---:|")
    for r in e3.sort_values("coverage", ascending=False).itertuples():
        A(f"| {r.coverage:.0%} | {int(r.n)} | {r.accuracy:.3f} |")
    A("")
    A("**How to read it.** A model with real but noisy signal gets *more* "
      "accurate as it declines its least confident cases — the curve should "
      "rise to the left. Here it is essentially flat, which means the model's "
      "confidence carries no information about whether it is right. This is a "
      "diagnostic, and it corroborates the near-zero MCC.\n")

    # ----------------------------------------------------------------- power
    A("## 11. Statistical power and required sample size\n")
    A("**The question it answers.** Given how small this corpus is, could the "
      "study have detected a real effect if one existed? If not, a null result "
      "says nothing about the world — only about the sample size.\n")
    A(f"**Required corpus.** To distinguish a given accuracy from the "
      f"majority-class rate of {maj:.3f}, with 80% power at a 5% two-sided "
      f"significance level:\n")
    A("| Target accuracy | Labelled postings needed |")
    A("|---:|---:|")
    for t in sorted(req):
        A(f"| {t:.2f} | {int(req[t])} |")
    A("")
    A(f"**This corpus has {n}.** Reaching detectability at the modest target of "
      f"0.70 accuracy needs roughly {int(req.get(0.70, 0))} — about three times "
      f"what a consent-first collection policy yielded.\n")
    A("**Learning curve.** The same configuration refitted on nested "
      "subsamples:\n")
    lc = e5[e5.kind == "learning_curve"].sort_values("n")
    A("| Subsample n | Mean accuracy | SD |")
    A("|---:|---:|---:|")
    for r in lc.itertuples():
        A(f"| {int(r.n)} | {r.mean_accuracy:.3f} | {r.sd_accuracy:.3f} |")
    A("")
    A("A curve that is still rising at the largest subsample means the "
      "limitation is quantity of data, not the approach. A flat curve would "
      "have meant the features carry no signal at any reachable sample size.\n")

    # ------------------------------------------------------------- baselines
    A("## 12. The baselines, and why they exist\n")
    A("A score means nothing on its own. Four comparators run on identical "
      "folds and identical features:\n")
    A("| Baseline | What it tests |")
    A("|---|---|")
    A("| Majority class | Whether the model beats ignoring the input entirely. |")
    A("| ESCO gazetteer rule | Whether the model beats the lookup table that "
      "produced its own labels. Scores 1.000 by construction, which is the "
      "point: it makes the circularity visible. |")
    A("| Logistic regression | Whether a linear model on the same features "
      "does as well. On small, wide data it often does. |")
    A("| Linear SVM | As above, with a different loss. |")
    A("")
    A("**This study's ordering.** The linear models outperformed XGBoost on "
      "the same folds. That is the expected result when features vastly "
      "outnumber observations, and it is reported rather than hidden.\n")
    A("Full comparison across every model and feature view: "
      "`results/e1_summary.csv`, reproduced as Table 4 of the thesis.\n")

    # ---------------------------------------------------------------- pitfalls
    A("## 13. Five ways these numbers could mislead\n")
    A("1. **Reading accuracy without the majority rate.** "
      f"{hm['accuracy']:.3f} looks like a result until you see {maj:.3f}.\n")
    A("2. **Reading a point estimate without its interval.** The headline MCC "
      "interval spans zero; the point estimate alone hides that.\n")
    A("3. **Reading a contaminated configuration as performance.** Any row "
      "whose feature view contains the job title is measuring rule recovery. "
      "In the thesis these are marked with a dagger.\n")
    A("4. **Reading the feature-importance table as a labour-market finding.** "
      "With more features than postings, the top of that table is employer "
      "writing style, not occupational structure.\n")
    A("5. **Reading the null result as evidence that the groups are "
      "inseparable.** The study is under-powered; it cannot distinguish a "
      "small effect from no effect, and it does not claim to.\n")

    A("## 14. Where each number lives\n")
    A("| File | Contents |")
    A("|---|---|")
    A("| `results/e1_summary.csv` | Every model x feature view, pooled "
      "out-of-fold, with bootstrap CIs |")
    A("| `results/e1_cv_folds.csv` | Per-fold results behind those aggregates |")
    A("| `results/e2_label_validity.csv` | Leakage control and corroborated "
      "subset |")
    A("| `results/e3_abstention.csv` | Coverage-accuracy trade-off |")
    A("| `results/e4_feature_importance.csv` | Gain importance with class lean |")
    A("| `results/e5_power.csv` | Learning curve and required sample sizes |")
    A("| `results/best_config.json` | Headline configuration, confusion matrix, "
      "class balance |")
    A("| `data/processed/attrition.json` | Per-stage sample counts and kappa |")

    out = DOCS / "metrics_guide.md"
    out.write_text("\n".join(L), encoding="utf-8")
    print(f"  metrics_guide.md ({len(L)} lines) -> {out}")


if __name__ == "__main__":
    main()
