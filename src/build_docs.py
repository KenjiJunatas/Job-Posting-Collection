"""
build_docs.py — Generate the appendix documents from the artefacts themselves.

Three documents the thesis needs, none of which are hand-typed, so none can
drift out of step with the pipeline:

  docs/labeling_codebook.md   the taxonomy-based codebook the proposal promised
                              in §3.3.4, generated from the pinned ESCO release
                              rather than written from memory
  docs/data_dictionary.md     every column of the analysis dataset
  docs/reproducibility.md     environment, seeds, and SHA-256 of every input
                              and output artefact
"""

import csv
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "esco_ref"
DOCS = ROOT / "docs"
PROC = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
DOCS.mkdir(exist_ok=True)


def sha256(path, limit=None):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:limit] if limit else h.hexdigest()


# ---------------------------------------------------------------- codebook

def build_codebook():
    occ = pd.read_csv(REF / "esco_occupations.csv")
    gaz = pd.read_csv(REF / "esco_gazetteer.csv")
    man = json.loads((REF / "esco_manifest.json").read_text(encoding="utf-8"))
    lex_man_path = REF / "esco_lexicon_manifest.json"
    lex_man = json.loads(lex_man_path.read_text(encoding="utf-8")) if lex_man_path.exists() else {}
    skills = pd.read_csv(REF / "esco_skill_lexicon.csv") if (REF / "esco_skill_lexicon.csv").exists() else None

    L = []
    A = L.append
    A("# Taxonomy-based labelling codebook\n")
    A("ESCO/ISCO occupational groups 251 and 252.\n")
    A(f"Generated from ESCO {man['esco_version_requested']} "
      f"(retrieved {man['retrieved']}) by `src/esco_build.py` and "
      f"`src/esco_skills_expand.py`. Licence: {man['licence']}.\n")
    A("This codebook is **generated, not written**. Section 3.3.4 of the proposal "
      "specified a hand-authored codebook; deriving it from the pinned ESCO release "
      "instead makes it reproducible, version-pinned, and free of the recall errors "
      "that hand-listing 535 occupational labels invites.\n")

    for grp, title, gloss in [
        ("251", "Software and Applications Developers and Analysts",
         "Occupations whose dominant function is designing, building, testing, "
         "documenting or analysing software and applications."),
        ("252", "Database and Network Professionals",
         "Occupations whose dominant function is designing, administering, "
         "securing or operating databases, networks, servers and infrastructure."),
    ]:
        sub = occ[occ.group == int(grp)]
        A(f"\n## ISCO-08 unit group {grp} — {title}\n")
        A(f"{gloss}\n")
        A(f"- ESCO occupations under this group: **{len(sub)}**")
        A(f"- Four-digit ISCO subgroups covered: "
          f"{', '.join(str(x) for x in sorted(sub.isco4.unique()))}")
        g = gaz[(gaz.group == grp) & (gaz.ambiguous == 0)]
        A(f"- Distinct surface labels (preferred + alternative): **{len(g)}**\n")

        A(f"\n### {grp}: ESCO occupations\n")
        A("| ESCO code | Occupation | Alt. labels | Essential skills |")
        A("|---|---|---:|---:|")
        for r in sub.sort_values("esco_code").itertuples():
            A(f"| {r.esco_code} | {r.title} | {r.n_alt} | {r.n_essential} |")

        if skills is not None:
            k = skills.drop_duplicates("skill_uri")
            lean = k.nlargest(20, "log_odds_251_over_252") if grp == "251" \
                else k.nsmallest(20, "log_odds_251_over_252")
            A(f"\n### {grp}: most discriminative ESCO skill concepts\n")
            A("Log-odds of the skill's prevalence among group-251 occupations "
              "against group-252 occupations. Larger magnitude = more discriminative.\n")
            A("| ESCO skill | Type | log-odds (251/252) |")
            A("|---|---|---:|")
            for r in lean.itertuples():
                A(f"| {r.pref_label} | {r.skill_type} | {r.log_odds_251_over_252:+.3f} |")

    A("\n## Decision rules\n")
    A("1. **Dominant work function governs.** A label is never assigned from an "
      "isolated keyword. Software developers routinely use databases; network "
      "professionals routinely write scripts.")
    A("2. **Out-of-scope screen runs first.** Postings whose dominant function "
      "falls in another ISCO group are removed before labelling, with the "
      "competing group recorded. The screened groups are: 351 (ICT operations "
      "and user-support technicians), 422/524 (clerical and customer service), "
      "243/122 (sales and marketing), 241/331/121 (finance, HR, administration), "
      "133 (ICT service management), and other major groups.")
    A("3. **Positive ICT evidence is required.** A posting must show either at "
      "least four distinct ESCO 251/252 skill concepts in its body text, or a "
      "title that the ESCO occupation gazetteer recognises. A blocklist alone "
      "cannot cover an open world.")
    A("4. **Two independent labellers.** Labeller A reads only the title; "
      "Labeller B reads only the body with the title masked. Their agreement is "
      "reported as Cohen's kappa. The target label is Labeller A's; Labeller B "
      "serves as an independent coherence probe and never votes on the target.")
    A("5. **Disagreements are escalated, not resolved by machine.** They are "
      "written to `docs/adjudication_worksheet.csv` for human coding.\n")

    A("\n## PSOC correspondence\n")
    A("The Philippine Standard Occupational Classification (PSOC) is derived from "
      "ISCO-08, so unit groups 251 and 252 carry across at the three-digit level "
      "without remapping. ESCO is used in addition to, not instead of, PSOC "
      "because PSOC publishes no skills pillar; ESCO supplies the skill, "
      "competence and knowledge concepts that the feature extraction requires, "
      "while the labels themselves remain ISCO-08 unit groups.\n")

    if lex_man:
        A("\n## Lexicon provenance\n")
        A(f"- ESCO skills walked: {lex_man.get('n_skills')}")
        A(f"- Surface forms (preferred + alternative labels): {lex_man.get('n_surface_forms')}")
        A(f"- Alternative labels: {lex_man.get('n_alternative_labels')}")
        A(f"- Retrieved: {lex_man.get('retrieved')}\n")

    (DOCS / "labeling_codebook.md").write_text("\n".join(L), encoding="utf-8")
    print(f"  labeling_codebook.md ({len(L)} lines)")


# ---------------------------------------------------------- data dictionary

COLUMN_NOTES = {
    "ats": "Applicant tracking system the posting was retrieved from (greenhouse | ashby).",
    "board_token": "Employer's board identifier on that ATS. Used as the CV grouping key.",
    "company_name": "Employer name as published by the ATS.",
    "posting_id": "Vendor's identifier for the vacancy. With `ats`, uniquely identifies a posting.",
    "job_title": "Job title exactly as published.",
    "scope_basis": "Which evidence admitted the posting to scope: body, title, or body+title.",
    "norm_title": "Title after normalisation (lowercased, seniority and employment-noise removed).",
    "job_location": "Location string as published. The Philippine-exclusivity rule is applied to this field.",
    "posted_date": "Publication timestamp where the ATS supplies one, else retrieval date.",
    "department": "Employer-assigned department/team. Documentation only; not a feature.",
    "employment_type": "Employment type where published. Documentation only; not a feature.",
    "body": "Concatenated description, duties and qualifications text, HTML stripped.",
    "source_url": "Public URL of the original posting. Provenance and verification.",
    "retrieved_utc": "UTC timestamp of retrieval.",
    "labelA_title": "Labeller A's class (251/252) from the title alone, or blank if it abstained.",
    "labelA_score": "Labeller A's signed ESCO term-evidence score. Positive leans 251.",
    "labelA_basis": "How Labeller A decided: gazetteer exact match, term evidence, or abstention reason.",
    "labelA_evidence": "Top contributing title terms with their weights.",
    "labelB_body": "Labeller B's class from the body alone with the title masked, or blank.",
    "labelB_score": "Labeller B's evidence-count-normalised ESCO skill score. Positive leans 251.",
    "labelB_basis": "How Labeller B decided, or why it abstained.",
    "labelB_n_skills": "Distinct ESCO 251/252 skill concepts matched in the body.",
    "labelB_evidence": "Top contributing ESCO skill surface forms with their weights.",
    "label": "TARGET. Labeller A's title-derived class. Distant supervision, not expert ground truth.",
    "label_source": "Provenance of the target, including whether Labeller B corroborated it.",
}


def build_data_dictionary():
    path = PROC / "dataset.csv"
    if not path.exists():
        return
    df = pd.read_csv(path)
    L = []
    A = L.append
    A("# Data dictionary — `data/processed/dataset.csv`\n")
    A(f"Rows: **{len(df)}**  ·  Columns: **{len(df.columns)}**  ·  "
      f"Employers: **{df.board_token.nunique()}**\n")
    A("One row per Philippine job posting that survived deduplication, the "
      "out-of-scope screen and the ICT-evidence requirement.\n")
    A("| Column | Type | Non-null | Distinct | Meaning |")
    A("|---|---|---:|---:|---|")
    for c in df.columns:
        A(f"| `{c}` | {df[c].dtype} | {df[c].notna().sum()} | {df[c].nunique()} | "
          f"{COLUMN_NOTES.get(c, '')} |")

    A("\n## Fields collected but deliberately excluded from the feature set\n")
    A("`company_name`, `board_token`, `job_location`, `posted_date`, `department`, "
      "`employment_type` and `source_url` are retained for documentation, "
      "deduplication, grouping and traceability. None is used as a predictive "
      "feature. Employer identity in particular would let the model memorise "
      "which company posts which kind of role rather than learn the occupational "
      "distinction, which is why it is used as the cross-validation *grouping* "
      "key instead.\n")
    (DOCS / "data_dictionary.md").write_text("\n".join(L), encoding="utf-8")
    print(f"  data_dictionary.md ({len(df.columns)} columns)")


# ------------------------------------------------------------ reproducibility

def build_reproducibility():
    import numpy, sklearn, xgboost, scipy
    L = []
    A = L.append
    A("# Reproducibility record\n")
    A(f"Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')}\n")
    A("## Environment\n")
    A(f"- Python {sys.version.split()[0]} on {platform.system()} {platform.release()}")
    A(f"- pandas {pd.__version__}")
    A(f"- numpy {numpy.__version__}")
    A(f"- scikit-learn {sklearn.__version__}")
    A(f"- xgboost {xgboost.__version__}")
    A(f"- scipy {scipy.__version__}\n")

    A("## Random seeds\n")
    A("- Global seed: `20260517`, used for the XGBoost seed, all cross-validation "
      "shuffles (offset by repeat index) and the bootstrap resampler.")
    A("- 5 repeats x 5 folds of StratifiedGroupKFold, grouped on employer.")
    A("- Bootstrap: 2000 resamples, percentile intervals.\n")

    A("## Pipeline order\n")
    for i, (script, what) in enumerate([
        ("src/compliance_check.py", "consent gate; writes docs/source_compliance_log.csv"),
        ("src/esco_build.py", "ESCO occupations, gazetteer, skill profiles"),
        ("src/esco_skills_expand.py", "ESCO skill lexicon with alternative labels"),
        ("src/discover_boards.py", "locate employer boards advertising PH vacancies"),
        ("src/collect.py", "retrieve full postings; writes verbatim snapshots"),
        ("src/build_dataset.py", "dedup, screen, label, agreement statistics"),
        ("src/model.py", "experiments E1-E4"),
        ("src/figures.py", "figures from result files"),
        ("src/build_docs.py", "this document, codebook, data dictionary"),
        ("src/build_thesis.py", "assemble the thesis document"),
    ], 1):
        A(f"{i}. `{script}` — {what}")
    A("\nTests: `python src/test_location_rule.py` (Philippine-location rule).\n")

    A("## Artefact hashes (SHA-256)\n")
    A("| Artefact | Bytes | SHA-256 (first 16) |")
    A("|---|---:|---|")
    for rel in ["esco_ref/esco_occupations.csv", "esco_ref/esco_gazetteer.csv",
                "esco_ref/esco_skill_profiles.csv", "esco_ref/esco_skill_lexicon.csv",
                "esco_ref/esco_manifest.json", "data/raw/board_registry.csv",
                "data/interim/postings_raw.csv", "data/processed/dataset.csv",
                "docs/source_compliance_log.csv", "results/e1_summary.csv",
                "results/best_config.json"]:
        p = ROOT / rel
        if p.exists():
            A(f"| `{rel}` | {p.stat().st_size:,} | `{sha256(p, 16)}` |")

    snap = ROOT / "data" / "raw" / "snapshots"
    if snap.exists():
        files = sorted(snap.glob("*.json"))
        total = sum(f.stat().st_size for f in files)
        A(f"\nVerbatim API snapshots: **{len(files)}** files, {total:,} bytes, in "
          f"`data/raw/snapshots/`. The pipeline can be re-run end to end from "
          f"these without contacting any host again.\n")

    (DOCS / "reproducibility.md").write_text("\n".join(L), encoding="utf-8")
    print("  reproducibility.md")


def main():
    build_codebook()
    build_data_dictionary()
    build_reproducibility()
    print(f"docs -> {DOCS}")


if __name__ == "__main__":
    main()
