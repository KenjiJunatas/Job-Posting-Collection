# Critical review of the thesis proposal as drafted

Prepared before any modelling, so that the pipeline is built against the corrected
design rather than retrofitted to it. Each item states the defect, why it matters,
and the remedy actually implemented in `src/`.

---

## C1. Circular labelling — the study as drafted cannot fail

**Defect.** §3.3 assigns the target label using job-title indicator lists
("Software Developer" → 251, "Network Engineer" → 252). §3.6.1 then feeds job-title
TF-IDF *into the model as a feature*. The label is a deterministic function of a
feature. A classifier trained this way does not learn anything about the Philippine
labour market; it reconstructs the researcher's own lookup table, and will report
accuracy near 1.00 no matter how good or bad the underlying science is.

This is the single most serious problem in the draft. A panel that notices it can
invalidate the entire results chapter, because the headline metric is an artefact.

**Remedy implemented.**
1. Weak (distant-supervision) labels come from the ESCO gazetteer over the *title*.
2. A second, **information-disjoint** labeller reads only the *body text* skill
   evidence with the title masked out.
3. Agreement between the two is quantified with **Cohen's κ**. The subset where
   they agree is the high-confidence evaluation set; disagreements are the genuine
   ambiguity zone and are exported for human adjudication
   (`docs/adjudication_worksheet.csv`).
4. The headline model is evaluated in a **title-masked** condition, so the label
   source is removed from the feature space. Three ablations are reported:
   title-only, body/skills-only, and combined. The body-only figure is the
   scientifically meaningful one.
5. The gazetteer rule itself is reported as a **baseline the model must beat**.

## C2. Forced binary choice on an open world

**Defect.** Every posting must be 251 or 252. Postings that are neither are dropped
at training time, so the fitted model has never seen an out-of-scope posting and
will still emit a confident 251/252 for a marketing or finance vacancy. The
artefact described in §3.10 is therefore unsafe for the use in §1.5.

**Remedy.** A two-stage design: Stage A screens in-scope ICT-professional postings
against out-of-scope ones (support technicians ISCO 351, analysts, non-ICT);
Stage B does the 251/252 decision **with abstention** — predictions inside a
probability band around the decision threshold are routed to review. Coverage vs.
accuracy is reported as a curve, not a single number.

## C3. Accuracy is the wrong headline metric

**Defect.** ESCO itself carries 55 occupations under 251 against 20 under 252, and
live postings skew harder still. On a 75/25 split, a model that always says "251"
scores 0.75 accuracy. §3.7.3 leads with accuracy.

**Remedy.** Balanced accuracy, **Matthews correlation coefficient**, macro-F1 and
**PR-AUC for the minority class (252)** are reported alongside accuracy;
`scale_pos_weight` is set from the training fold's class ratio; the majority-class
rate is printed next to every score so the reader can see the margin.

## C4. No baselines

**Defect.** "XGBoost achieved X" is uninterpretable in isolation. §2.4 argues for
XGBoost on interpretability grounds but the design never tests whether a simpler
model would have done as well — which, on TF-IDF text, it very often does.

**Remedy.** Four baselines under the identical split and feature pipeline:
majority class, the ESCO gazetteer rule, multinomial logistic regression, and
linear SVM. XGBoost has to earn its place.

## C5. A single 80/20 split reports noise as a finding

**Defect.** §3.7.1 specifies one stratified 80/20 split. On a dataset of this size
the test fold is small enough that the third decimal place of F1 is meaningless,
yet the draft plans to report and interpret it.

**Remedy.** Repeated stratified group k-fold cross-validation, plus **bootstrap
95% confidence intervals** on every headline metric. Differences between models
are only discussed when the intervals separate.

## C6. Employer leakage across the split

**Defect.** §3.5.1 deduplicates on title+company but splits at random. One employer
(especially a BPO or staffing firm) can contribute dozens of near-identical
postings; random splitting puts near-twins on both sides of the split and inflates
test scores. Near-duplicate detection by exact match alone will not catch reposts
with reworded bodies.

**Remedy.** Near-duplicate detection by **TF-IDF cosine similarity** above a tuned
threshold, not just exact matching; and **`StratifiedGroupKFold` grouped on
employer**, so no employer appears in both train and test.

## C7. PSOC / ESCO tension is raised and then dropped

**Defect.** §2.2 establishes PSOC as the official Philippine classification, then
switches to ESCO/ISCO without a stated crosswalk — leaving the local relevance
claim unsupported.

**Remedy.** An explicit PSOC↔ISCO-08 crosswalk for the two unit groups is stated in
Chapter 3, noting that PSOC is ISCO-08-based so 251/252 carry across at the
three-digit level, and that ESCO supplies the skill pillar PSOC lacks.

## C8. "IT-BPM" is asserted, never operationalised

**Defect.** The sector boundary is central to the title but no rule defines it, so
inclusion is unfalsifiable.

**Remedy.** A written sector rule (employer stratum + Philippine work location +
ICT-professional function) applied in code, with the frame composition reported.

## C9. Sampling frame bias is acknowledged too weakly

**Defect.** §1.6 says the dataset is "bounded" but the Significance section still
generalises to the Philippine IT-BPM sector.

**Remedy.** The frame is described as an explicit **convenience frame over
ATS-published boards**, which over-represents multinationals, technology firms and
offshore staffing platforms and under-represents local SMEs and government. All
inference language in Chapters 1, 4 and 5 is scoped to the frame.

## C10. Presentation defects

- Chapter 1 numbering is inconsistent (unnumbered §§ then 1.5–1.8).
- No Chapter 4 or 5 exist; the document ends at methodology.
- No reproducibility statement, data-availability statement, environment pin, or
  random-seed disclosure.
- No ethics-clearance statement despite a data-collection study.
- Ethical discussion (§3.9) asserts compliance rather than evidencing it.

**Remedy.** Numbering normalised; Chapters 4 and 5 written from real results; a
reproducibility appendix records package versions, seeds and file hashes; the
ethics section is backed by a generated, timestamped compliance log
(`docs/source_compliance_log.csv`) covering robots.txt verdicts, ToS adjudication,
and an explicit register of sources considered and **rejected**.
