"""
model_3class.py — E6: the three-class task (251 / 252 / out-of-scope).

Why this experiment exists
--------------------------
The binary 251-vs-252 study is under-powered and probably cannot be rescued by
collection alone. Against a 0.533 majority rate it needs n=276 for 0.65 accuracy
and n=506 for 0.62; six months of daily harvesting yields roughly 175 labelled
postings. Meanwhile the comparable literature says the binary target is hard in
principle, not merely under-sampled: Anand & Chowdhary (arXiv:2511.23057)
hand-labelled 8,511 job ads and reached only 44-61% accuracy at ISCO Level 4 —
the granularity of 251 vs 252 — and Rolland et al. (2023) find expert HUMAN
coders agree at only kappa 0.40-0.56 at that level.

The three-class task inverts both problems. Its rows already exist: the
out-of-scope screen discards 81 postings that a documented rule has already
labelled. Against a 0.643 majority it needs only n=98 for 0.80 accuracy, and 126
rows are available today. And the literature expects the coarser task to be much
easier — around 77% at broad level versus 44-61% at unit-group level.

This does NOT replace the binary study. The binary result stands as an honest
negative finding, and the two together make a better thesis than either alone:
*the coarse ICT-vs-non-ICT distinction is learnable and adequately powered; the
fine-grained 251-vs-252 distinction is not, and here is why.*

Method
------
Identical discipline to E1, so the two are comparable:
  - labels are title-derived, and the model reads the body with the title
    MASKED OUT, so the target is never a function of an input;
  - StratifiedGroupKFold on employer, so boilerplate shared across one
    company's postings cannot leak between folds;
  - repeated CV, pooled out-of-fold predictions, bootstrap confidence intervals;
  - fixed hyperparameters, no tuning, so no selection bias enters the estimate.

Output: results/e6_3class_summary.csv, results/e6_3class_confusion.csv
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, balanced_accuracy_score,
                             confusion_matrix, f1_score, matthews_corrcoef)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.svm import LinearSVC

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import EscoSkillFeaturizer, mask_title_series  # noqa: E402
from model import SEED, N_REPEATS, N_SPLITS, XGBStringLabels, bootstrap_ci  # noqa: E402
from freshness import assert_dataset_fresh  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)

CLASSES = ["251", "252", "OOS"]


class XGB3(XGBStringLabels):
    """XGBoost adapter widened to the three-class label set.

    _encode and predict MUST be overridden, not inherited. The binary adapter
    encodes with `y == "252"`, which silently collapses "251" and "OOS" into the
    same class 0 and makes "OOS" unpredictable — the inherited version scored
    0.189 accuracy, below random, because it could never emit the majority
    class. That is a broken adapter, not a weak model, and reporting it as a
    result would have been wrong.
    """

    _CLASSES = np.array(CLASSES)

    def __init__(self, **kw):
        super().__init__(**kw)
        self._index = {c: i for i, c in enumerate(CLASSES)}

    def _encode(self, y):
        return np.asarray([self._index[str(v)] for v in y], dtype=int)

    def predict(self, X):
        return self._CLASSES[np.asarray(self.model.predict(X)).astype(int)]


def make_models():
    return {
        "logreg": LogisticRegression(max_iter=3000, C=1.0,
                                     class_weight="balanced", random_state=SEED),
        "linsvm": LinearSVC(C=0.5, class_weight="balanced", random_state=SEED),
        "xgboost": XGB3(n_estimators=400, max_depth=4, learning_rate=0.08,
                        subsample=0.9, colsample_bytree=0.8,
                        # n_jobs=1 for exact reproducibility — see the note in
                        # model.py's make_models(); multi-threaded histogram
                        # building makes XGBoost non-deterministic even with a
                        # fixed seed.
                        random_state=SEED, n_jobs=1, eval_metric="mlogloss"),
    }


def build_views_3(train_df, test_df):
    """Leakage-free views only. The title is masked everywhere it appears."""
    tr_titles = train_df.job_title.fillna("").tolist()
    tr_bodies = train_df.body.fillna("").tolist()
    te_titles = test_df.job_title.fillna("").tolist()
    te_bodies = test_df.body.fillna("").tolist()

    tr_masked = mask_title_series(tr_bodies, tr_titles)
    te_masked = mask_title_series(te_bodies, te_titles)

    views = {}
    b = TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=30000,
                        sublinear_tf=True, stop_words="english")
    Xtr = b.fit_transform(tr_masked)
    Xte = b.transform(te_masked)
    views["body"] = (Xtr, Xte)

    # The ESCO view is carried over unchanged so the three-class result can be
    # compared with the binary one on the same feature families. Note that on
    # the binary task the ESCO features actively HURT (MCC 0.424 -> 0.138 for
    # logreg), which the documented v1.2.0 coverage gaps predict.
    f = EscoSkillFeaturizer(min_document_frequency=3)
    Xtr_e, _ = f.fit_transform(tr_bodies, tr_titles)
    Xte_e = f.transform(te_bodies, te_titles)
    views["esco"] = (Xtr_e, Xte_e)

    from scipy import sparse
    views["body+esco"] = (sparse.hstack([Xtr, Xtr_e]).tocsr(),
                          sparse.hstack([Xte, Xte_e]).tocsr())
    return views


def power_note(maj, n_have):
    from math import ceil

    from scipy.stats import norm
    za, zb = norm.ppf(1 - 0.05 / 2), norm.ppf(0.80)
    out = []
    for target in [0.70, 0.75, 0.80, 0.85, 0.90]:
        if target <= maj:
            continue
        p0, p1 = maj, target
        pbar = (p0 + p1) / 2
        num = (za * np.sqrt(2 * pbar * (1 - pbar))
               + zb * np.sqrt(p0 * (1 - p0) + p1 * (1 - p1))) ** 2
        n_req = ceil(num / (p1 - p0) ** 2)
        out.append({"target_accuracy": target, "n_required": int(n_req),
                    "achievable_now": bool(n_req <= n_have)})
    return out


def main():
    assert_dataset_fresh()
    src = PROC / "dataset_3class.csv"
    if not src.exists():
        sys.exit(f"{src} missing — run build_dataset.py first")

    df = pd.read_csv(src)
    df = df[df.label3.notna() & df.body.notna()].reset_index(drop=True)
    y = df.label3.astype(str).values
    groups = df.board_token.astype(str).values
    maj = pd.Series(y).value_counts(normalize=True).max()

    print("=" * 78)
    print("E6  Three-class task: 251 / 252 / out-of-scope")
    print("=" * 78)
    print(f"  n = {len(df)}   employers = {df.board_token.nunique()}")
    print(f"  balance: {pd.Series(y).value_counts().to_dict()}")
    print(f"  majority-class rate = {maj:.3f}")
    print("  labels are title-derived; the model reads the body with the title "
          "masked out")

    oof = {}
    for rep in range(N_REPEATS):
        cv = StratifiedGroupKFold(n_splits=N_SPLITS, shuffle=True,
                                  random_state=SEED + rep)
        for tr, te in cv.split(np.zeros(len(y)), y, groups):
            views = build_views_3(df.iloc[tr], df.iloc[te])
            for vname, (Xtr, Xte) in views.items():
                for mname, model in make_models().items():
                    try:
                        model.fit(Xtr, y[tr])
                        pred = model.predict(Xte)
                    except Exception as e:
                        print(f"    !! {vname}/{mname}: {type(e).__name__}: {e}")
                        continue
                    k = (vname, mname)
                    oof.setdefault(k, {"y": [], "pred": [], "posting": []})
                    oof[k]["y"].extend(y[te].tolist())
                    oof[k]["pred"].extend(np.asarray(pred).astype(str).tolist())
                    # Posting identity, so confidence intervals resample
                    # postings rather than predictions. See bootstrap_ci.
                    oof[k]["posting"].extend(df.index[te].tolist())
        print(f"  repeat {rep + 1}/{N_REPEATS} done")

    rows = []
    for (vname, mname), d in oof.items():
        yt, yp = np.array(d["y"]), np.array(d["pred"])
        clusters = np.array(d["posting"]) if d.get("posting") else None
        r = {
            "view": vname, "model": mname, "n_oof": len(yt),
            "accuracy": accuracy_score(yt, yp),
            "balanced_accuracy": balanced_accuracy_score(yt, yp),
            "macro_f1": f1_score(yt, yp, average="macro", zero_division=0),
            "mcc": matthews_corrcoef(yt, yp),
        }
        for nm, fn in [("accuracy", accuracy_score),
                       ("macro_f1", lambda a, b: f1_score(a, b, average="macro",
                                                          zero_division=0)),
                       ("mcc", matthews_corrcoef)]:
            # Posting-clustered: the same posting is re-predicted across
            # repeats, so predictions are not independent observations.
            lo, hi = bootstrap_ci(yt, yp, fn, clusters=clusters)
            r[f"{nm}_ci_lo"], r[f"{nm}_ci_hi"] = lo, hi
            lo_n, hi_n = bootstrap_ci(yt, yp, fn)
            r[f"{nm}_ci_lo_naive"], r[f"{nm}_ci_hi_naive"] = lo_n, hi_n
        rows.append(r)

    s = pd.DataFrame(rows).sort_values("mcc", ascending=False)
    s.to_csv(RESULTS / "e6_3class_summary.csv", index=False)

    print(f"\n  pooled out-of-fold (majority baseline = {maj:.3f})")
    print(f"  {'view':<12}{'model':<10}{'acc':>7}{'bal.acc':>9}{'macroF1':>9}"
          f"{'MCC':>7}  {'acc 95% CI':>16}")
    for _, r in s.iterrows():
        beats = "*" if r["accuracy_ci_lo"] > maj else " "
        print(f" {beats}{r['view']:<12}{r['model']:<10}{r['accuracy']:>7.3f}"
              f"{r['balanced_accuracy']:>9.3f}{r['macro_f1']:>9.3f}{r['mcc']:>7.3f}"
              f"  [{r['accuracy_ci_lo']:.3f}, {r['accuracy_ci_hi']:.3f}]")
    print("  * = accuracy confidence interval lies entirely above the majority rate")

    best = s.iloc[0]
    d = oof[(best["view"], best["model"])]
    cm = confusion_matrix(d["y"], d["pred"], labels=CLASSES)
    pd.DataFrame(cm, index=[f"true_{c}" for c in CLASSES],
                 columns=[f"pred_{c}" for c in CLASSES]).to_csv(
        RESULTS / "e6_3class_confusion.csv")

    print(f"\n  confusion matrix — {best['view']}/{best['model']} "
          f"(rows=true, cols=pred; order {CLASSES}):")
    print("   " + str(cm).replace("\n", "\n   "))

    # Where does the remaining error live? If 251-vs-252 is the hard part and
    # ICT-vs-OOS is easy, that is the study's central claim made visible in one
    # table rather than argued in prose.
    idx = {c: i for i, c in enumerate(CLASSES)}
    ict = [idx["251"], idx["252"]]
    ict_as_oos = sum(cm[i][idx["OOS"]] for i in ict)
    oos_as_ict = sum(cm[idx["OOS"]][j] for j in ict)
    confusion_251_252 = cm[idx["251"]][idx["252"]] + cm[idx["252"]][idx["251"]]
    n_ict = sum(cm[i].sum() for i in ict)
    print(f"\n  error decomposition:")
    print(f"    ICT posting misread as out-of-scope : {ict_as_oos}")
    print(f"    out-of-scope misread as ICT         : {oos_as_ict}")
    print(f"    251<->252 confusion (the hard part) : {confusion_251_252}"
          f"  ({confusion_251_252 / max(n_ict, 1):.1%} of ICT postings)")

    pw = power_note(maj, len(df))
    print(f"\n  power (n available = {len(df)}):")
    for p in pw:
        print(f"    accuracy {p['target_accuracy']:.2f} -> n = {p['n_required']}"
              + ("   ACHIEVABLE NOW" if p["achievable_now"] else ""))

    (RESULTS / "e6_3class_config.json").write_text(json.dumps({
        "task": "three-class 251/252/out-of-scope",
        "rationale": ("binary 251-vs-252 needs n=276 for 0.65 accuracy and is "
                      "reported at 44-61% with 8,511 labels in comparable work; "
                      "the three-class task needs n=98 for 0.80 and the rows "
                      "already exist"),
        "n": int(len(df)),
        "employers": int(df.board_token.nunique()),
        "class_balance": {str(k): int(v)
                          for k, v in pd.Series(y).value_counts().items()},
        "majority_class_rate": float(maj),
        "seed": SEED, "n_repeats": N_REPEATS, "n_splits": N_SPLITS,
        "best": {k: (float(v) if isinstance(v, (int, float, np.floating)) else str(v))
                 for k, v in best.to_dict().items()},
        "confusion_matrix_labels": CLASSES,
        "confusion_matrix": cm.tolist(),
        "error_decomposition": {
            "ict_as_out_of_scope": int(ict_as_oos),
            "out_of_scope_as_ict": int(oos_as_ict),
            "confusion_251_252": int(confusion_251_252),
        },
        "power": pw,
    }, indent=2), encoding="utf-8")
    print(f"\nresults -> {RESULTS}")


if __name__ == "__main__":
    main()
