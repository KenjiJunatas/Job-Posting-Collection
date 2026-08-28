"""
model.py — Training, baselines, and the evaluation suite.

Four experiments, in increasing order of how much they can be trusted:

E1  Repeated stratified *group* k-fold CV on the consensus-labelled set, with
    the employer as the grouping key so no employer's postings appear in both
    train and test. Every feature view is run against every model, including
    two trivial baselines, so "XGBoost achieved X" is reported next to what a
    coin-flip and a lookup table achieve on the same folds.

E2  Two checks on label validity.
    (a) LEAKAGE DEMONSTRATION. The labels are title-derived. Feeding the title
        back in as a feature therefore lets the model recover its own labelling
        rule, and it scores near-perfectly while learning nothing about the
        labour market. This is run deliberately and reported as a negative
        control, because it is the exact defect the original proposal contained
        and the cleanest way to show why the headline configuration masks the
        title (docs/methodology_review.md, C1).
    (b) CORROBORATED SUBSET. Performance is re-estimated on the postings where
        the independent ESCO skill labeller agreed with the title label. That
        subset is smaller but its labels have two sources of support.

E3  Abstention / coverage. A binary classifier forced to answer on every
    posting will answer confidently on postings that belong to neither class.
    Accuracy is reported as a function of the share of postings the model is
    allowed to decline.

E4  Interpretability: XGBoost gain importance plus permutation importance,
    the latter computed on held-out folds because gain is known to favour
    high-cardinality features.

All metrics carry bootstrap 95% confidence intervals. On a dataset this size
the intervals are wide, and reporting them is the difference between a finding
and a decimal place.
"""

import json
import sys
import warnings
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score,
                             balanced_accuracy_score, confusion_matrix, f1_score,
                             matthews_corrcoef, precision_recall_fscore_support)
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold
from sklearn.svm import LinearSVC
from xgboost import XGBClassifier

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import build_views  # noqa: E402
from label import TitleLabeller, build_title_evidence  # noqa: E402
from freshness import assert_dataset_fresh  # noqa: E402

warnings.filterwarnings("ignore", category=ConvergenceWarning)
warnings.filterwarnings("ignore", category=UserWarning)

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)

SEED = 20260517          # thesis submission date; fixed and disclosed
N_REPEATS = 5
N_SPLITS = 5
POSITIVE = "252"         # minority class -> the positive class for PR-AUC


class XGBStringLabels:
    """XGBoost with the study's string class names ("251"/"252").

    XGBoost's scikit-learn wrapper requires y to be 0..n-1 integers, while every
    other estimator here, and every metric, works in the ISCO codes. Rather than
    integer-encode the whole study and translate at each reporting site, the
    encoding is confined to this adapter. "252" is always class 1, so
    scale_pos_weight and PR-AUC refer to the minority class as intended.
    """

    _CLASSES = np.array(["251", "252"])

    def __init__(self, **kw):
        self.model = XGBClassifier(**kw)
        self.classes_ = self._CLASSES

    def _encode(self, y):
        return (np.asarray(y).astype(str) == POSITIVE).astype(int)

    def fit(self, X, y):
        self.model.fit(X, self._encode(y))
        return self

    def predict(self, X):
        return self._CLASSES[self.model.predict(X).astype(int)]

    def predict_proba(self, X):
        return self.model.predict_proba(X)

    @property
    def feature_importances_(self):
        return self.model.feature_importances_


def make_models(scale_pos_weight=1.0):
    return {
        "majority": DummyClassifier(strategy="most_frequent"),
        "logreg": LogisticRegression(max_iter=2000, C=1.0,
                                     class_weight="balanced", random_state=SEED),
        "linsvm": LinearSVC(C=0.5, class_weight="balanced", random_state=SEED),
        "xgboost": XGBStringLabels(
            n_estimators=400, max_depth=4, learning_rate=0.08,
            subsample=0.9, colsample_bytree=0.7, min_child_weight=1,
            gamma=0.0, reg_lambda=1.0, scale_pos_weight=scale_pos_weight,
            eval_metric="logloss", tree_method="hist",
            random_state=SEED,
            # n_jobs is pinned because the RESULT DEPENDS ON IT.
            #
            # Measured directly (2026-08-26): four fits on identical data at
            # n_jobs=4 return byte-identical probability vectors, and four fits
            # at n_jobs=1 likewise — XGBoost is deterministic for a fixed thread
            # count. But the two counts produce DIFFERENT vectors from each
            # other, because the histogram build sums gradients in thread order.
            #
            # So a seed alone does not make this reproducible: a reader who
            # re-runs the thesis on a machine that picks a different default
            # thread count gets different numbers. Pinning n_jobs is what makes
            # the seed meaningful across machines. 1 is chosen over 4 because it
            # is the value that does not depend on the host's core count.
            #
            # (For the record: an earlier 0.605-vs-0.600 discrepancy between two
            # runs was first attributed to threading. That was wrong — both used
            # n_jobs=4. The cause was two runs reading dataset.csv while it was
            # being rewritten, now prevented by atomic writes in build_dataset.py.)
            n_jobs=1,
        ),
    }


def metrics(y_true, y_pred, y_score=None):
    yt = np.asarray(y_true)
    yp = np.asarray(y_pred)
    p, r, f, _ = precision_recall_fscore_support(
        yt, yp, labels=["251", "252"], zero_division=0)
    out = {
        "accuracy": accuracy_score(yt, yp),
        "balanced_accuracy": balanced_accuracy_score(yt, yp),
        "macro_f1": f1_score(yt, yp, average="macro", zero_division=0),
        "mcc": matthews_corrcoef(yt, yp) if len(set(yt)) > 1 else 0.0,
        "precision_251": p[0], "recall_251": r[0], "f1_251": f[0],
        "precision_252": p[1], "recall_252": r[1], "f1_252": f[1],
    }
    if y_score is not None and len(set(yt)) > 1:
        out["pr_auc_252"] = average_precision_score(
            (yt == POSITIVE).astype(int), y_score)
    return out


def bootstrap_ci(y_true, y_pred, fn, n=2000, seed=SEED, clusters=None):
    """Percentile bootstrap CI.

    `clusters` is the correctness of this function, not an option.

    Out-of-fold predictions are pooled across N_REPEATS repetitions, so 45
    postings produce 225 predictions. Resampling those 225 rows independently
    treats each posting as five independent observations, which it is not — the
    same posting is being re-predicted, not newly sampled. Measured effect on
    this corpus (2026-08-26): the naive interval is **1.90x too narrow**.

        MCC, body/logreg, naive prediction-level  : [+0.303, +0.540]
        MCC, body/logreg, posting-level clustered : [+0.193, +0.644]

    Passing `clusters` (one id per prediction, identifying the posting it came
    from) resamples POSTINGS and carries all of a posting's predictions with it,
    which is the correct unit of resampling.

    The conclusions in this study survive the correction — the headline interval
    still spans zero, and body/logreg still excludes it — but every interval
    reported without `clusters` is optimistic and must be labelled as such.
    """
    rng = np.random.default_rng(seed)
    yt, yp = np.asarray(y_true), np.asarray(y_pred)

    if clusters is None:
        n_obs = len(yt)
        vals = []
        for _ in range(n):
            idx = rng.integers(0, n_obs, n_obs)
            if len(set(yt[idx])) < 2:
                continue
            vals.append(fn(yt[idx], yp[idx]))
        if not vals:
            return (float("nan"), float("nan"))
        return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))

    cl = np.asarray(clusters)
    members = {}
    for i, c in enumerate(cl):
        members.setdefault(c, []).append(i)
    keys = list(members)
    vals = []
    for _ in range(n):
        pick = rng.integers(0, len(keys), len(keys))
        idx = np.concatenate([members[keys[j]] for j in pick])
        if len(set(yt[idx])) < 2:
            continue
        vals.append(fn(yt[idx], yp[idx]))
    if not vals:
        return (float("nan"), float("nan"))
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))


def splitter(y, groups, seed):
    """Group-aware if the employer count allows it, stratified otherwise."""
    n_groups = len(set(groups))
    if n_groups >= N_SPLITS:
        return StratifiedGroupKFold(n_splits=N_SPLITS, shuffle=True,
                                    random_state=seed), groups, "StratifiedGroupKFold(employer)"
    return (StratifiedKFold(n_splits=N_SPLITS, shuffle=True, random_state=seed),
            None, "StratifiedKFold (too few employers for grouping)")


def decision_scores(model, X):
    """Probability of the positive class, whatever the estimator exposes."""
    if hasattr(model, "predict_proba"):
        proba = model.predict_proba(X)
        classes = list(model.classes_)
        return proba[:, classes.index(POSITIVE)] if POSITIVE in classes else proba[:, -1]
    if hasattr(model, "decision_function"):
        d = model.decision_function(X)
        return d if d.ndim == 1 else d[:, -1]
    return None


# --------------------------------------------------------------------------
# E1 -- cross-validated comparison
# --------------------------------------------------------------------------

def run_e1(df, quiet=False):
    y = df.label.values
    groups = df.board_token.values
    rows, oof_store = [], {}

    if not quiet:
        print("\n" + "=" * 78)
        print("E1  Repeated grouped cross-validation")
        print("=" * 78)

    for rep in range(N_REPEATS):
        seed = SEED + rep
        cv, g, cv_name = splitter(y, groups, seed)
        split_args = (np.zeros(len(y)), y, g) if g is not None else (np.zeros(len(y)), y)
        for fold, (tr, te) in enumerate(cv.split(*split_args)):
            tr_df, te_df = df.iloc[tr], df.iloc[te]
            views = build_views(tr_df, te_df)
            ytr, yte = y[tr], y[te]
            n_pos = (ytr == POSITIVE).sum()
            spw = ((len(ytr) - n_pos) / max(n_pos, 1)) if n_pos else 1.0

            for view, (Xtr, Xte, _) in views.items():
                for mname, model in make_models(spw).items():
                    if mname == "majority" and view != "title":
                        continue          # baseline does not depend on the view
                    try:
                        model.fit(Xtr, ytr)
                        pred = model.predict(Xte)
                        score = decision_scores(model, Xte)
                    except Exception as e:
                        print(f"    !! {view}/{mname}: {type(e).__name__}")
                        continue
                    m = metrics(yte, pred, score)
                    m.update({"repeat": rep, "fold": fold, "view": view,
                              "model": mname, "n_test": len(yte), "cv": cv_name})
                    rows.append(m)
                    key = (view, mname)
                    oof_store.setdefault(key, {"y": [], "pred": [], "score": [],
                                               "posting": []})
                    oof_store[key]["y"].extend(yte.tolist())
                    oof_store[key]["pred"].extend(pred.tolist())
                    # Posting identity, so confidence intervals can resample
                    # postings rather than predictions. See bootstrap_ci.
                    oof_store[key]["posting"].extend(te_df.index.tolist())
                    if score is not None:
                        oof_store[key]["score"].extend(np.asarray(score).tolist())
        if not quiet:
            print(f"  repeat {rep + 1}/{N_REPEATS} done ({cv_name})")

    res = pd.DataFrame(rows)
    if not quiet:
        res.to_csv(RESULTS / "e1_cv_folds.csv", index=False)

    # aggregate with bootstrap CIs computed on pooled out-of-fold predictions
    summary = []
    for (view, mname), d in oof_store.items():
        yt, yp = np.array(d["y"]), np.array(d["pred"])
        clusters = np.array(d["posting"]) if d.get("posting") else None
        m = metrics(yt, yp, np.array(d["score"]) if d["score"] else None)
        for metric_name, fn in [
            ("accuracy", accuracy_score),
            ("balanced_accuracy", balanced_accuracy_score),
            ("macro_f1", lambda a, b: f1_score(a, b, average="macro", zero_division=0)),
            ("mcc", matthews_corrcoef),
        ]:
            # Posting-clustered: the same posting is re-predicted across repeats,
            # so predictions are not independent observations.
            lo, hi = bootstrap_ci(yt, yp, fn, clusters=clusters)
            m[f"{metric_name}_ci_lo"], m[f"{metric_name}_ci_hi"] = lo, hi
            lo_n, hi_n = bootstrap_ci(yt, yp, fn)
            m[f"{metric_name}_ci_lo_naive"] = lo_n
            m[f"{metric_name}_ci_hi_naive"] = hi_n
        m.update({"view": view, "model": mname, "n_oof": len(yt)})
        summary.append(m)

    s = pd.DataFrame(summary).sort_values("mcc", ascending=False)
    if quiet:
        return s, oof_store
    s.to_csv(RESULTS / "e1_summary.csv", index=False)

    print("\n  pooled out-of-fold results (sorted by MCC)")
    print(f"  {'view':<12}{'model':<10}{'acc':>7}{'bal.acc':>9}{'macroF1':>9}"
          f"{'MCC':>7}  {'MCC 95% CI':>18}")
    for _, r in s.iterrows():
        print(f"  {r['view']:<12}{r['model']:<10}{r['accuracy']:>7.3f}"
              f"{r['balanced_accuracy']:>9.3f}{r['macro_f1']:>9.3f}{r['mcc']:>7.3f}"
              f"  [{r['mcc_ci_lo']:+.3f}, {r['mcc_ci_hi']:+.3f}]")
    return s, oof_store


# --------------------------------------------------------------------------
# E2 -- label-validity checks
# --------------------------------------------------------------------------

def run_e2(summary, corroborated):
    """(a) the leakage negative control, (b) the corroborated-subset re-estimate."""
    print("\n" + "=" * 78)
    print("E2  Label-validity checks")
    print("=" * 78)
    out = []

    # (a) leakage negative control: title view vs title-masked view
    leaky = summary[(summary.view == "title") & (summary.model == "xgboost")]
    clean = summary[(summary.view == "body+esco") & (summary.model == "xgboost")]
    if len(leaky) and len(clean):
        l, c = leaky.iloc[0], clean.iloc[0]
        print("  (a) leakage negative control")
        print(f"      title view (label source visible) : acc={l['accuracy']:.3f} "
              f"MCC={l['mcc']:.3f}")
        print(f"      body+esco  (title masked)         : acc={c['accuracy']:.3f} "
              f"MCC={c['mcc']:.3f}")
        print(f"      inflation attributable to leakage : "
              f"{l['accuracy'] - c['accuracy']:+.3f} accuracy, "
              f"{l['mcc'] - c['mcc']:+.3f} MCC")
        out.append({"check": "leakage_control",
                    "title_accuracy": float(l["accuracy"]), "title_mcc": float(l["mcc"]),
                    "masked_accuracy": float(c["accuracy"]), "masked_mcc": float(c["mcc"]),
                    "accuracy_inflation": float(l["accuracy"] - c["accuracy"]),
                    "mcc_inflation": float(l["mcc"] - c["mcc"])})

    # (b) corroborated subset
    print("\n  (b) corroborated subset (title label supported by ESCO skill evidence)")
    if len(corroborated) < 30 or corroborated.label.nunique() < 2:
        print(f"      only {len(corroborated)} rows / "
              f"{corroborated.label.nunique()} class(es) — not evaluated")
        out.append({"check": "corroborated_subset", "n": len(corroborated),
                    "status": "insufficient_data"})
    else:
        s, _ = run_e1(corroborated, quiet=True)
        row = s[(s.view == "body+esco") & (s.model == "xgboost")]
        if len(row):
            r = row.iloc[0]
            print(f"      n={len(corroborated)}  acc={r['accuracy']:.3f} "
                  f"bal.acc={r['balanced_accuracy']:.3f} MCC={r['mcc']:.3f}")
            out.append({"check": "corroborated_subset", "n": len(corroborated),
                        "accuracy": float(r["accuracy"]), "mcc": float(r["mcc"]),
                        "balanced_accuracy": float(r["balanced_accuracy"]),
                        "status": "ok"})

    pd.DataFrame(out).to_csv(RESULTS / "e2_label_validity.csv", index=False)
    return out


# --------------------------------------------------------------------------
# E3 -- abstention / coverage
# --------------------------------------------------------------------------

def run_e3(oof_store, best_view):
    print("\n" + "=" * 78)
    print("E3  Abstention: accuracy as a function of coverage")
    print("=" * 78)
    d = oof_store.get((best_view, "xgboost"))
    if not d or not d["score"]:
        print("  no scored predictions available")
        return []
    yt = np.array(d["y"])
    yp = np.array(d["pred"])
    sc = np.array(d["score"])
    conf = np.abs(sc - 0.5) * 2                     # 0 at the boundary, 1 at the extremes
    order = np.argsort(-conf)
    rows = []
    for cov in [1.0, 0.95, 0.9, 0.8, 0.7, 0.6, 0.5]:
        k = max(int(round(cov * len(yt))), 2)
        idx = order[:k]
        rows.append({"coverage": cov, "n": k,
                     "accuracy": accuracy_score(yt[idx], yp[idx]),
                     "balanced_accuracy": balanced_accuracy_score(yt[idx], yp[idx])
                     if len(set(yt[idx])) > 1 else float("nan"),
                     "min_confidence": float(conf[idx].min())})
        print(f"  coverage {cov:>4.0%}  n={k:<5} accuracy={rows[-1]['accuracy']:.3f}"
              f"  (abstain below confidence {rows[-1]['min_confidence']:.3f})")
    pd.DataFrame(rows).to_csv(RESULTS / "e3_abstention.csv", index=False)
    return rows


# --------------------------------------------------------------------------
# E4 -- interpretability
# --------------------------------------------------------------------------

def run_e4(df, view="body+esco", top_k=30):
    print("\n" + "=" * 78)
    print(f"E4  Feature importance ({view})")
    print("=" * 78)
    views = build_views(df)
    X, _, names = views[view]
    y = df.label.values
    n_pos = (y == POSITIVE).sum()
    spw = (len(y) - n_pos) / max(n_pos, 1)
    model = make_models(spw)["xgboost"]
    model.fit(X, y)

    gain = model.feature_importances_
    idx = np.argsort(-gain)[:top_k]
    rows = []
    for i in idx:
        if gain[i] <= 0:
            continue
        # direction: mean feature value among 252 postings minus among 251
        col = X[:, i].toarray().ravel()
        lean = col[y == POSITIVE].mean() - col[y != POSITIVE].mean()
        rows.append({"feature": names[i], "gain": float(gain[i]),
                     "leans_toward": "252" if lean > 0 else "251",
                     "mean_diff_252_minus_251": float(lean)})
    imp = pd.DataFrame(rows)
    imp.to_csv(RESULTS / "e4_feature_importance.csv", index=False)
    for _, r in imp.head(25).iterrows():
        print(f"  {r['gain']:.4f}  ->{r['leans_toward']}  {r['feature']}")
    return imp


# --------------------------------------------------------------------------
# E5 -- statistical power
# --------------------------------------------------------------------------

def run_e5(labelled, oof_store, best_view):
    """How large a corpus would this design actually need?

    A null result on a small sample is only interpretable next to the sample
    size that would have been required to detect an effect worth detecting.
    Two things are reported:

    (a) A learning curve: the headline configuration re-fitted on nested
        subsamples of the available data, which shows whether performance is
        rising with n (under-powered but learnable) or flat (the features
        carry no signal at any n reachable by this design).
    (b) The n required for a two-sided binomial test to separate a target
        accuracy from the majority-class rate at 80% power, alpha = 0.05.
    """
    print("\n" + "=" * 78)
    print("E5  Statistical power")
    print("=" * 78)

    y = labelled.label.values
    maj = max((y == c).mean() for c in set(y))
    rows = []

    # (a) learning curve
    rng = np.random.default_rng(SEED)
    fractions = [0.4, 0.6, 0.8, 1.0]
    for frac in fractions:
        n = max(int(round(frac * len(labelled))), 12)
        accs = []
        for rep in range(5):
            idx = rng.choice(len(labelled), n, replace=False)
            sub = labelled.iloc[idx].reset_index(drop=True)
            if sub.label.nunique() < 2:
                continue
            try:
                cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=SEED + rep)
                preds, trues = [], []
                for tr, te in cv.split(np.zeros(len(sub)), sub.label.values):
                    views = build_views(sub.iloc[tr], sub.iloc[te])
                    Xtr, Xte, _ = views[best_view]
                    ytr = sub.label.values[tr]
                    n_pos = (ytr == POSITIVE).sum()
                    spw = (len(ytr) - n_pos) / max(n_pos, 1)
                    m = make_models(spw)["xgboost"]
                    m.fit(Xtr, ytr)
                    preds.extend(m.predict(Xte))
                    trues.extend(sub.label.values[te])
                accs.append(accuracy_score(trues, preds))
            except Exception:
                continue
        if accs:
            rows.append({"kind": "learning_curve", "n": n,
                         "mean_accuracy": float(np.mean(accs)),
                         "sd_accuracy": float(np.std(accs))})
            print(f"  n={n:<4} accuracy={np.mean(accs):.3f} (sd {np.std(accs):.3f})")

    # (b) required n
    from math import ceil
    try:
        from scipy.stats import norm
        z_a, z_b = norm.ppf(1 - 0.05 / 2), norm.ppf(0.80)
        print(f"\n  majority-class rate on this corpus: {maj:.3f}")
        print("  n required to show accuracy exceeds the majority rate "
              "(two-sided, alpha=0.05, power=0.80):")
        # The grid extends BELOW 0.70 deliberately. The comparable literature
        # says 0.70 at ISCO unit-group level is probably not reachable at any n
        # this study can attain: Anand & Chowdhary (arXiv:2511.23057) hand-
        # labelled 8,511 job ads and report 44-61% accuracy at Level 4, the same
        # granularity as 251 vs 252. Rolland et al. (2023) find expert HUMAN
        # coders agree at only kappa 0.40-0.56 at that level.
        #
        # Quoting a 0.70 requirement therefore sets a target the field does not
        # meet with 190x more data, which makes the study look further from
        # success than it is. The defensible target for this design is beating
        # the majority rate with an interval excluding zero — the 0.60-0.65
        # band. See docs/literature_review_applied.md §1.2.
        for target in [0.60, 0.62, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]:
            if target <= maj:
                continue
            p0, p1 = maj, target
            pbar = (p0 + p1) / 2
            num = (z_a * np.sqrt(2 * pbar * (1 - pbar))
                   + z_b * np.sqrt(p0 * (1 - p0) + p1 * (1 - p1))) ** 2
            n_req = ceil(num / (p1 - p0) ** 2)
            rows.append({"kind": "required_n", "target_accuracy": target,
                         "majority_rate": float(maj), "n_required": int(n_req)})
            print(f"    accuracy {target:.2f}  ->  n = {n_req}")
    except Exception as e:
        print(f"  power calculation unavailable: {e}")

    pd.DataFrame(rows).to_csv(RESULTS / "e5_power.csv", index=False)
    return rows


def gazetteer_baseline(df):
    """The labelling rule itself, scored as a classifier. XGBoost must beat this."""
    ev, _ = build_title_evidence()
    A = TitleLabeller(ev)
    pred, yt = [], []
    for r in df.itertuples():
        out = A.label(r.job_title)
        pred.append(out["label"] or "251")        # forced choice: majority class
        yt.append(r.label)
    m = metrics(yt, pred)
    m["model"] = "esco_gazetteer_rule"
    m["view"] = "title(rule)"
    return m


# Views that cannot see the job title. The labels are title-derived, so any view
# containing the title is contaminated and cannot be compared on equal terms.
LEAKAGE_FREE_VIEWS = ["body", "esco", "spans", "body_svd",
                      "body+esco", "spans+esco", "svd+esco"]


def report_leakage_free_grid(summary):
    """Report every leakage-free view x model, and name the best — as EXPLORATORY.

    The headline configuration stays pre-registered as body+esco/xgboost. Nothing
    here is allowed to change it, and that restraint is the point: choosing the
    headline after seeing which configuration scored best is precisely the
    optimistic bias this study exists to avoid. The circularity of the original
    proposal was a version of the same error.

    So the grid is reported and labelled exploratory. If a configuration here
    beats the headline, that is a hypothesis for the next corpus to test, not a
    result to promote. Any promotion must be pre-registered before the data that
    would confirm it is collected.
    """
    rows = summary[summary.view.isin(LEAKAGE_FREE_VIEWS)
                   & (summary.model != "majority")]
    if not len(rows):
        return {}

    print("\n" + "=" * 78)
    print("Leakage-free view x model grid  (EXPLORATORY — does not set the headline)")
    print("=" * 78)
    print(f"  {'view':<12}{'model':<10}{'acc':>7}{'bal.acc':>9}{'MCC':>8}"
          f"{'features':>10}  {'MCC 95% CI':>18}")
    for _, r in rows.sort_values("mcc", ascending=False).iterrows():
        print(f"  {r['view']:<12}{r['model']:<10}{r['accuracy']:>7.3f}"
              f"{r['balanced_accuracy']:>9.3f}{r['mcc']:>8.3f}{'':>10}"
              f"  [{r['mcc_ci_lo']:+.3f}, {r['mcc_ci_hi']:+.3f}]")

    top = rows.sort_values("mcc", ascending=False).iloc[0]
    beats_zero = top["mcc_ci_lo"] > 0
    print(f"\n  best leakage-free: {top['view']}/{top['model']} "
          f"MCC={top['mcc']:.3f} [{top['mcc_ci_lo']:+.3f}, {top['mcc_ci_hi']:+.3f}]")
    print(f"  MCC interval excludes zero: {'YES' if beats_zero else 'NO'}"
          + ("" if beats_zero else "  -- still indistinguishable from chance"))
    print("  NOTE: exploratory. The headline remains body+esco/xgboost as "
          "pre-registered.")

    return {
        "note": ("Exploratory grid over leakage-free views. Does NOT set the "
                 "headline, which stays pre-registered as body+esco/xgboost. "
                 "Selecting a headline post hoc would reintroduce the optimistic "
                 "bias this design exists to avoid."),
        "best_view": str(top["view"]),
        "best_model": str(top["model"]),
        "best_mcc": float(top["mcc"]),
        "best_mcc_ci": [float(top["mcc_ci_lo"]), float(top["mcc_ci_hi"])],
        "best_accuracy": float(top["accuracy"]),
        "mcc_interval_excludes_zero": bool(beats_zero),
        "all": [{"view": str(r["view"]), "model": str(r["model"]),
                 "accuracy": float(r["accuracy"]), "mcc": float(r["mcc"]),
                 "mcc_ci_lo": float(r["mcc_ci_lo"]),
                 "mcc_ci_hi": float(r["mcc_ci_hi"])}
                for _, r in rows.sort_values("mcc", ascending=False).iterrows()],
    }


def main():
    # The corpus grows every morning and nothing downstream reruns on its own,
    # so a stale dataset.csv would model yesterday's n while printing it as
    # today's. See freshness.py; --allow-stale opts out deliberately.
    assert_dataset_fresh()

    # `label` must be read as text. With NaNs present pandas infers float64 and
    # turns "251" into 251.0, which then fails to compare against the string
    # class names used everywhere else.
    df = pd.read_csv(PROC / "dataset.csv", dtype={"label": "string"})
    df["body"] = df.body.fillna("")
    df["label"] = df.label.astype("object").where(df.label.notna(), None)
    labelled = df[df.label.notna()].copy()
    labelled["label"] = labelled.label.astype(str).str.replace(r"\.0$", "", regex=True)
    labelled = labelled.reset_index(drop=True)
    corroborated = labelled[
        labelled.label_source == "title_label_body_agreed"].reset_index(drop=True)

    print(f"dataset          : {len(df)} in-scope postings")
    print(f"labelled         : {len(labelled)}  {labelled.label.value_counts().to_dict()}")
    print(f"employers        : {labelled.board_token.nunique()}")
    print(f"corroborated by B: {len(corroborated)}")
    print("label provenance :", labelled.label_source.value_counts().to_dict())

    if len(labelled) < 40:
        print("\n!! labelled set is very small; treat every interval as indicative")

    rule = gazetteer_baseline(labelled)
    print(f"\nESCO gazetteer rule (the labelling rule itself, scored on its own "
          f"labels): acc={rule['accuracy']:.3f} MCC={rule['mcc']:.3f}")
    print("  -- this is near-perfect by construction and is reported only to make "
          "the circularity explicit")

    summary, oof = run_e1(labelled)
    xgb_rows = summary[summary.model == "xgboost"]
    # the headline configuration is the leakage-free one, not the best-scoring one
    best = "body+esco" if "body+esco" in set(xgb_rows.view) else (
        xgb_rows.iloc[0]["view"] if len(xgb_rows) else "body+esco")

    run_e2(summary, corroborated)
    run_e3(oof, best)
    imp = run_e4(labelled, view=best)
    run_e5(labelled, oof, best)

    d = oof.get((best, "xgboost"))
    cm = confusion_matrix(d["y"], d["pred"], labels=["251", "252"]) if d else np.zeros((2, 2), int)
    headline = summary[(summary.view == best) & (summary.model == "xgboost")]
    (RESULTS / "best_config.json").write_text(json.dumps({
        "headline_view": best,
        "headline_rationale": ("body text with the job title masked, plus ESCO skill "
                               "features; chosen because the labels are title-derived, "
                               "so any view containing the title is contaminated"),
        "model": "xgboost", "seed": SEED,
        "n_repeats": N_REPEATS, "n_splits": N_SPLITS,
        "n_labelled": int(len(labelled)),
        "n_employers": int(labelled.board_token.nunique()),
        "class_balance": {k: int(v) for k, v in labelled.label.value_counts().items()},
        "majority_class_rate": float(labelled.label.value_counts(normalize=True).max()),
        "headline_metrics": ({k: (float(v) if isinstance(v, (int, float, np.floating)) else v)
                              for k, v in headline.iloc[0].to_dict().items()}
                             if len(headline) else {}),
        "confusion_matrix_labels": ["251", "252"],
        "confusion_matrix": cm.tolist(),
        "gazetteer_rule_baseline": {k: (float(v) if isinstance(v, (int, float, np.floating)) else v)
                                    for k, v in rule.items()},
        "exploratory_best_leakage_free": report_leakage_free_grid(summary),
    }, indent=2), encoding="utf-8")
    print(f"\nconfusion matrix ({best}, xgboost, pooled OOF):\n{cm}")
    print(f"\nresults -> {RESULTS}")


if __name__ == "__main__":
    main()
