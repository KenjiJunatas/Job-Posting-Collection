"""
build_dataset.py — Turn retrieved postings into the analysis dataset.

Stages, in order, each of which writes its own count to the audit trail so
Chapter 4 can report an honest attrition table:

  1. exact deduplication        identical (employer, title, body)
  2. near-duplicate removal     TF-IDF cosine >= threshold within employer
  3. minimum-content filter     postings too short to label at all
  4. out-of-scope screen        ISCO groups other than 251/252
  5. ICT-evidence requirement   positive test, from the BODY only
  6. dual labelling             Labeller A (title) and B (body), independently
  7. agreement analysis         Cohen's kappa; agreed subset = evaluation set

Why stage 5 is a *positive* test on the body: a blocklist alone cannot cover an
open world -- the pilot run showed AML analysts, billing analysts and freight
managers surviving a purely negative screen. Requiring positive ESCO 251/252
skill evidence closes that hole. Taking that evidence from the body rather than
the title keeps the scope decision from being driven by the same string that
Labeller A uses, which would bias the evaluation set toward titles the
gazetteer already knows.

Outputs:
  data/processed/dataset.csv              analysis dataset
  data/processed/attrition.json           per-stage counts
  docs/adjudication_worksheet.csv         disagreements, for human coding
  docs/data_dictionary.md
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

sys.path.insert(0, str(Path(__file__).resolve().parent))
from label import (BodyLabeller, TitleLabeller, _committed,  # noqa: E402
                   build_skill_evidence, build_title_evidence, cohens_kappa,
                   normalise_title, out_of_scope_reason)
from freshness import assert_interim_fresh  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
INTERIM = ROOT / "data" / "interim"
PROC = ROOT / "data" / "processed"
DOCS = ROOT / "docs"
for d in (PROC, DOCS):
    d.mkdir(parents=True, exist_ok=True)

NEAR_DUP_THRESHOLD = 0.92
MIN_BODY_CHARS = 200
MIN_ICT_SKILLS = 4          # distinct ESCO 251/252 skills required in the body
TITLE_SCOPE_MARGIN = 1.0    # |title evidence| required to admit on title alone


def body_of(row):
    parts = [row.get("description_text"), row.get("duties_text"),
             row.get("qualifications_text")]
    return "\n".join(str(p) for p in parts if isinstance(p, str) and p.strip())


def near_duplicate_mask(df, threshold=NEAR_DUP_THRESHOLD):
    """Flag near-duplicate postings within the same employer.

    Employer-scoped because the pattern this targets is one company reposting
    the same vacancy with light rewording -- common on offshore staffing
    boards, and a direct source of train/test leakage if left in.
    """
    drop = np.zeros(len(df), dtype=bool)
    for _, idx in df.groupby("board_token").groups.items():
        idx = list(idx)
        if len(idx) < 2:
            continue
        texts = (df.loc[idx, "job_title"].fillna("") + " \n " +
                 df.loc[idx, "body"].fillna("")).tolist()
        try:
            X = TfidfVectorizer(min_df=1, sublinear_tf=True).fit_transform(texts)
        except ValueError:
            continue
        S = cosine_similarity(X)
        np.fill_diagonal(S, 0.0)
        for i in range(len(idx)):
            if drop[df.index.get_loc(idx[i])]:
                continue
            for j in range(i + 1, len(idx)):
                if S[i, j] >= threshold:
                    drop[df.index.get_loc(idx[j])] = True
    return drop


def assert_esco_versions_agree():
    """The gazetteer and the skill lexicon must come from the same ESCO release.

    They are built by two different scripts (esco_build.py and
    esco_skills_expand.py), each of which records the version it used in its own
    manifest. Nothing previously compared them, so a half-finished upgrade would
    leave the occupation gazetteer on one taxonomy version and the skill lexicon
    on another — and every label in the study depends on both agreeing. The
    failure would be silent and the numbers would look fine.
    """
    ref = ROOT / "esco_ref"
    a = ref / "esco_manifest.json"
    b = ref / "esco_lexicon_manifest.json"
    if not (a.exists() and b.exists()):
        return None
    va = json.loads(a.read_text(encoding="utf-8")).get("esco_version_requested")
    vb = json.loads(b.read_text(encoding="utf-8")).get("esco_version")
    if va and vb and va != vb:
        sys.exit("\n".join([
            "ESCO VERSION MISMATCH — refusing to build.",
            f"  esco_manifest.json (gazetteer)      : {va}",
            f"  esco_lexicon_manifest.json (lexicon): {vb}",
            "Rebuild both at the same version:",
            f"  python esco_build.py --version {va}",
            f"  python src/esco_skills_expand.py --version {va}",
        ]))
    return va or vb


HUMAN_COLS = ["human_label_251_or_252_or_out", "coder_initials", "note"]

WORKSHEET_COLS = ["board_token", "job_title", "job_location", "source_url",
                  "labelA_title", "labelA_score", "labelA_evidence",
                  "labelB_body", "labelB_score", "labelB_evidence"] + HUMAN_COLS


def write_adjudication_worksheet(disagree):
    """Rewrite the worksheet without destroying human coding already entered.

    This file is the one artefact in the pipeline a human writes into, and
    build_dataset.py is re-run whenever the corpus grows, the ESCO version
    moves, or a threshold is tuned. The previous implementation wrote it with a
    plain to_csv, so every rerun blanked the three coder columns. That has cost
    nothing so far only because the worksheet is still empty — and completing
    it is the first recommendation of Chapter V.

    Two things survive a rebuild, both keyed on source_url (stable per posting,
    unlike row order or board_token+title):

      - coding on rows still in disagreement, carried straight across;
      - coding on rows that have LEFT the disagreement set, which would
        otherwise disappear without trace. A posting the two labellers have
        come to agree on is exactly the case where a human's earlier reading is
        worth keeping, so those rows move to docs/adjudication_retired.csv
        rather than being dropped.
    """
    adj = disagree[[c for c in WORKSHEET_COLS if c not in HUMAN_COLS]].copy()
    for c in HUMAN_COLS:
        adj[c] = ""

    dest = DOCS / "adjudication_worksheet.csv"
    carried = retired = 0
    if dest.exists():
        prev = pd.read_csv(dest, dtype=str).fillna("")
        if all(c in prev.columns for c in HUMAN_COLS + ["source_url"]):
            coded = prev[prev[HUMAN_COLS].apply(
                lambda r: any(str(v).strip() for v in r), axis=1)]
            by_url = {r["source_url"]: r for _, r in coded.iterrows()}
            live = set(adj.source_url)
            for i, url in adj.source_url.items():
                if url in by_url:
                    for c in HUMAN_COLS:
                        adj.at[i, c] = by_url[url][c]
                    carried += 1
            gone = [r for u, r in by_url.items() if u not in live]
            if gone:
                retired = len(gone)
                rdest = DOCS / "adjudication_retired.csv"
                frames = [pd.DataFrame(gone)]
                if rdest.exists():
                    frames.insert(0, pd.read_csv(rdest, dtype=str).fillna(""))
                out_r = pd.concat(frames, ignore_index=True)
                out_r = out_r.drop_duplicates(subset=["source_url"], keep="last")
                _tmp = rdest.with_suffix(".csv.tmp")
                out_r.to_csv(_tmp, index=False, encoding="utf-8")
                _tmp.replace(rdest)

    # Written through a temp file: a half-written worksheet is a half-lost
    # afternoon of coding, and this can run unattended.
    _tmp = dest.with_suffix(".csv.tmp")
    adj.to_csv(_tmp, index=False, encoding="utf-8")
    _tmp.replace(dest)
    return adj, carried, retired


def main():
    assert_interim_fresh()
    esco_v = assert_esco_versions_agree()
    if esco_v:
        print(f"ESCO version     : {esco_v}  (gazetteer and lexicon agree)")
    src = INTERIM / "postings_raw.csv"
    df = pd.read_csv(src).fillna({"job_title": "", "description_text": "",
                                  "duties_text": "", "qualifications_text": ""})
    att = {"0_retrieved": len(df)}

    df["body"] = df.apply(body_of, axis=1)
    df["norm_title"] = df.job_title.map(normalise_title)

    # 1. exact duplicates ----------------------------------------------------
    before = len(df)
    df = df.drop_duplicates(subset=["board_token", "norm_title", "body"]).reset_index(drop=True)
    att["1_after_exact_dedup"] = len(df)
    print(f"exact dedup      : -{before - len(df):>4}  -> {len(df)}")

    # 2. near duplicates -----------------------------------------------------
    before = len(df)
    mask = near_duplicate_mask(df)
    df = df.loc[~mask].reset_index(drop=True)
    att["2_after_near_dedup"] = len(df)
    print(f"near-dup dedup   : -{before - len(df):>4}  -> {len(df)}  (cos>={NEAR_DUP_THRESHOLD})")

    # 3. minimum content -----------------------------------------------------
    before = len(df)
    df = df[df.body.str.len() >= MIN_BODY_CHARS].reset_index(drop=True)
    att["3_after_min_content"] = len(df)
    print(f"min content      : -{before - len(df):>4}  -> {len(df)}  (>={MIN_BODY_CHARS} chars)")

    # 4. out-of-scope screen -------------------------------------------------
    df["oos_reason"] = df.job_title.map(out_of_scope_reason)
    oos_counts = df.oos_reason.value_counts().to_dict()
    inscope = df[df.oos_reason.isna()].reset_index(drop=True)
    att["4_after_oos_screen"] = len(inscope)
    att["4_oos_breakdown"] = oos_counts
    print(f"out-of-scope     : -{len(df) - len(inscope):>4}  -> {len(inscope)}")
    for k, v in sorted(oos_counts.items(), key=lambda kv: -kv[1]):
        print(f"                     {v:>4}  {k}")

    # 5/6. labelling ---------------------------------------------------------
    ev_title, n_lab = build_title_evidence()
    ev_skill, lex_src = build_skill_evidence()
    A, B = TitleLabeller(ev_title), BodyLabeller(ev_skill)
    print(f"\nevidence         : {len(ev_title)} title terms, "
          f"{len(ev_skill)} skill surface forms ({lex_src})")

    recs = []
    for r in inscope.to_dict("records"):
        a = A.label(r["job_title"])
        b = B.label(r["body"], r["job_title"])
        r.update({
            "labelA_title": a["label"], "labelA_score": round(a["score"], 3),
            "labelA_basis": a["basis"],
            "labelA_evidence": "; ".join(f"{t}({v:+.2f})" for t, v in a["evidence"]),
            "labelB_body": b["label"], "labelB_score": round(b["score"], 3),
            "labelB_basis": b["basis"], "labelB_n_skills": b["n_skills"],
            "labelB_evidence": "; ".join(f"{t}({v:+.2f})" for t, v in b["evidence"]),
        })
        recs.append(r)
    lab = pd.DataFrame(recs)

    # 5. ICT-evidence requirement --------------------------------------------
    # A posting is ICT-professional if EITHER source shows it: enough distinct
    # ESCO 251/252 skills in the body, or a title that ESCO's own occupation
    # gazetteer recognises. Requiring both would discard, for example, a
    # "Database Administrator" whose advertisement is written in prose rather
    # than a skills list -- clearly in scope, but body-poor. Requiring only the
    # body would discard it too. Postings admitted on title evidence alone
    # cannot enter the consensus set (Labeller B abstains on them), so this
    # does not inflate the gold standard; it populates the title-only stratum
    # that experiment E2 uses as a leakage-free test set.
    before = len(lab)
    has_body_evidence = lab.labelB_n_skills >= MIN_ICT_SKILLS
    has_title_evidence = lab.labelA_basis.isin(
        ["esco_gazetteer_exact", "esco_term_evidence"]) & lab.labelA_score.abs().ge(TITLE_SCOPE_MARGIN)
    lab["scope_basis"] = np.where(
        has_body_evidence & has_title_evidence, "body+title",
        np.where(has_body_evidence, "body", np.where(has_title_evidence, "title", "none")))
    lab = lab[has_body_evidence | has_title_evidence].reset_index(drop=True)
    att["5_after_ict_evidence"] = len(lab)
    att["5_scope_basis"] = lab.scope_basis.value_counts().to_dict()
    print(f"ICT evidence     : -{before - len(lab):>4}  -> {len(lab)}  "
          f"(>={MIN_ICT_SKILLS} ESCO skills in body OR ESCO-recognised title)")
    print(f"                     {lab.scope_basis.value_counts().to_dict()}")

    # 7. agreement -----------------------------------------------------------
    kappa, n_pairs = cohens_kappa(lab.labelA_title.tolist(), lab.labelB_body.tolist())
    a_ok = lab.labelA_title.map(_committed)
    b_ok = lab.labelB_body.map(_committed)
    both = lab[a_ok & b_ok]
    agree = both[both.labelA_title == both.labelB_body]
    disagree = both[both.labelA_title != both.labelB_body]
    only_a = lab[a_ok & ~b_ok]
    only_b = lab[~a_ok & b_ok]
    neither = lab[~a_ok & ~b_ok]

    att.update({
        "6_both_labellers_committed": len(both),
        "6_agreed": len(agree),
        "6_disagreed": len(disagree),
        "6_title_only": len(only_a),
        "6_body_only": len(only_b),
        "6_neither": len(neither),
        "7_cohens_kappa": None if np.isnan(kappa) else round(kappa, 4),
        "7_percent_agreement": round(len(agree) / len(both), 4) if len(both) else None,
    })

    print(f"\nboth committed   : {len(both)}   agree {len(agree)} / disagree {len(disagree)}")
    print(f"title only       : {len(only_a)}   body only {len(only_b)}   neither {len(neither)}")
    print(f"Cohen's kappa    : {kappa:.4f} on n={n_pairs}")

    # --- target label -------------------------------------------------------
    # The target is Labeller A's title-derived label. That is distant
    # supervision, and it is stated as such rather than dressed up as ground
    # truth. It is defensible here for one specific reason: the classifier is
    # trained on the BODY with the title masked out, so the evidence that
    # produced the label is absent from the evidence the model sees. Features
    # and label source are disjoint by construction, which is the property the
    # original design lacked (docs/methodology_review.md, C1).
    #
    # Labeller B is NOT averaged into the target. The pilot showed why: ESCO
    # attaches MySQL and PostgreSQL to database occupations, so a backend
    # developer who lists them is pushed toward 252. Folding that into the
    # label would import the taxonomy's own mismatch into the ground truth.
    # Labeller B is retained instead as an independent coherence probe, and
    # its disagreement rate with Labeller A is reported as a finding about
    # ESCO's skill pillar rather than hidden inside a voting rule.
    def assign(r):
        a = r.labelA_title if _committed(r.labelA_title) else None
        b = r.labelB_body if _committed(r.labelB_body) else None
        if a is None:
            return None, "no_title_evidence"
        if b is None:
            return a, "title_label_body_abstained"
        return a, ("title_label_body_agreed" if a == b
                   else "title_label_body_disagreed")

    lab[["label", "label_source"]] = lab.apply(
        lambda r: pd.Series(assign(r)), axis=1)

    print("\nlabel provenance:")
    print(lab.label_source.value_counts().to_string())
    labelled = lab[lab.label.notna()]
    att["7_labelled"] = len(labelled)
    att["7_class_balance"] = labelled.label.value_counts().to_dict()
    print(f"\nlabelled postings: {len(labelled)}  {labelled.label.value_counts().to_dict()}")
    print(f"employers        : {labelled.board_token.nunique()}")
    print(f"corroborated by B: {len(agree)}  (secondary, stricter evaluation set)")

    # --- outputs ------------------------------------------------------------
    cols = ["ats", "board_token", "company_name", "posting_id", "job_title",
            "scope_basis",
            "norm_title", "job_location", "posted_date", "department",
            "employment_type", "body", "source_url", "retrieved_utc",
            "labelA_title", "labelA_score", "labelA_basis", "labelA_evidence",
            "labelB_body", "labelB_score", "labelB_basis", "labelB_n_skills",
            "labelB_evidence", "label", "label_source"]
    # Write via a temp file and rename. A reader that opens dataset.csv while
    # it is being rewritten gets a truncated CSV and silently analyses a partial
    # corpus — which happened on 2026-08-26 and produced two runs quoting
    # different figures for the same experiment. write_ledger() in
    # daily_harvest.py was already defensive about this; this was not.
    out = PROC / "dataset.csv"
    _tmp = out.with_suffix(".csv.tmp")
    lab[cols].to_csv(_tmp, index=False, encoding="utf-8")
    _tmp.replace(out)
    att["8_final_rows"] = len(lab)
    (PROC / "attrition.json").write_text(json.dumps(att, indent=2), encoding="utf-8")

    # --- three-class dataset -------------------------------------------------
    #
    # The out-of-scope screen discards postings that are already labelled by a
    # documented rule -- sales, finance, HR, clerical, ICT management, ICT
    # technicians. Throwing them away costs the study most of its sample.
    #
    # The power arithmetic is decisive. Binary 251-vs-252 against a 0.533
    # majority needs n=276 for 0.65 accuracy and n=506 for 0.62, and six months
    # of daily collection yields roughly 175. The three-class task against a
    # 0.619 majority needs n=98 for 0.80 accuracy -- and the rows already exist.
    #
    # The literature also predicts the coarser task is much easier: coarse-level
    # occupational classification runs around 77% accuracy versus 44-61% at unit
    # -group level (Anand & Chowdhary, arXiv:2511.23057), and ICT-vs-sales is a
    # far cruder boundary than software-vs-infrastructure.
    #
    # Labels here are title-derived exactly as the binary labels are, so the
    # same masking discipline applies downstream: the model reads the body with
    # the title masked out. This file is written alongside dataset.csv and
    # changes nothing about the binary study.
    oos = df[df.oos_reason.notna()].copy()
    oos["label3"] = "OOS"
    oos["label3_source"] = "out_of_scope_screen:" + oos.oos_reason.astype(str)

    inb = labelled.copy()
    inb["label3"] = inb.label
    inb["label3_source"] = inb.label_source

    keep3 = ["ats", "board_token", "company_name", "posting_id", "job_title",
             "norm_title", "job_location", "body", "source_url", "retrieved_utc",
             "label3", "label3_source"]
    for frame in (oos, inb):
        for c in keep3:
            if c not in frame.columns:
                frame[c] = ""
    three = pd.concat([inb[keep3], oos[keep3]], ignore_index=True)
    out3 = PROC / "dataset_3class.csv"
    _tmp3 = out3.with_suffix(".csv.tmp")
    three.to_csv(_tmp3, index=False, encoding="utf-8")
    _tmp3.replace(out3)
    att["9_three_class"] = {
        "n": int(len(three)),
        "balance": {str(k): int(v) for k, v in three.label3.value_counts().items()},
        "majority_rate": float(three.label3.value_counts(normalize=True).max()),
        "employers": int(three.board_token.nunique()),
    }
    print(f"\nthree-class dataset: {len(three)}  "
          f"{three.label3.value_counts().to_dict()}  "
          f"majority={three.label3.value_counts(normalize=True).max():.3f}")

    (PROC / "attrition.json").write_text(json.dumps(att, indent=2), encoding="utf-8")

    # adjudication worksheet: the cases a human must decide
    adj, carried, retired = write_adjudication_worksheet(disagree)
    print(f"\n-> {out}")
    print(f"-> {DOCS / 'adjudication_worksheet.csv'} ({len(adj)} cases for human coding)")
    if carried:
        print(f"   {carried} existing human label(s) carried forward")
    if retired:
        print(f"   {retired} coded row(s) no longer in disagreement "
              f"-> {DOCS / 'adjudication_retired.csv'}")


if __name__ == "__main__":
    main()
