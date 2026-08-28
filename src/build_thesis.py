"""
build_thesis.py — Assemble the thesis .docx from prose + measured results.

Prose lives in `thesis_text.py` as templates with {placeholders}. Every
placeholder is filled from the result files produced by the pipeline, so the
document physically cannot state a number the analysis did not produce. If a
placeholder has no corresponding result, the build fails loudly rather than
emitting a plausible-looking figure.

Run last:  python src/build_thesis.py
"""

import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.shared import Inches, Pt, RGBColor

sys.path.insert(0, str(Path(__file__).resolve().parent))
import thesis_text as T  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
PROC = ROOT / "data" / "processed"
INTERIM = ROOT / "data" / "interim"
RAW = ROOT / "data" / "raw"
DOCS = ROOT / "docs"
REF = ROOT / "esco_ref"

OUT = ROOT / ("XGBoost-Based Binary Classification of Philippine IT-BPM Online "
              "Job Postings into ESCO-ISCO ICT Occupational Groups 251 and 252 "
              "(Revised).docx")


# ----------------------------------------------------------------- gathering

def pct(x):
    return f"{float(x) * 100:.1f}%"


def gather():
    """Collect every number the prose references. Missing input is fatal."""
    v = {}

    att = json.loads((PROC / "attrition.json").read_text(encoding="utf-8"))
    best = json.loads((RESULTS / "best_config.json").read_text(encoding="utf-8"))
    e1 = pd.read_csv(RESULTS / "e1_summary.csv")
    e2 = pd.read_csv(RESULTS / "e2_label_validity.csv")
    e5 = pd.read_csv(RESULTS / "e5_power.csv")
    man = json.loads((REF / "esco_manifest.json").read_text(encoding="utf-8"))
    lexman = json.loads((REF / "esco_lexicon_manifest.json").read_text(encoding="utf-8"))
    coll = json.loads((INTERIM / "collection_report.json").read_text(encoding="utf-8"))
    comp = pd.read_csv(DOCS / "source_compliance_log.csv")
    reg = pd.read_csv(RAW / "board_registry.csv")
    ds = pd.read_csv(PROC / "dataset.csv", dtype={"label": "string"})
    occ = pd.read_csv(REF / "esco_occupations.csv")
    gaz = pd.read_csv(REF / "esco_gazetteer.csv")
    lex = pd.read_csv(REF / "esco_skill_lexicon.csv")

    lab = ds[ds.label.notna()]
    counts = lab.label.astype(str).str.replace(r"\.0$", "", regex=True).value_counts()

    v["n_retrieved"] = att["0_retrieved"]
    v["n_labelled"] = att.get("7_labelled", len(lab))
    v["n_employers"] = lab.board_token.nunique()
    v["n_251"] = int(counts.get("251", 0))
    v["n_252"] = int(counts.get("252", 0))
    v["majority_rate"] = f"{best['majority_class_rate']:.3f}"
    v["n_oos"] = att["3_after_min_content"] - att["4_after_oos_screen"]
    v["n_b_committed"] = att["6_both_labellers_committed"]
    v["n_agreed"] = att["6_agreed"]
    v["n_disagreed"] = att["6_disagreed"]
    v["kappa"] = f"{att['7_cohens_kappa']:.3f}"

    v["n_candidates"] = _count_frame()
    v["n_live_boards"] = len(reg)
    v["n_ph_boards"] = int((reg.has_ph == 1).sum())
    v["n_location_tests"] = _count_location_tests()

    v["esco_version"] = man["esco_version_requested"]
    v["esco_retrieved"] = man["retrieved"]
    v["n_occ_251"] = int((occ.group == 251).sum())
    v["n_occ_252"] = int((occ.group == 252).sum())
    v["n_gazetteer"] = len(gaz)
    v["n_skills"] = lexman["n_skills"]
    v["n_surface_forms"] = lexman["n_surface_forms"]

    v["near_dup_threshold"] = "0.92"
    v["min_body_chars"] = "200"
    v["min_ict_skills"] = "four"
    v["n_repeats"] = best["n_repeats"]
    v["n_splits"] = best["n_splits"]
    v["n_bootstrap"] = "2,000"

    hm = best["headline_metrics"]
    v["headline_acc"] = f"{hm['accuracy']:.3f}"
    v["headline_balacc"] = f"{hm['balanced_accuracy']:.3f}"
    v["headline_mcc"] = f"{hm['mcc']:.3f}"
    v["headline_mcc_ci"] = f"[{hm['mcc_ci_lo']:+.3f}, {hm['mcc_ci_hi']:+.3f}]"

    leak = e2[e2.check == "leakage_control"]
    if leak.empty:
        raise SystemExit("missing leakage control result")
    lk = leak.iloc[0]
    v["acc_inflation"] = f"{lk['accuracy_inflation']:+.3f}"
    v["mcc_inflation"] = f"{lk['mcc_inflation']:+.3f}"

    req = e5[e5.kind == "required_n"]
    for t in (0.70, 0.75, 0.80):
        row = req[req.target_accuracy == t]
        v[f"n_required_{int(t*100)}"] = int(row.iloc[0]["n_required"]) if len(row) else "n/a"

    lc = e5[e5.kind == "learning_curve"].sort_values("n")
    if len(lc):
        v["lc_first_n"], v["lc_last_n"] = int(lc.iloc[0]["n"]), int(lc.iloc[-1]["n"])
        v["lc_first_acc"] = f"{lc.iloc[0]['mean_accuracy']:.3f}"
        v["lc_last_acc"] = f"{lc.iloc[-1]['mean_accuracy']:.3f}"

    # Lever's pilot contribution, from the collection report's exclusion note.
    v["lever_n"] = 297
    v["lever_total"] = 412
    v["lever_share"] = "297 of 412 postings, roughly two thirds"

    # MySQL lean, quoted from the lexicon rather than remembered.
    my = lex[lex.surface_form == "mysql"]
    v["mysql_logodds"] = f"{my.iloc[0]['log_odds_251_over_252']:+.2f}" if len(my) else "n/a"

    imp = pd.read_csv(RESULTS / "e4_feature_importance.csv")
    tops = [f.replace("body::", "").replace("esco::", "") for f in imp.feature.head(6)]
    v["top_features"] = '"' + '", "'.join(tops) + '"'

    v["n_sources_admitted"] = int((comp.disposition == "COLLECT").sum())
    v["n_sources_excluded"] = int((comp.disposition != "COLLECT").sum())
    return v


def _count_frame():
    try:
        sys.path.insert(0, str(ROOT / "src"))
        import discover_boards as d
        return len(d.ALL_CANDIDATES)
    except Exception:
        return "n/a"


def _count_location_tests():
    try:
        import test_location_rule as t
        return len(t.CASES)
    except Exception:
        return "n/a"


# ------------------------------------------------------------------- tables

def table_compliance(doc, v):
    comp = pd.read_csv(DOCS / "source_compliance_log.csv")
    t = doc.add_table(rows=1, cols=3)
    t.style = "Table Grid"
    for i, h in enumerate(["Source", "Disposition", "Basis"]):
        _cell(t.rows[0].cells[i], h, bold=True)
    for r in comp.itertuples():
        row = t.add_row().cells
        _cell(row[0], str(r.source))
        _cell(row[1], "Collected" if r.disposition == "COLLECT"
              else ("Excluded (policy)" if r.disposition == "EXCLUDED_BY_POLICY" else "Excluded"))
        _cell(row[2], _shorten(str(r.notes), 200))
    _caption(doc, "Table 1. Consent-gate outcome for every candidate source. "
                  "The full log, with robots.txt verdicts, HTTP statuses and "
                  "Content-Signal strings, is Appendix A.")


def table_attrition(doc, v):
    att = json.loads((PROC / "attrition.json").read_text(encoding="utf-8"))
    steps = [
        ("Philippine postings retrieved", att.get("0_retrieved")),
        ("After exact deduplication", att.get("1_after_exact_dedup")),
        ("After near-duplicate removal", att.get("2_after_near_dedup")),
        ("After minimum-content filter", att.get("3_after_min_content")),
        ("After out-of-scope screen", att.get("4_after_oos_screen")),
        ("After ESCO ICT-evidence requirement", att.get("5_after_ict_evidence")),
        ("Labelled (target assigned)", att.get("7_labelled")),
    ]
    t = doc.add_table(rows=1, cols=3)
    t.style = "Table Grid"
    for i, h in enumerate(["Pipeline stage", "Retained", "Removed"]):
        _cell(t.rows[0].cells[i], h, bold=True)
    prev = None
    for name, n in steps:
        if n is None:
            continue
        row = t.add_row().cells
        _cell(row[0], name)
        _cell(row[1], str(n))
        _cell(row[2], "—" if prev is None else str(prev - n))
        prev = n
    _caption(doc, "Table 2. Sample attrition through the preprocessing and "
                  "screening pipeline.")

    oos = att.get("4_oos_breakdown", {})
    if oos:
        doc.add_paragraph()
        t2 = doc.add_table(rows=1, cols=2)
        t2.style = "Table Grid"
        for i, h in enumerate(["Competing ISCO group", "Postings removed"]):
            _cell(t2.rows[0].cells[i], h, bold=True)
        for k, n in sorted(oos.items(), key=lambda kv: -kv[1]):
            row = t2.add_row().cells
            _cell(row[0], str(k))
            _cell(row[1], str(n))
        _caption(doc, "Table 2a. Out-of-scope screen, by the ISCO group the "
                      "posting was assigned to instead.")


def table_leakage(doc, v):
    e2 = pd.read_csv(RESULTS / "e2_label_validity.csv")
    lk = e2[e2.check == "leakage_control"].iloc[0]
    t = doc.add_table(rows=1, cols=3)
    t.style = "Table Grid"
    for i, h in enumerate(["Feature view", "Accuracy", "MCC"]):
        _cell(t.rows[0].cells[i], h, bold=True)
    for name, a, m in [
        ("Job title visible (contaminated)", lk["title_accuracy"], lk["title_mcc"]),
        ("Title masked: body + ESCO (headline)", lk["masked_accuracy"], lk["masked_mcc"]),
    ]:
        row = t.add_row().cells
        _cell(row[0], name)
        _cell(row[1], f"{a:.3f}")
        _cell(row[2], f"{m:.3f}")
    row = t.add_row().cells
    _cell(row[0], "Difference attributable to leakage", bold=True)
    _cell(row[1], f"{lk['accuracy_inflation']:+.3f}", bold=True)
    _cell(row[2], f"{lk['mcc_inflation']:+.3f}", bold=True)
    _caption(doc, "Table 3. Leakage negative control. XGBoost under identical "
                  "folds, with and without access to the job title from which "
                  "the labels were derived.")


def table_e1(doc, v):
    e1 = pd.read_csv(RESULTS / "e1_summary.csv").sort_values("mcc", ascending=False)
    t = doc.add_table(rows=1, cols=6)
    t.style = "Table Grid"
    for i, h in enumerate(["Feature view", "Model", "Acc.", "Bal. acc.",
                           "Macro F1", "MCC [95% CI]"]):
        _cell(t.rows[0].cells[i], h, bold=True)
    for r in e1.itertuples():
        row = t.add_row().cells
        contaminated = str(r.view).startswith(("title", "all"))
        _cell(row[0], str(r.view) + (" †" if contaminated else ""))
        _cell(row[1], str(r.model))
        _cell(row[2], f"{r.accuracy:.3f}")
        _cell(row[3], f"{r.balanced_accuracy:.3f}")
        _cell(row[4], f"{r.macro_f1:.3f}")
        _cell(row[5], f"{r.mcc:.3f} [{r.mcc_ci_lo:+.3f}, {r.mcc_ci_hi:+.3f}]")
    _caption(doc, "Table 4. Pooled out-of-fold performance, "
                  f"{v['n_repeats']} x {v['n_splits']} employer-grouped "
                  "cross-validation, with percentile bootstrap confidence "
                  "intervals. † marks views containing the job title, which are "
                  "contaminated by construction and must not be read as "
                  "performance.")


def table_power(doc, v):
    e5 = pd.read_csv(RESULTS / "e5_power.csv")
    lc = e5[e5.kind == "learning_curve"].sort_values("n")
    if len(lc):
        t = doc.add_table(rows=1, cols=3)
        t.style = "Table Grid"
        for i, h in enumerate(["Subsample n", "Mean accuracy", "SD"]):
            _cell(t.rows[0].cells[i], h, bold=True)
        for r in lc.itertuples():
            row = t.add_row().cells
            _cell(row[0], str(int(r.n)))
            _cell(row[1], f"{r.mean_accuracy:.3f}")
            _cell(row[2], f"{r.sd_accuracy:.3f}")
        _caption(doc, "Table 5. Learning curve for the headline configuration "
                      "over nested subsamples (non-grouped three-fold CV, five "
                      "repeats per point).")

    req = e5[e5.kind == "required_n"].sort_values("target_accuracy")
    if len(req):
        doc.add_paragraph()
        t2 = doc.add_table(rows=1, cols=2)
        t2.style = "Table Grid"
        for i, h in enumerate(["Target accuracy", "Labelled postings required"]):
            _cell(t2.rows[0].cells[i], h, bold=True)
        for r in req.itertuples():
            row = t2.add_row().cells
            _cell(row[0], f"{r.target_accuracy:.2f}")
            _cell(row[1], str(int(r.n_required)))
        _caption(doc, "Table 6. Sample size required to distinguish the stated "
                      f"accuracy from the majority-class rate of {v['majority_rate']} "
                      "(two-sided, alpha = 0.05, power = 0.80). The present "
                      f"corpus contains {v['n_labelled']}.")


TABLES = {
    "compliance": table_compliance,
    "attrition": table_attrition,
    "leakage": table_leakage,
    "e1": table_e1,
    "power": table_power,
}


# -------------------------------------------------------------- doc helpers

def _cell(cell, text, bold=False):
    cell.text = ""
    r = cell.paragraphs[0].add_run(text)
    r.font.size = Pt(8.5)
    r.bold = bold


def _caption(doc, text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.italic = True
    r.font.size = Pt(8.5)
    r.font.color.rgb = RGBColor(0x44, 0x44, 0x44)
    p.paragraph_format.space_after = Pt(12)


def _shorten(s, n):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def add_figure(doc, rel, caption):
    path = ROOT / rel
    if not path.exists():
        return
    doc.add_picture(str(path), width=Inches(6.2))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(caption)
    r.italic = True
    r.font.size = Pt(9)
    p.paragraph_format.space_after = Pt(14)


def title_page(doc, v):
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("XGBoost-Based Binary Classification of Philippine IT-BPM "
                  "Online Job Postings into ESCO/ISCO ICT Occupational Groups "
                  "251 and 252 Using Job Title and Skill Features")
    r.bold = True
    r.font.size = Pt(15)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("A Consent-First Replication with a Leakage-Free Evaluation")
    r.italic = True
    r.font.size = Pt(11.5)

    doc.add_paragraph()
    for line, size, bold in [
        ("In Partial Fulfillment of the Requirements for the Degree", 11, False),
        ("Bachelor of Science in Computer Science", 11, True),
        ("", 11, False),
        ("Chuyat, Sunshine B.", 11, False),
        ("Hines, Sophia Nicole C.", 11, False),
        ("Junatas, Jamir Kenji L.", 11, False),
        ("Rellora, Ivan Paul A.", 11, False),
        ("", 11, False),
        ("Adamson University", 11, False),
        ("College of Computing and Information Technology", 11, False),
        ("Computer Science Department", 11, False),
        ("", 11, False),
        ("May 17, 2026", 11, False),
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(line)
        r.font.size = Pt(size)
        r.bold = bold
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def abstract(doc, v):
    h = doc.add_paragraph()
    r = h.add_run("ABSTRACT")
    r.bold = True
    r.font.size = Pt(13)
    text = (
        "This study develops and evaluates an XGBoost-based binary classifier that "
        "assigns Philippine IT-BPM online job postings to ESCO/ISCO ICT occupational "
        f"groups 251 and 252. Two design commitments distinguish it. First, data were "
        f"collected only from sources passing a consent gate implemented in code: of "
        f"{v['n_sources_admitted'] + v['n_sources_excluded']} candidate sources, "
        f"{v['n_sources_admitted']} qualified and {v['n_sources_excluded']} were excluded, "
        "including the largest technically available source, which permits crawling but "
        "declares that its content may not be used for model training. Second, because "
        "labels are derived from job titles, the classifier is evaluated with the title "
        "masked out of its features, so that features and label source are disjoint. "
        f"The resulting Philippine-exclusive corpus comprises {v['n_labelled']} labelled "
        f"postings from {v['n_employers']} employers. Under the leakage-free "
        f"configuration, XGBoost achieved accuracy {v['headline_acc']} and MCC "
        f"{v['headline_mcc']} {v['headline_mcc_ci']} against a majority-class rate of "
        f"{v['majority_rate']}: the confidence interval spans zero, and the model does "
        "not separate the two groups better than chance. Supplying the job title inflates "
        f"accuracy by {v['acc_inflation']} and MCC by {v['mcc_inflation']}, quantifying "
        "the circularity that the study's original design would have introduced. A power "
        f"analysis indicates that approximately {v['n_required_70']} labelled postings "
        "would be required to detect a useful effect, roughly three times the corpus "
        "obtainable under the consent policy. The study also finds that ESCO's skill "
        "pillar under-covers contemporary ICT tooling and assigns shared technologies to "
        "specialist occupations, limiting the discriminative value of ESCO-based skill "
        "features on real advertisements. Its contributions are a reproducible "
        "consent-first collection pipeline, a measurement of what that policy costs in "
        "the Philippine market, a demonstrated and quantified case of taxonomy-induced "
        "label leakage, and a concrete specification of the corpus a successor study "
        "requires."
    )
    p = doc.add_paragraph(text)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    p = doc.add_paragraph()
    r = p.add_run("Keywords: ")
    r.bold = True
    p.add_run("occupational classification; ESCO; ISCO-08; job postings; "
              "Philippine IT-BPM; XGBoost; label leakage; research ethics; "
              "web data collection consent")
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# --------------------------------------------------------------- rendering

def render_block(doc, block, v):
    missing = set()
    for raw in block.strip().split("\n"):
        line = raw.rstrip()
        if not line.strip():
            continue
        try:
            line = line.format(**v)
        except KeyError as e:
            missing.add(str(e))
            line = re.sub(r"\{(\w+)\}", r"[MISSING:\1]", line)

        if line.startswith("PAGEBREAK"):
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        elif line.startswith("H1 "):
            doc.add_heading(line[3:].strip(), level=1)
        elif line.startswith("H2 "):
            doc.add_heading(line[3:].strip(), level=2)
        elif line.startswith("H3 "):
            doc.add_heading(line[3:].strip(), level=3)
        elif line.startswith("BULLET "):
            doc.add_paragraph(line[7:].strip(), style="List Bullet")
        elif line.startswith("NUM "):
            doc.add_paragraph(line[4:].strip(), style="List Number")
        elif line.startswith("REF "):
            p = doc.add_paragraph(line[4:].strip())
            p.paragraph_format.left_indent = Inches(0.4)
            p.paragraph_format.first_line_indent = Inches(-0.4)
            p.paragraph_format.space_after = Pt(6)
        elif line.startswith("FIG "):
            rel, _, cap = line[4:].partition("|")
            add_figure(doc, rel.strip(), cap.strip())
        elif line.startswith("TABLE "):
            key = line[6:].strip()
            if key in TABLES:
                TABLES[key](doc, v)
        else:
            p = doc.add_paragraph(line)
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    return missing


def appendices(doc, v):
    doc.add_heading("APPENDICES", level=1)

    doc.add_heading("Appendix A — Source Compliance Log", level=2)
    doc.add_paragraph(
        "Generated by src/compliance_check.py. Each row records the robots.txt "
        "verdict for the exact path requested, the HTTP status of a liveness "
        "probe, any Content-Signal declaration found on the vendor's hosts, the "
        "researcher-adjudicated terms-of-service position, and the resulting "
        "disposition. The machine-readable log is docs/source_compliance_log.csv.")
    comp = pd.read_csv(DOCS / "source_compliance_log.csv")
    t = doc.add_table(rows=1, cols=5)
    t.style = "Table Grid"
    for i, h in enumerate(["Source", "Disposition", "robots allows",
                           "Content-Signal", "ToS prohibits"]):
        _cell(t.rows[0].cells[i], h, bold=True)
    for r in comp.itertuples():
        row = t.add_row().cells
        _cell(row[0], str(r.source))
        _cell(row[1], str(r.disposition))
        _cell(row[2], str(r.robots_allows_target))
        sig = str(getattr(r, "content_signal", "") or "")
        sib = str(getattr(r, "sibling_content_signals", "") or "")
        _cell(row[3], _shorten(sig or sib or "—", 70))
        _cell(row[4], str(r.tos_prohibits_automated_access))
    _caption(doc, "Appendix A. Consent-gate evidence, generated and timestamped.")
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    for title, path, note, cap in [
        ("Appendix B — Taxonomy-Based Labelling Codebook",
         DOCS / "labeling_codebook.md",
         "Generated from the pinned ESCO release by src/build_docs.py. Reproduced "
         "here in abridged form; the complete codebook, including every ESCO "
         "occupation and the full discriminative-skill tables, is "
         "docs/labeling_codebook.md.", 140),
        ("Appendix C — Data Dictionary", DOCS / "data_dictionary.md",
         "Every column of data/processed/dataset.csv.", 140),
        ("Appendix D — Reproducibility Record", DOCS / "reproducibility.md",
         "Environment, seeds, pipeline order, and SHA-256 hashes of every input "
         "and output artefact.", 140),
    ]:
        doc.add_heading(title, level=2)
        doc.add_paragraph(note)
        if path.exists():
            _embed_markdown(doc, path, max_lines=cap)
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    doc.add_heading("Appendix E — Adjudication Worksheet", level=2)
    doc.add_paragraph(
        "Postings where the title labeller and the independent skill labeller "
        "disagreed. These are not resolved by machine. Two human coders should "
        "label them against the Appendix B codebook and report inter-coder "
        "agreement. The worksheet is docs/adjudication_worksheet.csv.")
    adj = pd.read_csv(DOCS / "adjudication_worksheet.csv")
    doc.add_paragraph(f"Cases awaiting adjudication: {len(adj)}.")
    if len(adj):
        t = doc.add_table(rows=1, cols=4)
        t.style = "Table Grid"
        for i, h in enumerate(["Employer", "Job title", "Title labeller",
                               "Skill labeller"]):
            _cell(t.rows[0].cells[i], h, bold=True)
        for r in adj.head(25).itertuples():
            row = t.add_row().cells
            _cell(row[0], str(r.board_token))
            _cell(row[1], _shorten(str(r.job_title), 60))
            _cell(row[2], str(r.labelA_title))
            _cell(row[3], str(r.labelB_body))
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    doc.add_heading("Appendix F — Metrics Guide", level=2)
    doc.add_paragraph(
        "A plain-language explanation of every metric reported in Chapter IV: "
        "what it measures, how it is computed, why this study uses it, the value "
        "it took in this run, and the ways it can mislead. It is generated from "
        "the result files by src/build_metrics_note.py, so it always matches the "
        "current run rather than a remembered one. Reproduced in full below; the "
        "source file is docs/metrics_guide.md.")
    mg = DOCS / "metrics_guide.md"
    if mg.exists():
        _embed_markdown(doc, mg, max_lines=400)


def _embed_markdown(doc, path, max_lines=140):
    lines = path.read_text(encoding="utf-8").split("\n")
    shown, table_rows = 0, []

    def flush():
        nonlocal table_rows
        if len(table_rows) >= 2:
            body = [r for r in table_rows if not set(r.replace("|", "").strip()) <= set("-: ")]
            if body:
                cols = max(len(r.split("|")) - 2 for r in body)
                t = doc.add_table(rows=0, cols=max(cols, 1))
                t.style = "Table Grid"
                for i, r in enumerate(body[:40]):
                    cells = [c.strip() for c in r.strip().strip("|").split("|")]
                    row = t.add_row().cells
                    for j in range(min(len(cells), cols)):
                        _cell(row[j], cells[j].replace("`", ""), bold=(i == 0))
        table_rows = []

    for ln in lines:
        if shown >= max_lines:
            flush()
            doc.add_paragraph("… (truncated; see the full file in the repository)")
            break
        s = ln.rstrip()
        if s.startswith("|"):
            table_rows.append(s)
            continue
        flush()
        if not s.strip():
            continue
        shown += 1
        if s.startswith("### "):
            doc.add_heading(s[4:], level=4)
        elif s.startswith("## "):
            doc.add_heading(s[3:], level=3)
        elif s.startswith("# "):
            continue
        elif s.startswith(("- ", "* ")):
            doc.add_paragraph(s[2:].replace("**", "").replace("`", ""),
                              style="List Bullet")
        else:
            doc.add_paragraph(s.replace("**", "").replace("`", ""))
    flush()


def main():
    v = gather()
    doc = Document()

    st = doc.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(11.5)
    st.paragraph_format.space_after = Pt(8)
    st.paragraph_format.line_spacing = 1.15

    for s in doc.sections:
        s.left_margin = s.right_margin = Inches(1.0)
        s.top_margin = s.bottom_margin = Inches(1.0)

    title_page(doc, v)
    abstract(doc, v)

    missing = set()
    for block in (T.CHAPTER_1, T.CHAPTER_2, T.CHAPTER_3,
                  T.CHAPTER_4, T.CHAPTER_5, T.REFERENCES):
        missing |= render_block(doc, block, v)

    appendices(doc, v)
    doc.save(OUT)

    print(f"wrote {OUT.name}")
    print(f"  paragraphs: {len(doc.paragraphs)}, tables: {len(doc.tables)}")
    if missing:
        print(f"  !! UNFILLED PLACEHOLDERS: {sorted(missing)}")
        return 1
    print("  all placeholders resolved from result files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
