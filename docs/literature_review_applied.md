# Related literature, and what this project should take from it

Compiled 2026-08-26. Companion to `docs/model_improvement_plan.md`, which it
revises in two places.

**How to read the evidence grades.** Not all of this was read at the same depth,
and a thesis should not cite what its author has not read.

- **[F]** full text or substantial article content retrieved and read
- **[A]** abstract / official summary page read
- **[S]** known only through a search-result summary — **verify before citing**

Every claim below carries its grade. Anything marked [S] must be obtained and
read before it enters the thesis.

---

## 1. The finding that reframes this entire study

Two papers, read together, change what the null result *means*.

### 1.1 Human experts do not agree either — at exactly this granularity

Rolland et al., *"Artificial intelligence exceeds humans in epidemiological job
coding"* (2023, PMC10625577) **[F]** benchmarks the OPERAS system against expert
human coders on occupation coding, reporting agreement **by coding level**:

| Coding level | Expert human coders (Cohen's κ) | OPERAS (κ) |
|---|---|---|
| Level 1 (broadest) | 0.59 – 0.76 | 0.66 – 0.84 |
| **Level 4 (unit group)** | **0.40 – 0.56** | 0.57 – 0.78 |

**ISCO unit group is level 4.** 251 vs 252 is precisely a level-4 distinction.
Trained expert occupational coders, working on the same kind of task this thesis
automates, achieve κ between **0.40 and 0.56**.

Two consequences, both of which belong in Chapter IV:

**(a) The task has a low human ceiling, and the thesis should say so.** Reporting
"the model does not beat chance" without this context invites the reading that
the method failed. The honest framing is that 251-vs-252 is a distinction on
which trained humans agree only moderately — this is a *hard* labelling problem,
not merely an under-powered one.

**(b) The project's own κ = 0.783 is almost certainly not what it appears.** It
sits *above* the entire expert human range for level-4 coding. On n=10, with two
labellers that are not fully information-disjoint — labeller A reads the title,
labeller B reads a body that frequently restates the title — a κ that beats
trained human coders is far better explained by correlated signal and tiny n than
by exceptional reliability. Treat it as an artefact until double-coding at
n=30–40 either reproduces it or (more likely) returns something in the 0.4–0.6
range that the literature would predict.

### 1.2 The data gap is roughly 200×–800×, and 0.70 accuracy may be unreachable

| System | Labelled training data | Accuracy at unit-group level |
|---|---|---|
| OPERAS **[F]** | 36,007 (ISCO-88) | κ 0.57–0.78 |
| Standard Occupation Classifier **[F]** | 8,511 hand-labelled Indeed ads | **44–61%** (Level 4); 74–81% top-5 |
| ESCO official ML mapping **[A]** | 28 languages of labour-market data | 75–83% *top-5*, expert-validated |
| **This project** | **45** | 54.2% |

Anand & Chowdhary (arXiv:2511.23057) **[F]** hand-labelled **8,511** job ads and
still reached only **44–61% accuracy at Level 4** — the same granularity as
251/252 — with an ensemble of three BERT models.

**This forces a revision to §A of the improvement plan.** That plan repeats the
power analysis target of ~133 postings for 0.70 accuracy. The literature says a
system with 190× more labelled data than that target does not reach 0.70 at this
granularity. **The 0.70 target is very likely unattainable at unit-group level,
at any n this project can reach.**

That is not a counsel of despair — it is a better research design:

- Re-state the power analysis against a **defensible** target. If 8,511 labels
  buy 44–61%, then an honest target for this study is *beating the 0.533 majority
  rate with a confidence interval excluding zero*, not 0.70 accuracy.
- Recompute `n_required` for, say, 0.62–0.65 accuracy, and report *that* as the
  study's power requirement. It is both achievable and citable.
- Note that even the official ESCO mapping effort reports **top-5** accuracy,
  not top-1 — because top-1 at fine granularity is genuinely hard.

`src/model.py` already computes `n_required` across a grid (0.70/0.75/0.80/0.85/
0.90). **Extend the grid downward** — 0.60, 0.62, 0.65 — and make one of those
the headline requirement, with the literature cited as justification.

### 1.3 Doing that reveals the study is in a bind — and names the way out

The grid was extended (`src/model.py`, done 2026-08-26) and re-run. The result
is uncomfortable and needs to be faced directly:

| Target accuracy | n required (binary, majority 0.533) |
|---|---|
| 0.60 | **858** |
| 0.62 | **506** |
| 0.65 | **276** |
| 0.70 | 132 |

Put beside §1.2, this is a vice:

- **0.70 is reachable in n (132) but probably not in accuracy** — the literature
  says 8,511 labels buys 44–61% at this granularity.
- **0.62–0.65 is reachable in accuracy but not in n** — 276–506 labelled
  postings. At the measured 3 new postings/day and the observed ~24% label yield,
  six months of daily collection yields roughly **175** labelled. Three months
  short of the *easiest* defensible target, and nowhere near 0.62.

**Daily collection alone does not rescue the binary task.** That is a hard
finding and it should be stated plainly in Chapter V rather than discovered by an
examiner.

Two routes out, and they are not equivalent:

**Route 1 — a step change in n.** Only the §A3 permission letters (Lever, ~2/3 of
the pilot corpus; PhilJobNet/DOLE) deliver data at the scale required. This
reframes those letters from "highest-yield single action" to **the only route by
which the binary task can succeed as specified.** Send them this week.

**Route 2 — change the task, which the same arithmetic strongly favours.** Under
the 3-class reframing (251 / 252 / out-of-scope), using the 73 postings the
out-of-scope screen currently discards:

| Target accuracy | n required (3-class, majority 0.619) | Available today: **118** |
|---|---|---|
| 0.75 | 196 | not yet |
| 0.77 | 145 | not yet |
| **0.80** | **98** | **✓ achievable now** |
| **0.85** | **57** | **✓ achievable now** |

If the 3-class model reaches 0.80 — plausible, since coarse-level classification
runs ~77% in the literature versus 44–61% at unit-group level, and ICT-vs-sales
is a far easier boundary than 251-vs-252 — then **n=98 suffices and 118 are
already collected.**

This is no longer one option among several. It is the only route to a positive,
adequately-powered result that this project's data can support **today**, and it
costs one modelling run because the 73 postings are already labelled by an
existing documented rule.

The strongest thesis available is therefore: *the coarse ICT-vs-non-ICT task is
learnable and adequately powered at n=118; the fine-grained 251-vs-252 task is
not, and here is the power analysis and the comparable literature showing why the
required corpus is out of reach without institutional data access.* That is a
complete, defensible, honest contribution — and it is reachable this month.

---

## 2. Applications to the model

### 2.1 XGBoost is vindicated — but with embeddings, not 30,000 TF-IDF features

OPERAS **[F]** uses **"XGBoost gradient tree boosting with natural language
processing and sentence embeddings"**. That is this project's algorithm, and it
beat expert humans with it.

The difference is the feature space. OPERAS feeds XGBoost *dense sentence
embeddings*; `features.py` feeds it up to **30,000 sparse TF-IDF dimensions for
45 observations**. This is now the single best-evidenced change available:

> **Replace the sparse text view with dense sentence embeddings, keep XGBoost.**

This supersedes recommendation D2 in the improvement plan, which listed
embeddings as optional and deferred. The closest published analogue to this study
uses exactly this combination. Promote it to §B, alongside the linear-model
recommendation — and note the two are complementary, not competing: test linear
and XGBoost *on the embedding features*.

Domain-adapted options, in increasing order of effort:
- a general sentence-transformer (~384 dims) — the cheap, immediate win;
- **ESCOXLM-R** (Zhang et al., ACL 2023, arXiv:2305.12092) **[A]** — XLM-R with
  domain-adaptive pre-training on ESCO, using **the taxonomy's own hierarchical
  relations as a pre-training objective**. SOTA on 6 of 9 job-market datasets.
  Given this project is *built on* ESCO, a model pre-trained on ESCO's structure
  is unusually well matched;
- JobBERT / CareerBERT **[S]** — verify before citing.

Check each model's licence for research use and record it in
`source_compliance_log.csv`. The project's consent standard should apply to
models as it does to corpora — a point worth making explicitly in Chapter III,
since almost no comparable study does it.

### 2.2 Feed short, targeted spans — not whole job descriptions

OPERAS **[F]** reports that **"longer job descriptions decrease coding
reliability"** when the extra text does not correspond to occupational
definitions. ESCOXLM-R **[A]** independently finds it "performs better on short
spans... likely due to ESCO containing short skill and occupation titles".

Two independent findings pointing the same way, and this project currently does
the opposite: it feeds the entire body text. Philippine IT-BPM postings are
padded with company boilerplate, benefits, EEO statements and contact-centre
marketing — exactly the "additional information not corresponding to
occupational definitions" that OPERAS identifies as harmful.

**Actionable:** add a feature view built only from extracted requirement/skill
spans (the ESCO-matched sentences plus their immediate context), and report it
against the full-body view. This is a well-motivated ablation that costs little
and is likely to *improve* a weak model rather than merely document it.

### 2.3 Use ESCO's own definitions as augmentation — never as substitute

Anand & Chowdhary **[F]** supplemented 8,511 real ads with official taxonomy
title variations (~30,000 for UK SOC; 52,907 for O\*NET), and report a specific
trap: training **exclusively** on clean official titles caused **overfitting**;
concatenating them with noisy real-world titles worked.

ESCO's 251/252 occupation descriptions and alternative labels are already pinned
in `esco_ref/`. They are free additional training signal.

**Actionable:** build an augmented training set = 45 real postings + ESCO 251/252
occupation descriptions and alternative labels as synthetic rows. Report with and
without. Follow the paper's warning exactly: **augment, never substitute**, and
never let synthetic rows into the *test* folds.

### 2.4 Do not build a hierarchical classifier

Anand & Chowdhary **[F]** tested a Local Classifier per Parent Node routing
approach over the SOC hierarchy and found it **ineffective** — "the model
performs best with a confidence threshold of 100%, essentially routing all
samples back to the local classifier." They fell back to flat per-level models.

If anyone suggests exploiting the ISCO tree (25 → 251/252) as a routing
architecture, this is the citation for not doing it. Saves a fortnight.

### 2.5 Keep the abstention experiment — it is best practice

OPERAS **[F]** "provided confidence scores enabling automated processing of
high-certainty codes" — i.e. the model codes what it is sure about and defers the
rest to humans. That is exactly what E3 does.

E3 is currently framed as a secondary experiment. In the light of this it is
arguably the **most practically defensible contribution the thesis has**: a
classifier that abstains where it is uncertain is deployable in a labour-market
information system even at modest accuracy, whereas a forced-choice classifier at
0.54 is not. Consider promoting E3 in Chapter IV and V.

### 2.6 Small-sample augmentation — worth one experiment, not a research programme

Hu et al., *Selective Few-Random-Shot Augmentation* (Applied Intelligence)
**[S]** report F1 gains of **0.11–0.43** on small (500-document), imbalanced
(9:1) datasets, beating BERT- and GPT-based augmentation. This project's corpus
is an order of magnitude smaller again and only mildly imbalanced (24:21), so
expect much less. Worth one bounded experiment after §2.1–2.3. **[S] — verify.**

Self-training / pseudo-labelling **[S]** deserves a specific caution. The project
holds ~132 unlabelled in-scope postings, which looks like an obvious opportunity.
But the standard warning is error accumulation when initial supervision is weak —
and here the initial supervision is *at chance*. Pseudo-labels generated by a
0.54-accuracy classifier would manufacture noise and launder it as data. **Do not
attempt self-training until the base model demonstrably beats the majority rate.**

---

## 3. Applications to data gathering

### 3.1 Deduplication is a recognised first-class problem — cite it

The Cedefop/Eurostat Web Intelligence Hub OJA system **[S]** treats
deduplication as an explicit stage of a multi-stage production pipeline for
"hundreds of millions" of ads collected from thousands of sources.

The `duplicate_of` marking added on 2026-08-26 (12 content-identical
requisitions, employers filing one per headcount) is therefore not a local
housekeeping detail — it implements a step that the largest OJA infrastructure in
Europe treats as essential. **Say so in Chapter III and cite Cedefop/WIH.** It
converts a mundane implementation choice into methodological alignment.

### 3.2 Representativeness — there is formal work to cite, so stop hand-waving

Cedefop, *Assessing the representativeness of online job advertisements*
**[S]** exists precisely to characterise OJA coverage bias by occupation, firm
size, sector and region.

The thesis currently states its convenience-frame limitation in its own words.
It should instead **situate that limitation in the published literature**: OJA
data systematically over-represents large firms, formal-sector and
digitally-mediated hiring — which for this project's ATS-API frame is *acute*,
since Greenhouse/Ashby customers skew heavily toward multinationals and offshore
delivery centres, and away from local SMEs and government.

**Actionable:** obtain this report (`cedefop.europa.eu/files/6217_en.pdf` — the
PDF resisted automated extraction; download manually) and cite it in the
limitations section. **[S] — must be read first.**

The ILO's *Methodological issues related to the use of online labour market data*
**[S]** is the second source to obtain, and is the more authoritative one for a
Philippine study, ILO being a UN body with direct standing on ISCO.

### 3.3 The IT-BPM sector context is well documented — use it in Chapter I

IBPAP projections **[S]**: ~$42bn revenue and ~1.97m jobs in 2026, rising to
~$59bn and 2.5m workers by 2028. Reported skills shortages concentrate in cloud,
security and data — and a 18.7% underemployment rate among college graduates is
cited as evidence of skills mismatch.

This is motivation material for Chapter I, not method. It also supplies the
practical argument for why 251/252 discrimination matters in the Philippine
context: the mismatch is *within* ICT, between software and infrastructure roles,
which is exactly the boundary this thesis studies. **[S] — industry sources, cite
IBPAP directly rather than secondary blogs.**

---

## 4. Applications to ethics

### 4.1 The project's consent standard exceeds the published norm — claim it

The web-scraping ethics literature **[S]** converges on a few points:

- `robots.txt` is **not legally binding**, but ignoring it weakens any legal
  defence;
- there is genuine unresolved debate about what constitutes "public" data and
  whether informed consent applies to "found data";
- personal data must be minimised or anonymised regardless of public
  availability.

Typical published practice is: check robots.txt, use only publicly accessible
pages, include only non-personal content. **This project goes materially further**
— it honours `Content-Signal: ai-train=no` as an Art. 4 (EU 2019/790) reservation
*even on a sibling host that does not repeat it*, and it dropped its single
largest data source (Lever, ~2/3 of the pilot corpus) as a result.

That is not standard practice; it is stricter than standard practice, and the
thesis currently under-claims it. **Chapter III should state explicitly that the
consent standard applied exceeds the norm reported in the literature, and quantify
the cost (297 of 412 postings).** A methodological contribution stated as such is
worth more than the same decision recorded as housekeeping.

The fail-closed re-verification on every automated run is, as far as this review
found, **not described in any of the surveyed literature**. Consider it a genuine
minor contribution and describe it as one.

### 4.2 The privacy dividend is a finding, not a footnote

The literature **[S]** notes that scraped job data "can include sensitive
personal information like contact details" requiring anonymisation.

This project's audit of 189 postings found **zero** personal data. That is a
direct consequence of the source-selection rule: ATS *public board APIs* return
employer-authored structured vacancy records, whereas the personal contact
details the literature warns about are largely an artefact of scraped HTML pages.

**Choosing sources by consent produced a privacy benefit that was not its
purpose.** That belongs in Chapter III as a stated finding, and it is a
transferable recommendation for other researchers: *prefer sanctioned APIs over
HTML scraping not only for consent reasons but because they carry structurally
less personal data.*

---

## 5. Applications to the pipeline

### 5.1 Check ESCO v1.2.1 against the pinned v1.2.0

Chiarello et al., *"Towards ESCO 4.0"* (Technological Forecasting & Social
Change, 2021) **[S]** — the paper the thesis already cites — found ESCO "lacks
important knowledges required for Industry 4.0", **and** that alignment improved
significantly between ESCO v1.0 and v1.1. Coverage gaps close over versions.

ESCO official pages **[A]**: v1.2 (May 2024) added 35 occupations, 42 skills,
**196 new knowledge concepts**, 677 alternative labels, with 12,000+ concepts
updated; **v1.2.1** followed with further quality review.

The project pins **v1.2.0**. The documented gaps (no 251/252 concept for Linux,
Docker, Kubernetes, React, firewall administration) may be partly closed in
v1.2.1.

**Actionable, ~1 hour:** diff the 251/252 skill concepts between the pinned
v1.2.0 artefacts and v1.2.1. If gaps closed, re-pin and re-run — the pipeline is
fully reproducible, so this is cheap. If they persist, that is a *stronger*
finding: it replicates Chiarello on the current version, on Philippine data, and
justifies the curated supplement in improvement-plan D1 as necessary rather than
convenient.

### 5.2 Longer descriptions hurt — so measure text length as a covariate

Following §2.2, OPERAS's finding that longer descriptions reduce reliability
suggests a cheap diagnostic: **check whether this model's errors correlate with
posting length.** If they do, that is a publishable-quality observation
replicating OPERAS on Philippine data, and it directly motivates the span-based
feature view. `dataset.csv` already carries the body text; this is a one-afternoon
analysis.

---

## 6. Revisions to `model_improvement_plan.md`

| Plan item | Revision |
|---|---|
| §A power target 0.70 | **Revise down.** 8,511 labels buys 44–61% at level 4 (Anand & Chowdhary). Re-target 0.62–0.65 and extend the `n_required` grid downward. |
| §B2 linear vs XGBoost | **Refine.** OPERAS beat humans with XGBoost + *embeddings*. Test both learners on embedding features rather than declaring a winner on TF-IDF. |
| §D2 embeddings ("only after §B") | **Promote to §B.** Best-evidenced single change; the closest published analogue uses exactly this. |
| §C2 3-class reframing | **Reinforced.** Coarser levels are markedly easier — Level 1 ~77% vs Level 4 44–61%. The literature predicts the 3-class task will work. |
| §D1 ESCO supplement | **Add a prior step:** check v1.2.1 first (§5.1). |
| §A2 κ target | **Reframe.** Expect κ ≈ 0.40–0.56, not 0.78. The current 0.783 on n=10 is an artefact to be explained, not a result to be defended. |
| — | **New:** span-based feature view (§2.2). |
| — | **New:** ESCO descriptions as augmentation, never substitute (§2.3). |
| — | **New:** do not build a hierarchical classifier (§2.4). |
| — | **New:** do not attempt self-training until the base model beats the majority rate (§2.6). |
| — | **New:** promote E3 abstention — the most deployable contribution (§2.5). |

---

## 7. References

Grades: **[F]** read in full · **[A]** abstract/official page read · **[S]**
search summary only — **obtain and read before citing**.

1. **[F]** Rolland, B. et al. (2023). *Artificial intelligence exceeds humans in
   epidemiological job coding.* PMC10625577.
   https://pmc.ncbi.nlm.nih.gov/articles/PMC10625577/
2. **[F]** Anand, A. & Chowdhary, S. (2025). *Standard Occupation Classifier — A
   Natural Language Processing Approach.* arXiv:2511.23057.
   https://arxiv.org/html/2511.23057
3. **[A]** Zhang, M. et al. (2023). *ESCOXLM-R: Multilingual Taxonomy-driven
   Pre-training for the Job Market Domain.* ACL. arXiv:2305.12092.
   https://arxiv.org/abs/2305.12092
4. **[A]** European Commission. *Machine Learning Assisted Mapping of
   Multilingual Occupational Data to ESCO (Parts 1–2).*
   https://esco.ec.europa.eu/en/about-esco/data-science-and-esco/machine-learning-assisted-mapping-multilingual-occupational-data-esco-part-1
5. **[A]** *LLM4Jobs: Unsupervised occupation extraction and standardization
   leveraging Large Language Models.* arXiv:2309.09708.
   https://arxiv.org/abs/2309.09708
6. **[A]** European Commission. *ESCO v1.2 release notes.*
   https://esco.ec.europa.eu/en/about-esco/escopedia/escopedia/esco-v12
7. **[S]** Boselli, R., Cesarini, M., Mercorio, F. & Mezzanzanica, M. (2018).
   *Classifying online job advertisements through machine learning.* Future
   Generation Computer Systems.
   https://www.sciencedirect.com/science/article/abs/pii/S0167739X17321830
8. **[S]** Boselli, R. et al. *WoLMIS: a labor market intelligence system for
   classifying web job vacancies.* J. Intelligent Information Systems 51(3).
   https://dl.acm.org/doi/10.1007/s10844-017-0488-x
9. **[S]** Cedefop. *Assessing the representativeness of online job
   advertisements.* https://www.cedefop.europa.eu/files/6217_en.pdf
10. **[S]** Cedefop (2024). *Delivering evidence from online job advertisements:
    tapping into 10 years of experience.*
    https://www.cedefop.europa.eu/en/publications/5610
11. **[S]** Eurostat. *Web Intelligence Hub — OJA data.*
    https://cros.ec.europa.eu/wih/oja
12. **[S]** ILO. *Methodological issues related to the use of online labour
    market data.* https://www.ilo.org/media/372736/download
13. **[S]** Chiarello, F. et al. (2021). *Towards ESCO 4.0 — Is the European
    classification of skills in line with Industry 4.0? A text mining approach.*
    Technological Forecasting and Social Change.
    https://www.sciencedirect.com/science/article/pii/S0040162521006107
14. **[S]** Hu, L. et al. *Improving text classification on small-sized,
    imbalanced datasets with selective few-random-shot augmentation.* Applied
    Intelligence. https://link.springer.com/article/10.1007/s10489-026-07299-7
15. **[S]** *Web Scraping for Research: Legal, Ethical, Institutional, and
    Scientific Considerations.* ResearchGate 385442945.
16. **[S]** IBPAP industry projections for Philippine IT-BPM, 2026–2028 — cite
    IBPAP primary sources, not secondary blog coverage.

### Gaps in this review

Searches were English-language and US-region. Not covered, and worth pursuing:

- **Philippine or ASEAN occupational-coding literature.** Nothing methodological
  surfaced. If genuinely absent, that absence is itself a contribution claim for
  Chapter I — but confirm via Philippine e-journals and university repositories
  before asserting it.
- **PSA/PSOC** — the Philippine Standard Occupational Classification and its
  correspondence to ISCO-08. A Philippine thesis coding to ISCO should address
  why ISCO rather than PSOC, and whether a PSOC↔ISCO correspondence table exists.
  **This is the most conspicuous omission in the current thesis** and an examiner
  is likely to raise it.
- Full texts of items 9, 10 and 12, which resisted automated extraction and must
  be downloaded manually.
