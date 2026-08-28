"""
features.py — Three feature views, kept separable so the ablation is honest.

VIEW_TITLE  TF-IDF over the normalised job title (word 1-2 grams plus
            character 3-5 grams, which absorb the spelling variation typical of
            employer-written titles: "back-end"/"backend", ".NET"/"dotnet").

VIEW_BODY   TF-IDF over the description/duties/qualifications with every
            occurrence of the job title masked out.

VIEW_ESCO   Taxonomy features rather than free text: for each ESCO skill
            matched in the body, an indicator; plus aggregate counts and the
            summed log-odds. These are the "ESCO-based skill features" the
            study is named for, and they are the only view whose columns carry
            a meaning outside this dataset -- an important property when the
            feature-importance table is interpreted in Chapter 4.

Keeping the views separable is what makes it possible to ask whether the model
has learnt anything beyond the surface cue that produced its own labels. See
model.py for the cross-source test that exploits this.
"""

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer

sys.path.insert(0, str(Path(__file__).resolve().parent))
from label import BodyLabeller, build_skill_evidence, normalise_title  # noqa: E402


class EscoSkillFeaturizer:
    """Binary ESCO-skill indicators + aggregates, matched on the masked body."""

    def __init__(self, min_document_frequency=3):
        self.ev, self.src = build_skill_evidence()
        self.matcher = BodyLabeller(self.ev)
        self.min_df = min_document_frequency
        self.columns_ = []

    def _match(self, body, title):
        text = BodyLabeller.mask_title((body or "").lower(), title)
        hits = {}
        for m in self.matcher.rx.finditer(text):
            form = m.group(1)
            lo, uri = self.ev[form]
            hits[uri] = lo                      # one count per ESCO concept
        return hits

    def fit_transform(self, bodies, titles):
        all_hits = [self._match(b, t) for b, t in zip(bodies, titles)]
        df_count = {}
        for h in all_hits:
            for uri in h:
                df_count[uri] = df_count.get(uri, 0) + 1
        self.columns_ = sorted(u for u, c in df_count.items() if c >= self.min_df)
        return self._build(all_hits), all_hits

    def transform(self, bodies, titles):
        all_hits = [self._match(b, t) for b, t in zip(bodies, titles)]
        return self._build(all_hits)

    def _build(self, all_hits):
        idx = {u: i for i, u in enumerate(self.columns_)}
        n, m = len(all_hits), len(self.columns_)
        X = np.zeros((n, m + 4), dtype=np.float32)
        for i, h in enumerate(all_hits):
            pos = neg = 0
            total = 0.0
            for uri, lo in h.items():
                j = idx.get(uri)
                if j is not None:
                    X[i, j] = 1.0
                total += lo
                pos += lo > 0
                neg += lo < 0
            # Aggregates survive even when an individual skill is too rare to
            # get its own column, so sparse evidence is not thrown away.
            X[i, m + 0] = pos
            X[i, m + 1] = neg
            X[i, m + 2] = total
            X[i, m + 3] = total / np.sqrt(len(h)) if h else 0.0
        return sparse.csr_matrix(X)

    def feature_names(self):
        short = [u.rsplit("/", 1)[-1][:48] for u in self.columns_]
        return ([f"esco::{s}" for s in short] +
                ["esco::n_skills_leaning_251", "esco::n_skills_leaning_252",
                 "esco::sum_log_odds", "esco::norm_log_odds"])


def mask_title_series(bodies, titles):
    return [BodyLabeller.mask_title((b or "").lower(), t)
            for b, t in zip(bodies, titles)]


# --- occupation-relevant span extraction ------------------------------------
#
# Two independent findings motivate this view. Rolland et al. (2023) report that
# longer job descriptions *decrease* coding reliability when the extra text does
# not correspond to occupational definitions; Zhang et al. (ESCOXLM-R, 2023)
# find their model performs better on short spans, because ESCO itself encodes
# information at the level of short skill and occupation titles.
#
# Philippine IT-BPM postings are a strong case for this. A typical body carries
# company marketing, benefits, EEO boilerplate and contact-centre copy that has
# nothing to do with whether the role is 251 or 252. The full-body view drowns
# the occupational signal in it.
#
# So this view keeps only sentences that carry occupational evidence: those
# containing an ESCO skill surface form, or a requirement cue ("experience with",
# "proficiency in", "responsible for"). Everything else is dropped.
#
# It is a VIEW, not a replacement — build_views still returns the full body view
# so the comparison is reported rather than assumed.

# The cue list is STRUCTURAL ONLY, and that restriction is the result of an
# ablation, not a stylistic preference.
#
# The first version of this list also contained the verbs develop*, design*,
# maintain*, administer*, configure*, implement*, troubleshoot* and deploy*. It
# scored MCC 0.518 against 0.427 for the unextracted body, and looked like a
# clear confirmation of the literature.
#
# It was not. Ablating the list (2026-08-26) showed the reverse:
#
#     full body, no extraction .................. MCC 0.427
#     spans, ESCO-skill sentences only .......... MCC 0.288
#     spans, structural cues only ............... MCC 0.242
#     spans, structural cues + ESCO skills ...... MCC 0.184
#     spans, first list (with the verbs) ........ MCC 0.518
#
# Span extraction HURTS on this corpus. The entire apparent gain came from the
# verb list, which is a hand-built lexicon of terms that distinguish software
# development (develop, design, implement) from infrastructure administration
# (administer, configure, troubleshoot, deploy) — the 251/252 boundary itself.
# That is a rule-based classifier smuggled into preprocessing, and reporting its
# output as "span extraction improves performance" would have been false.
#
# The verbs are therefore removed. The view is kept, with structural cues only,
# and reported as a NEGATIVE result: Rolland et al. (2023) and ESCOXLM-R both
# find shorter occupation-relevant text helps, and on this corpus it does not.
# A failed replication, honestly reported, is worth more than a confirmation
# manufactured by the researcher's own priors.
_REQUIREMENT_CUES = re.compile(
    r"(?i)\b(?:experience (?:with|in|using)|proficien\w+ (?:with|in)|"
    r"knowledge of|familiar\w* with|skilled in|expertise in|background in|"
    r"responsible for|you will|duties include|responsibilities include|"
    r"requirements?|qualifications?|must have|should have|ability to|"
    r"hands[- ]on|working with)\b")

_SENT_SPLIT = re.compile(r"(?<=[.!?;:])\s+|\n+|•")


def extract_occupational_spans(masked_body: str, matcher=None, max_sents=40):
    """Keep only sentences carrying occupational evidence.

    Falls back to the whole text when nothing matches, so a posting is never
    reduced to an empty document — an empty row would silently become a
    majority-class prediction rather than an honest one.
    """
    if not masked_body:
        return ""
    sents = [s.strip() for s in _SENT_SPLIT.split(masked_body) if s and s.strip()]
    kept = []
    for s in sents:
        if len(s) < 12:
            continue
        has_skill = bool(matcher.rx.search(s)) if matcher is not None else False
        if has_skill or _REQUIREMENT_CUES.search(s):
            kept.append(s)
        if len(kept) >= max_sents:
            break
    return " ".join(kept) if kept else masked_body


def build_views(train_df, test_df=None, esco_min_df=3):
    """Return dict of view name -> (X_train, X_test, feature_names)."""
    tr_titles = train_df.job_title.fillna("").tolist()
    tr_bodies = train_df.body.fillna("").tolist()
    te_titles = test_df.job_title.fillna("").tolist() if test_df is not None else []
    te_bodies = test_df.body.fillna("").tolist() if test_df is not None else []

    views = {}

    # --- title view ---------------------------------------------------------
    tr_nt = [normalise_title(t) for t in tr_titles]
    te_nt = [normalise_title(t) for t in te_titles]
    w = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
    c = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2,
                        sublinear_tf=True)
    Xw, Xc = w.fit_transform(tr_nt), c.fit_transform(tr_nt)
    names = ([f"title_w::{n}" for n in w.get_feature_names_out()] +
             [f"title_c::{n}" for n in c.get_feature_names_out()])
    Xtr = sparse.hstack([Xw, Xc]).tocsr()
    Xte = (sparse.hstack([w.transform(te_nt), c.transform(te_nt)]).tocsr()
           if test_df is not None else None)
    views["title"] = (Xtr, Xte, names)

    # --- body view (title masked) ------------------------------------------
    tr_masked = mask_title_series(tr_bodies, tr_titles)
    te_masked = mask_title_series(te_bodies, te_titles)
    b = TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=30000,
                        sublinear_tf=True, stop_words="english")
    Xtr_b = b.fit_transform(tr_masked)
    Xte_b = b.transform(te_masked) if test_df is not None else None
    views["body"] = (Xtr_b, Xte_b, [f"body::{n}" for n in b.get_feature_names_out()])

    # --- ESCO skill view ----------------------------------------------------
    f = EscoSkillFeaturizer(min_document_frequency=esco_min_df)
    Xtr_e, _ = f.fit_transform(tr_bodies, tr_titles)
    Xte_e = f.transform(te_bodies, te_titles) if test_df is not None else None
    views["esco"] = (Xtr_e, Xte_e, f.feature_names())

    # --- span view: occupation-relevant sentences only -----------------------
    tr_spans = [extract_occupational_spans(m, f.matcher) for m in tr_masked]
    te_spans = [extract_occupational_spans(m, f.matcher) for m in te_masked]
    sp = TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=30000,
                         sublinear_tf=True, stop_words="english")
    Xtr_sp = sp.fit_transform(tr_spans)
    Xte_sp = sp.transform(te_spans) if test_df is not None else None
    views["spans"] = (Xtr_sp, Xte_sp,
                      [f"span::{n}" for n in sp.get_feature_names_out()])

    # --- SVD-reduced body view ----------------------------------------------
    #
    # The headline view builds up to 30,000 TF-IDF columns from 45 observations —
    # roughly 650 features per row. That is a pathological p>>n regime and it is
    # the most likely single reason the model does not learn. TruncatedSVD is
    # fitted on the TRAINING fold only and applied to the test fold, so no test
    # information reaches the projection.
    #
    # n_components is capped below the training-fold row count; with n=45 and
    # 5-fold CV a fold holds ~36 rows, so the cap binds and the projection lands
    # at ~24 dense dimensions instead of 30,000.
    n_comp = max(2, min(40, Xtr_b.shape[0] - 1, Xtr_b.shape[1] - 1))
    try:
        from sklearn.decomposition import TruncatedSVD
        svd = TruncatedSVD(n_components=n_comp, random_state=20260517)
        Xtr_sv = sparse.csr_matrix(svd.fit_transform(Xtr_b))
        Xte_sv = (sparse.csr_matrix(svd.transform(Xte_b))
                  if test_df is not None else None)
        views["body_svd"] = (Xtr_sv, Xte_sv,
                             [f"svd::c{i:02d}" for i in range(n_comp)])
    except Exception:
        # Never let a decomposition failure take down the whole run; the view is
        # simply absent and model.py skips it.
        pass

    # --- combinations -------------------------------------------------------
    def combine(keys):
        tr = sparse.hstack([views[k][0] for k in keys]).tocsr()
        te = (sparse.hstack([views[k][1] for k in keys]).tocsr()
              if test_df is not None else None)
        nm = [n for k in keys for n in views[k][2]]
        return tr, te, nm

    views["body+esco"] = combine(["body", "esco"])
    views["title+esco"] = combine(["title", "esco"])
    views["all"] = combine(["title", "body", "esco"])

    # Literature-motivated candidates, all title-masked and therefore
    # leakage-free on the same terms as the current headline view.
    views["spans+esco"] = combine(["spans", "esco"])
    if "body_svd" in views:
        views["svd+esco"] = combine(["body_svd", "esco"])
    return views


if __name__ == "__main__":
    ROOT = Path(__file__).resolve().parent.parent
    df = pd.read_csv(ROOT / "data" / "processed" / "dataset.csv")
    df = df[df.label.notna()]
    v = build_views(df)
    for k, (X, _, n) in v.items():
        print(f"{k:12} {X.shape[0]:>5} x {X.shape[1]:<7} features, "
              f"density={X.nnz / (X.shape[0] * X.shape[1]):.4f}")
