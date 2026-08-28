"""
figures.py — Figures for Chapters 3 and 4, generated from the result files.

Nothing here re-computes a metric. Every number plotted is read from
results/*.csv or results/*.json, so a figure cannot drift away from the text
that cites it.

Outputs (PNG, 200 dpi, greyscale-safe):
  fig_attrition.png          sample attrition from retrieval to labelled set
  fig_model_comparison.png   MCC by feature view and model, with bootstrap CIs
  fig_confusion.png          confusion matrix of the headline configuration
  fig_feature_importance.png top ESCO/body features, coloured by class lean
  fig_abstention.png         accuracy against coverage
"""

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt          # noqa: E402
import numpy as np                        # noqa: E402
import pandas as pd                       # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
PROC = ROOT / "data" / "processed"
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)

# Print-safe palette: distinguishable in colour and in greyscale.
C251, C252, GREY, ACCENT = "#3b6ea5", "#c1663a", "#8a8a8a", "#2f2f2f"
plt.rcParams.update({
    "figure.dpi": 200, "savefig.dpi": 200, "font.size": 9,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.alpha": 0.25, "grid.linewidth": 0.5,
})


def fig_attrition():
    path = PROC / "attrition.json"
    if not path.exists():
        return
    a = json.loads(path.read_text(encoding="utf-8"))
    steps = [
        ("Retrieved (PH)", a.get("0_retrieved")),
        ("Exact dedup", a.get("1_after_exact_dedup")),
        ("Near-dup dedup", a.get("2_after_near_dedup")),
        ("Min content", a.get("3_after_min_content")),
        ("In ISCO 251/252 scope", a.get("4_after_oos_screen")),
        ("ESCO ICT evidence", a.get("5_after_ict_evidence")),
        ("Labelled", a.get("7_labelled")),
    ]
    steps = [(k, v) for k, v in steps if v is not None]
    labels = [k for k, _ in steps]
    vals = [v for _, v in steps]

    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    bars = ax.barh(range(len(vals)), vals, color=C251, alpha=0.85, height=0.62)
    ax.set_yticks(range(len(vals)))
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlabel("Job postings retained")
    ax.set_title("Sample attrition, retrieval to labelled dataset", loc="left")
    for i, (b, v) in enumerate(zip(bars, vals)):
        drop = "" if i == 0 else f"  (−{vals[i-1]-v})"
        ax.text(v + max(vals) * 0.012, b.get_y() + b.get_height() / 2,
                f"{v}{drop}", va="center", fontsize=8, color=ACCENT)
    ax.set_xlim(0, max(vals) * 1.20)
    fig.tight_layout()
    fig.savefig(FIG / "fig_attrition.png")
    plt.close(fig)


def fig_model_comparison():
    path = RESULTS / "e1_summary.csv"
    if not path.exists():
        return
    s = pd.read_csv(path)
    s = s[s.model != "majority"].copy()
    s["cfg"] = s.view + " / " + s.model
    s = s.sort_values("mcc")

    fig, ax = plt.subplots(figsize=(7.2, max(3.2, 0.26 * len(s))))
    ypos = np.arange(len(s))
    lo = (s.mcc - s.mcc_ci_lo).clip(lower=0)
    hi = (s.mcc_ci_hi - s.mcc).clip(lower=0)
    # The leakage-free configuration is highlighted; everything containing the
    # job title is drawn muted, because those numbers are contaminated by
    # construction and must not be read as performance.
    colors = [C251 if v.startswith("body+esco") or v.startswith("esco") or v.startswith("body")
              else GREY for v in s.cfg]
    ax.errorbar(s.mcc, ypos, xerr=[lo, hi], fmt="none", ecolor=GREY,
                elinewidth=0.9, capsize=2, alpha=0.8)
    ax.scatter(s.mcc, ypos, c=colors, s=26, zorder=3)
    ax.set_yticks(ypos)
    ax.set_yticklabels(s.cfg, fontsize=7.5)
    ax.axvline(0, color=ACCENT, lw=0.8, ls="--")
    ax.set_xlabel("Matthews correlation coefficient (pooled out-of-fold, 95% bootstrap CI)")
    ax.set_title("Model and feature-view comparison\n"
                 "grey = view contains the job title, the source of the labels",
                 loc="left", fontsize=9)
    fig.tight_layout()
    fig.savefig(FIG / "fig_model_comparison.png")
    plt.close(fig)


def fig_confusion():
    path = RESULTS / "best_config.json"
    if not path.exists():
        return
    b = json.loads(path.read_text(encoding="utf-8"))
    cm = np.array(b["confusion_matrix"], dtype=float)
    if cm.sum() == 0:
        return
    labels = b["confusion_matrix_labels"]
    norm = cm / cm.sum(axis=1, keepdims=True).clip(min=1)

    fig, ax = plt.subplots(figsize=(3.9, 3.5))
    im = ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks([0, 1], [f"pred {l}" for l in labels])
    ax.set_yticks([0, 1], [f"true {l}" for l in labels])
    for i in range(2):
        for j in range(2):
            ax.text(j, i, f"{int(cm[i, j])}\n{norm[i, j]:.0%}", ha="center",
                    va="center", fontsize=10,
                    color="white" if norm[i, j] > 0.55 else ACCENT)
    ax.set_title(f"Confusion matrix\n{b['headline_view']} / xgboost, pooled OOF",
                 loc="left", fontsize=9)
    ax.grid(False)
    fig.colorbar(im, ax=ax, shrink=0.8, label="row-normalised")
    fig.tight_layout()
    fig.savefig(FIG / "fig_confusion.png")
    plt.close(fig)


def fig_feature_importance(top_k=20):
    path = RESULTS / "e4_feature_importance.csv"
    if not path.exists():
        return
    d = pd.read_csv(path).head(top_k).iloc[::-1]
    if d.empty:
        return
    fig, ax = plt.subplots(figsize=(7.2, max(3.0, 0.26 * len(d))))
    colors = [C252 if x == "252" else C251 for x in d.leans_toward]
    ax.barh(range(len(d)), d.gain, color=colors, alpha=0.9, height=0.66)
    ax.set_yticks(range(len(d)))
    ax.set_yticklabels([f.replace("esco::", "").replace("body::", "")[:44]
                        for f in d.feature], fontsize=7.5)
    ax.set_xlabel("XGBoost gain importance")
    ax.set_title("Most informative features\n"
                 "blue = leans 251 (software & applications), "
                 "orange = leans 252 (database & network)", loc="left", fontsize=9)
    fig.tight_layout()
    fig.savefig(FIG / "fig_feature_importance.png")
    plt.close(fig)


def fig_abstention():
    path = RESULTS / "e3_abstention.csv"
    if not path.exists():
        return
    d = pd.read_csv(path).sort_values("coverage")
    fig, ax = plt.subplots(figsize=(5.2, 3.2))
    ax.plot(d.coverage * 100, d.accuracy, "o-", color=C251, lw=1.5, ms=4)
    for _, r in d.iterrows():
        ax.annotate(f"{r.accuracy:.2f}", (r.coverage * 100, r.accuracy),
                    textcoords="offset points", xytext=(0, 6),
                    fontsize=7, ha="center", color=ACCENT)
    ax.set_xlabel("Coverage (% of postings the model answers on)")
    ax.set_ylabel("Accuracy on answered postings")
    ax.set_title("Accuracy against coverage under abstention", loc="left")
    ax.set_ylim(max(0.0, d.accuracy.min() - 0.12), min(1.02, d.accuracy.max() + 0.10))
    fig.tight_layout()
    fig.savefig(FIG / "fig_abstention.png")
    plt.close(fig)


def main():
    for fn in (fig_attrition, fig_model_comparison, fig_confusion,
               fig_feature_importance, fig_abstention):
        try:
            fn()
            print(f"  {fn.__name__}")
        except Exception as e:
            print(f"  !! {fn.__name__}: {type(e).__name__}: {e}")
    print(f"figures -> {FIG}")


if __name__ == "__main__":
    main()
