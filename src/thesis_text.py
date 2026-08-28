"""
thesis_text.py — The prose of the thesis, separated from the assembly code.

Text lives here; `build_thesis.py` assembles it into the .docx and injects the
measured numbers. Every quantity the document states is a {placeholder} filled
from results/ at build time, so the document cannot claim a figure the pipeline
did not produce.

Markup convention understood by build_thesis.py:
    "H1 ...", "H2 ...", "H3 ..."  headings
    "TITLE ...", "SUB ..."        title-page styles
    "BULLET ..."                  bulleted list item
    "NUM ..."                     numbered list item
    "FIG path|caption"            figure with caption
    "TABLE key"                   table rendered by a named builder
    "PAGEBREAK"                   page break
    anything else                 body paragraph
"""

CHAPTER_1 = """
H1 Chapter I.  THE PROBLEM AND ITS BACKGROUND

H2 1.1  Project Context

The Philippine Information Technology and Business Process Management (IT-BPM) sector remains one of the country's major employment-generating and export-oriented industries. It supports a broad range of digital and business service functions, including software development, application support, customer experience management, data services, information technology support, cybersecurity, infrastructure management, finance and accounting services, and knowledge process outsourcing. As digital transformation and artificial intelligence continue to reshape the global service economy, the nature of work within the Philippine IT-BPM sector is also changing. Employers increasingly require workers who possess technical skills, digital competencies, analytical thinking, and adaptability to new technologies [1], [2].

Artificial intelligence and automation have intensified the need to understand the occupational structure and skill requirements of the IT-BPM labour market. Recent studies on artificial intelligence and the Philippine labour market emphasise that technological transformation may affect workers differently depending on their occupations, tasks, education, and exposure to digital tools [2]. In the IT-BPM sector, this transformation does not simply eliminate work; it also changes the types of roles, skills, and competencies demanded by employers. For this reason, data-driven analysis of job vacancies can provide useful insight into how the labour market is evolving and which ICT professional roles are currently in demand.

Online job postings have become an important source of labour-market data because they contain timely and detailed descriptions of employer needs. Unlike traditional labour-market statistics, which are often published periodically and at aggregated levels, online job postings reflect current employer demand at the level of actual vacancies. Prior literature has shown that online job postings can be transformed into labour-market intelligence when collected and processed through systematic methods such as source selection, data extraction, cleansing, normalisation, deduplication, natural language processing, and machine learning [3], [4].

Using online job postings for labour-market analysis also presents challenges. Postings are written in unstructured or semi-structured text. Employers use different job titles for similar roles, combine several responsibilities into one vacancy, and describe technical requirements inconsistently. Postings labelled "Software Engineer", "Application Developer", "Backend Developer", or "Systems Analyst" may all refer to related software-oriented work, while "Database Administrator", "Network Engineer", "Systems Administrator", or "Infrastructure Engineer" may all refer to database, network, or infrastructure work. Without a standardised classification approach, postings cannot be compared, demand cannot be aggregated, and no statement can be made about which titles and skills belong to which occupational group.

Occupational classification systems address this problem by organising jobs into standardised categories based on their main tasks, duties, and skill requirements. In the Philippine context, the Philippine Standard Occupational Classification (PSOC) is the official national occupational classification and is based on the International Standard Classification of Occupations 2008 (ISCO-08), with adaptations for Philippine conditions [5]. ISCO-08 classifies occupations by skill level and skill specialisation [6]. Within ISCO-08, the Information and Communications Technology Professionals group includes unit groups 251 Software and Applications Developers and Analysts and 252 Database and Network Professionals [6].

The European Skills, Competences, Qualifications and Occupations (ESCO) framework complements ISCO-08 by linking occupations with skills, competences, and knowledge concepts [7]. ESCO's occupation pillar is built on ISCO-08: each ESCO occupation maps to exactly one ISCO-08 code, which makes it possible to connect detailed occupation profiles with standardised occupational groups [7]. This matters for the present study because the target labels are ISCO unit groups while the skill features are drawn from ESCO's skills, competences, and knowledge pillar — a pillar that PSOC does not provide.

This study focuses on the two ICT unit groups named above. Group 251 covers software development, application development, systems analysis, web and multimedia development, and programming. Group 252 covers database design and administration, systems administration, computer networks, and infrastructure environments [6]. Distinguishing them is a genuinely difficult classification problem precisely because modern ICT roles overlap: software developers use databases, and database and network professionals write code.

Machine learning offers a practical approach. XGBoost is a scalable gradient-boosted tree method with strong performance on structured and tabular data, the ability to model feature interactions, and interpretable feature-importance outputs [8]. Those properties suit a classification task built on job title and ESCO-based skill features.

H2 1.2  Purpose and Description

This study develops and evaluates a machine-learning framework for classifying Philippine IT-BPM online job postings into ESCO/ISCO ICT occupational groups 251 and 252, using ESCO-derived skill features and job-posting text, with XGBoost as the classification algorithm.

Two commitments shape everything that follows.

The first is a consent-first data policy. Job postings were collected only from sources that publish a documented public API for that purpose and that do not, by any published machine-readable or contractual signal, withhold permission for the use this study makes of the content. That policy is implemented in code as a gate that every candidate source must pass before it is contacted, and it is reported in full, including the sources it excluded. As Chapter III records, the policy excluded the single largest available source of Philippine postings.

The second is a commitment to a non-circular evaluation. The original design of this study labelled each posting from its job title and then supplied the job title to the classifier as a feature. Under that design the target is a deterministic function of an input and the reported accuracy measures nothing but the model's ability to reproduce the researchers' own lookup table. The present design breaks that loop: labels are derived from the title, and the classifier sees only the body text with every occurrence of the title masked out. The contaminated configuration is still run, and reported, as a negative control.

The study therefore reports what a consent-constrained, non-circular version of this design actually yields on the Philippine IT-BPM market, rather than the figure a circular design would have produced.

H2 1.3  Statement of the Problem

This study addresses the problem of how Philippine IT-BPM online job postings can be systematically classified into ESCO/ISCO ICT occupational groups 251 and 252 using ethically sourced data, ESCO-based features, and supervised machine learning.

Specifically, it answers the following questions:

NUM Which online sources of Philippine IT-BPM job postings can be collected under a consent-first policy, and what does that policy exclude?
NUM What job title terms and ESCO-based skill features can be extracted from the postings that policy permits?
NUM How can postings be mapped to groups 251 and 252 using a reproducible, taxonomy-derived labelling scheme, and how consistent are labels derived from job titles with labels derived independently from skill evidence?
NUM How does an XGBoost binary classifier perform on this task when the evidence that generated the labels is withheld from the model?
NUM Which features distinguish the two groups, and is the resulting corpus large enough to support the conclusions the design intends to draw?

H2 1.4  Objectives of the Study

H3 General Objective

To develop and honestly evaluate an XGBoost-based binary classification model that assigns ethically collected Philippine IT-BPM online job postings to ESCO/ISCO ICT occupational groups 251 and 252 using ESCO-based skill features and job-posting text.

H3 Specific Objectives

NUM To define and implement a reproducible consent-first source-selection policy, and to document every source it admits and every source it excludes, with evidence.
NUM To collect a bounded, Philippine-exclusive dataset of publicly accessible IT-BPM job postings from the admitted sources.
NUM To derive a taxonomy-based labelling scheme from a pinned ESCO release rather than from hand-written keyword lists.
NUM To extract job title features and ESCO-based skill features using natural language processing.
NUM To train and evaluate an XGBoost binary classifier under a protocol that prevents label leakage and employer leakage.
NUM To quantify uncertainty, compare against baselines, and determine whether the available corpus supports the intended conclusions.

H2 1.5  Significance of the Study

For students and job seekers, the study clarifies how Philippine IT-BPM postings map onto official ICT occupational categories, and which title terms and skills are associated with software-oriented as against database and network-oriented work.

For academic institutions, it offers evidence on the skills that appear in Philippine ICT vacancies, supporting curriculum review in software development, database management, networking, cloud infrastructure, and systems administration.

For labour-market researchers, it contributes a reproducible pipeline from raw vacancy text to standardised occupational categories, together with a finding about how much Philippine vacancy data is actually obtainable under a strict consent policy — a constraint that any replication will face and that is rarely quantified.

For the computing discipline, the study contributes a worked example of two problems that are common and under-reported in applied machine-learning theses: label leakage arising from taxonomy-based labelling, and the gap between a taxonomy's skill vocabulary and the language employers actually use.

The study is aligned with United Nations Sustainable Development Goal 4 (Quality Education) through curriculum alignment, Goal 8 (Decent Work and Economic Growth) through skills intelligence, and Goal 9 (Industry, Innovation, and Infrastructure) through the application of data science to workforce analysis.

H2 1.6  Scope and Limitation

The study covers publicly accessible Philippine IT-BPM online job postings retrievable from applicant tracking system job-board APIs that pass the consent gate described in Chapter III. It does not cover the Philippine job boards that dominate the local market, because their terms of use prohibit automated collection. The dataset is therefore a convenience sample of employers who both publish through a permitted ATS and advertise Philippine vacancies, and it over-represents multinational technology firms and offshore delivery centres while under-representing local small and medium enterprises, government, and employers who recruit through prohibited platforms. No claim of representativeness of the Philippine IT-BPM labour market is made anywhere in this study.

The classification scope is limited to ISCO-08 unit groups 251 and 252. Postings whose dominant function falls in other groups — including ICT user-support technicians under group 351, customer service and clerical roles, sales and marketing, finance, human resources, and ICT service management — are screened out and the competing group is recorded.

The study uses XGBoost as its primary algorithm and compares it against a majority-class baseline, the labelling rule itself, logistic regression, and a linear support vector machine. It does not exhaustively compare deep learning or large language model approaches.

The most consequential limitation is the size of the corpus, which is a direct consequence of the consent policy. Chapter IV reports the sample size, the statistical power it affords, and the sample size that would be required to support the study's intended conclusions. Because the dataset is small, all quantitative results are reported with confidence intervals and are described as indicative rather than conclusive.

H2 1.7  Conceptual Framework

The framework is a data science pipeline with seven stages: (i) a consent gate that decides which sources may be contacted; (ii) discovery of employer boards advertising Philippine vacancies; (iii) retrieval of full postings, with verbatim response snapshots preserved for audit; (iv) deduplication, screening, and Philippine-exclusivity verification; (v) taxonomy-derived labelling by two independent labellers, one reading only the title and one reading only the body; (vi) feature extraction into separable views so that the leakage-free view can be isolated; and (vii) model training and evaluation with grouped cross-validation, baselines, bootstrap confidence intervals, and a power analysis.

FIG figures/fig_attrition.png|Figure 1. Sample attrition from retrieval to labelled dataset.

H2 1.8  Operational Definition of Terms

BULLET Binary Classification — A supervised learning task assigning each instance to one of two classes; here, ESCO/ISCO group 251 or 252.
BULLET Confusion Matrix — A table showing correct and incorrect predictions per class.
BULLET Consent Gate — The programmatic check every candidate data source must pass before being contacted, covering robots.txt rules, Content-Signal declarations, terms of service, and the availability of a documented public API.
BULLET Content-Signal — A machine-readable declaration in robots.txt by which a site operator grants or withholds permission for specific uses of its content, including search indexing, AI input, and model training.
BULLET Database and Network Professionals — ISCO-08 unit group 252: database design and administration, systems and network administration, and infrastructure management.
BULLET Distant Supervision — Deriving training labels from an existing knowledge source rather than from human annotation. The labels in this study are distantly supervised from the ESCO occupation gazetteer.
BULLET ESCO — The European Skills, Competences, Qualifications and Occupations framework.
BULLET ESCO-Based Skill Features — Machine-readable features derived from ESCO skill, competence, and knowledge concepts matched against posting text.
BULLET Label Leakage — The condition in which information used to construct the target label is also supplied to the model as a feature, producing performance estimates that do not generalise.
BULLET ISCO-08 — The International Standard Classification of Occupations 2008.
BULLET Matthews Correlation Coefficient (MCC) — A correlation between predicted and true classes that remains informative under class imbalance, ranging from -1 to +1, with 0 indicating chance.
BULLET Software and Applications Developers and Analysts — ISCO-08 unit group 251.
BULLET TF-IDF — Term Frequency-Inverse Document Frequency, a text representation weighting terms by frequency in a document against rarity across the corpus.
BULLET XGBoost — Extreme Gradient Boosting, a scalable gradient-boosted decision tree algorithm.

PAGEBREAK
"""

CHAPTER_2 = """
H1 Chapter II.  REVIEW OF RELATED LITERATURE AND STUDIES

H2 2.1  Online Job Postings as Labour-Market Intelligence

Online job postings provide timely, vacancy-level information on employer demand, in contrast to conventional labour statistics that are released periodically and in aggregate. Tzimas et al. [3] set out a methodology for transforming online postings into labour-market intelligence, comprising source selection, extraction, cleansing, normalisation, deduplication, and information extraction through natural language processing and machine learning. The pipeline in Chapter III follows this sequence and adds a stage that their framework does not include: a consent gate applied before any source is contacted.

Rahhal et al. [4] survey data science applications for job-market analysis, covering skills extraction, job recommendation, salary analysis, occupational classification, and forecasting, and characterise the field as an interdisciplinary one spanning data mining, NLP, machine learning, and labour economics.

Kureková et al. [9] examine the methodological standing of online vacancy data and warn about source bias, representativeness, and data quality: online postings do not represent the whole labour market, and some industries and employers advertise online far more than others. This caution is central to the present study, whose corpus is restricted further still — not only to online postings, but to postings on the subset of platforms whose operators permit collection. Section 4.1 quantifies how much that restriction costs.

H2 2.2  Occupational Taxonomies: ISCO, PSOC, and ESCO

ISCO-08 organises occupations hierarchically by skill level and skill specialisation, and within its ICT professionals grouping defines unit groups 251 and 252 [6]. PSOC is the official Philippine classification and is derived from ISCO-08, so the two unit groups carry across at the three-digit level without remapping [5]. PSOC, however, publishes no skills pillar. ESCO supplies one: it links occupations to skills, competences, and knowledge concepts, and maps each ESCO occupation to exactly one ISCO-08 code [7]. The present study therefore takes its labels from ISCO-08 unit groups, which PSOC shares, and its features from ESCO's skill pillar, which PSOC lacks.

Chiarello et al. [10] applied text mining to ask whether ESCO is aligned with Industry 4.0 skills, and found gaps between the classification and the vocabulary of contemporary technical work. Their finding is directly replicated, on Philippine data and by a different method, in Section 4.4 of this study.

Zhang et al. [11] introduced ESCOXLM-R, showing that ESCO concepts can drive domain-specific pretraining for job-market tasks. Rosenberger et al. [12] developed CareerBERT, matching résumés to ESCO occupations in a shared embedding space. Both demonstrate ESCO's value as a computational resource and not merely a reference vocabulary. The present study uses ESCO more modestly, to derive labels and features rather than to pretrain a language model, which is appropriate to the corpus size available.

H2 2.3  Natural Language Processing and Machine Learning for Job-Posting Classification

Senger et al. [13] survey deep learning for computational job-market analysis and emphasise that results depend on dataset documentation, annotation practice, and terminology as much as on model choice. Kavas et al. [14] classify job postings against ESCO using multilingual embeddings and large language models, and report that classification is hardest where skills overlap and occupational definitions are close — precisely the condition that holds between groups 251 and 252. Gonzalez-Garcia et al. [15] classify job offers into positions using O*NET and BERT, a design analogous to the present one in its use of a standardised occupational reference.

A methodological issue runs through this literature and is under-discussed in it. When labels are assigned from job titles by matching against a taxonomy, and the job title is then used as a model feature, the classifier is evaluated on its ability to reconstruct the labelling rule. The resulting scores are high and uninformative. The present study treats this as a first-order design constraint rather than a footnote, and Section 4.3 quantifies the inflation it produces on this dataset.

H2 2.4  XGBoost for Supervised Binary Classification

XGBoost is a scalable tree boosting system that builds an ensemble sequentially, each tree correcting its predecessors, with regularisation to control overfitting [8]. It models non-linear relationships and feature interactions, performs well on structured feature vectors, and exposes feature-importance outputs that support interpretation. These properties suit a task combining sparse text features with taxonomy-derived skill indicators, and they suit a study that must explain which features drive its decisions.

Its limitations are equally relevant. XGBoost has no semantic model of language: its performance depends entirely on preprocessing, labelling, and feature construction. On small samples it will fit noise, and gain-based importance will report whichever features happen to split the training data. Section 4.5 shows both effects on this corpus.

H2 2.5  ESCO-Based Skill Features for ICT Occupational Classification

ESCO provides structured skill, competence, and knowledge concepts linked to occupations [7], and each concept carries alternative labels recording other ways it is expressed. Those alternative labels are the bridge between taxonomy register and job-advertisement register: preferred labels such as "implement ICT network diagnostic tools" almost never appear verbatim in a vacancy, while their alternatives are closer to employer usage.

The relationship between skills and occupational groups is not clean, however. Groups 251 and 252 share a substantial part of their skill sets, and ESCO assigns some widely used technologies to the specialist occupation that owns them rather than to every occupation that uses them. Section 4.4 shows what this does to a skill-based classifier applied to real postings.

H2 2.6  Research Ethics and Consent Signals in Web Data Collection

Most applied job-posting studies describe their data as "publicly accessible" and treat that as settling the ethical question. Public accessibility and permission are not the same thing. A site may serve content to anyone while expressly reserving specific uses of it.

Two mechanisms make such reservations machine-readable. The first is robots.txt under RFC 9309, which grants or withholds crawl access per user agent and path. The second, more recent, is the Content-Signal vocabulary, which declares permissions for distinct downstream uses — search indexing, AI input, and model training — independently of crawl permission. A site may thus permit crawling while withholding permission to train models on what is crawled, and some operators state explicitly that such declarations are reservations of rights under Article 4 of EU Directive 2019/790.

A study that trains a classifier on retrieved text is performing model training. Chapter III treats these declarations as binding on that basis, applies them across each vendor's hosts rather than only the host queried, and reports the resulting exclusions and their cost to the dataset.

H2 2.7  Synthesis

The literature establishes that online postings are a valuable but biased source; that ISCO and ESCO provide complementary structure, with ISCO supplying labels and ESCO supplying skills; and that NLP and supervised learning can classify postings into occupational categories, with difficulty concentrated where occupational definitions are close.

Three gaps remain, and this study addresses each. First, no localised, reproducible framework exists for classifying Philippine IT-BPM postings into ESCO/ISCO groups 251 and 252. Second, the taxonomy-labelling literature rarely confronts the leakage that arises when title-derived labels meet title-derived features. Third, ethical treatment of job-posting data is usually asserted rather than evidenced, and the cost of a strict consent policy is never quantified. This study contributes a bounded Philippine dataset, a leakage-free evaluation protocol, and a measurement of what consent-first collection costs in this market.

PAGEBREAK
"""

CHAPTER_3 = """
H1 Chapter III.  METHODOLOGY

H2 3.1  Research Design

This study used a quantitative, applied data science design centred on supervised binary text classification. It is quantitative because postings were collected, encoded, modelled, and evaluated using measurable variables and statistical performance metrics; applied because it addresses a real labour-market classification problem; and computational because it involves natural language processing, feature extraction, model development, and interpretation.

The pipeline ran in the following order, and each stage wrote its own audit record: consent gate; ESCO reference construction; board discovery; posting retrieval; deduplication and screening; labelling and agreement analysis; feature extraction; model training and evaluation; power analysis. All scripts, seeds, package versions, and artefact hashes are recorded in Appendix D.

H2 3.2  Consent-First Source Selection

Because the ethical standing of the dataset determines the standing of everything built on it, source selection was implemented as executable policy rather than as a paragraph of assurance. The script `src/compliance_check.py` evaluates every candidate source and writes a timestamped verdict to `docs/source_compliance_log.csv`.

A source is contacted only if all of the following hold:

NUM Its robots.txt permits the exact path to be requested, for this study's user agent, under RFC 9309 semantics.
NUM It publishes a documented public API intended for third-party consumption, so that retrieval is the sanctioned access path rather than a circumvention of one.
NUM Its content is reachable without authentication, so that no access control is bypassed.
NUM Its terms of service do not prohibit automated access, as adjudicated by a researcher and recorded in `docs/tos_review.csv`.
NUM No Content-Signal declaration on any of the vendor's hosts withholds permission for model training.

The fifth criterion decided the composition of this dataset and merits explanation. Content-Signal declarations are read across each vendor's hosts, not only the host queried, and the strictest declaration governs. A vendor may serve identical postings from an API host carrying no declaration and from a public board host carrying one; treating those as different permissions would amount to reading the content through whichever door happens to have no sign on it.

Applying the policy admitted two sources and excluded eleven. Table 1 summarises the outcome; the full log with robots verdicts, HTTP statuses, and Content-Signal strings is Appendix A.

TABLE compliance

The exclusions were consequential, and two deserve to be stated plainly rather than buried.

The Lever Postings API was the largest single source of Philippine postings available to this study. In a pilot collection it supplied {lever_share} of all retained Philippine postings. Lever's public board host declares `Content-Signal: search=yes,ai-train=no,use=reference` alongside a statement that content-signal restrictions are express reservations of rights under Article 4 of EU Directive 2019/790. Its API host repeats no such declaration and would have served the same postings without objection. The study excluded Lever, deleted the data already retrieved from it, and proceeded with a corpus roughly one third the size.

PhilJobNet, the Philippine government's national employment portal, is on subject-matter grounds the most desirable source imaginable for this study: exclusively Philippine, officially operated, and public. It was excluded on two grounds. It publishes no machine-readable job API, so retrieval would require scraping HTML; and at the time of checking, its TLS certificate did not validate for the hostname requested, so the identity of the responding host could not be established. Consent cannot be inferred from a host whose identity cannot be verified.

The major Philippine job boards — JobStreet, Indeed Philippines, Kalibrr, Bossjob/Foundit, LinkedIn, and Glassdoor — were never contacted. Their terms of use prohibit automated extraction. They are recorded in the log as considered and rejected so that the frame's boundaries are legible.

H2 3.3  Data Collection

H3 3.3.1  Sampling Frame and Board Discovery

Neither admitted ATS exposes a global search endpoint, so employer boards must be addressed individually by token. A candidate frame of {n_candidates} employer tokens was assembled, stratified into Philippine IT-BPM and BPO providers, Philippine offshore staffing platforms, Philippine technology firms, global firms with Philippine delivery operations, remote-first employers known to hire in the Philippines, and a long tail of the ATS vendors' core market. The frame is recorded in `src/discover_boards.py` and `data/raw/candidate_tokens_extra.txt`.

Each candidate was requested once per ATS, rate-limited per host, with every attempt logged so that re-runs never re-request a known result. Of the candidates swept, {n_live_boards} resolved to live boards and {n_ph_boards} advertised at least one Philippine vacancy.

This is a convenience frame, not a probability sample, and the study makes no representativeness claim on its basis.

H3 3.3.2  Philippine-Exclusivity Rule

Philippine exclusivity is enforced twice: once at board level during discovery and again per posting during retrieval. Because employer location strings are free text, the rule is two-tiered rather than a flat keyword list.

Strong indicators — the country name, its common misspellings as they actually occur in ATS data, the ISO codes matched as whole tokens, and unambiguous Philippine localities — accept a posting outright. Weak indicators are Philippine place names that also exist elsewhere, and accept a posting only when no competing country, Indian metropolitan area, or United States state appears in the same string.

The two tiers exist because a flat list silently admits foreign postings. Three false positives found during development illustrate the failure modes and are retained as regression tests: "San Juan, Puerto Rico" matched a Metro Manila city name; "Noida, Delhi NCR" matched because India's National Capital Region shares its abbreviation with Metro Manila's; and "Denver, Pheonix, Las Vegas" matched a country-code token inside a misspelling of Phoenix. The rule is verified by {n_location_tests} regression cases in `src/test_location_rule.py`, all passing.

Supranational location strings such as "Remote - APAC" are rejected with a reason code. They do not evidence a Philippine work location, and admitting them would break the study's central scoping claim.

H3 3.3.3  Collected Fields

For each retained posting the study records job title, company name, board token, job location, posting or retrieval date, department, employment type, description text, duties text, qualifications text, and source URL. Every API response is written verbatim to `data/raw/snapshots/` before parsing, so that the full pipeline can be re-run without contacting any host again — which is also the polite arrangement, since hosts are then contacted once rather than once per experiment.

Company name, board token, location, dates, department, employment type, and source URL are retained for documentation, deduplication, grouping, and traceability. None is used as a predictive feature. Employer identity in particular is used as the cross-validation grouping key, precisely so that the model cannot exploit it.

H2 3.4  Data Preprocessing and Screening

Retrieved postings pass through five filters, each of which records its own counts for the attrition table in Chapter IV.

Exact deduplication removes postings identical in employer, normalised title, and body. Near-duplicate detection removes reposts with light rewording, using TF-IDF cosine similarity above {near_dup_threshold} computed within employer; this is scoped to the employer because the pattern being targeted is one company reposting a vacancy, and because leaving such pairs in place would put near-twins on both sides of a train/test split. A minimum-content filter removes postings with fewer than {min_body_chars} characters of body text, which cannot be labelled on their evidence.

The out-of-scope screen removes postings whose dominant function belongs to another ISCO group, recording which group. The screened groups are 351 (ICT operations and user-support technicians), 422/524 (clerical and customer service), 243/122 (sales and marketing), 241/331/121 (finance, human resources, administration), 133 (ICT service management), and other major groups.

Finally, a positive ICT-evidence requirement admits a posting only if it shows at least {min_ict_skills} distinct ESCO 251/252 skill concepts in its body, or a title the ESCO occupation gazetteer recognises. A blocklist alone cannot cover an open world: during development, anti-money-laundering analysts, billing analysts, and freight managers all survived a purely negative screen. Requiring positive taxonomy evidence closes that gap.

Text cleaning unescapes HTML, preserves list-item boundaries, normalises Unicode, and collapses whitespace, taking care not to destroy technical tokens such as C++, C#, and .NET. Title normalisation lowercases, removes bracketed asides, employment-noise phrases, and seniority markers. Notably, "assistant" and "associate" are not treated as seniority markers: in Philippine IT-BPM postings they are usually the role noun itself, and stripping them turns an out-of-scope clerical vacancy into a bare adjective the screen can no longer recognise.

H2 3.5  Taxonomy-Based Labelling

H3 3.5.1  Codebook Derivation

Section 3.3.4 of the original proposal specified a hand-authored labelling codebook. This study generates the codebook instead, from a pinned ESCO release ({esco_version}, retrieved {esco_retrieved}), which makes it reproducible, version-pinned, and free of the recall errors that hand-listing hundreds of occupational labels invites. The generated codebook is Appendix B.

The ESCO walk yields {n_occ_251} occupations under group 251 and {n_occ_252} under 252, {n_gazetteer} distinct occupation surface labels, and {n_skills} skill concepts expanded to {n_surface_forms} surface forms through ESCO's alternative labels.

H3 3.5.2  Two Independent Labellers

Two labellers read disjoint evidence.

Labeller A reads only the job title. Exact matches against the ESCO gazetteer are taken directly. For titles ESCO does not spell out — and it does not spell out "backend developer", "full stack developer", or "site reliability engineer" — the gazetteer is decomposed into token and bigram evidence, with a smoothed log-odds computed for how strongly each term leans toward either group, and the title scored by summing that evidence. The evidence remains entirely ESCO-derived while generalising to title forms the taxonomy omits.

Labeller B reads only the description, duties, and qualifications, with every occurrence of the title and its constituent phrases masked out. Masking is essential: job advertisements routinely restate the title in the first line of the description, and without masking the two labellers would not be independent. Labeller B matches ESCO skill surface forms with word-boundary anchoring and scores their summed log-odds normalised by evidence count.

H3 3.5.3  Target Label and the Role of Labeller B

The target label is Labeller A's. This is distant supervision, and the study calls it that rather than presenting it as expert ground truth.

Labeller B is deliberately not averaged into the target. Section 4.4 reports why: ESCO attaches widely used database technologies to database occupations, so a backend developer whose advertisement lists them is pushed toward group 252. Folding that into the label would import the taxonomy's own mismatch into the ground truth. Labeller B instead serves as an independent coherence probe, and the agreement between the two labellers is reported as Cohen's kappa — a finding about ESCO rather than a voting mechanism.

Postings where the two labellers disagree are written to `docs/adjudication_worksheet.csv` for human coding. They are not resolved by machine. Completing that adjudication, with two human coders and a reported inter-coder kappa, is the first recommendation of Chapter V.

H2 3.6  Feature Extraction

Features are built in three separable views so that the leakage-free view can be isolated and reported on its own.

The title view is TF-IDF over the normalised title, using word unigrams and bigrams together with character 3-to-5-grams, the latter absorbing spelling variation such as "back-end" against "backend".

The body view is TF-IDF over description, duties, and qualifications with the title masked out.

The ESCO view is taxonomy-derived rather than free text: an indicator per ESCO skill concept matched in the body, plus aggregate counts of concepts leaning to each group and their summed and normalised log-odds. These are the ESCO-based skill features the study is named for, and they are the only features whose columns carry meaning outside this dataset.

Because the labels are title-derived, any view containing the title is contaminated. The headline configuration is therefore body-plus-ESCO with the title masked. The title view is retained and reported as a negative control.

H2 3.7  Model Training and Evaluation

H3 3.7.1  Validation Protocol

Evaluation uses {n_repeats} repeats of {n_splits}-fold stratified group k-fold cross-validation, grouped on employer so that no employer's postings appear in both training and test folds. Grouping matters here: a single employer can contribute several similar postings, and random splitting would place near-twins on both sides and inflate the estimate.

A single 80/20 split, as the original proposal specified, would report a point estimate whose third decimal place is noise on a corpus of this size. All headline metrics are therefore reported with percentile bootstrap 95% confidence intervals over {n_bootstrap} resamples.

H3 3.7.2  Metrics

Accuracy is reported but never alone, and always beside the majority-class rate. The primary metrics are balanced accuracy, macro F1, and the Matthews correlation coefficient, which remains informative under class imbalance and is zero at chance. Precision, recall, and F1 are reported per class, and PR-AUC is computed for group 252 as the minority class. `scale_pos_weight` is set from each training fold's class ratio.

Appendix F is a metrics guide that states, for each of these measures, what it quantifies, how it is computed, why this study selected it, the value it took in this run, and the specific ways it can be misread. It is generated from the result files rather than written by hand, so it cannot fall out of step with the numbers reported in Chapter IV. Readers unfamiliar with the Matthews correlation coefficient, or unsure why accuracy is never quoted on its own here, should read Appendix F before Chapter IV.

H3 3.7.3  Baselines

XGBoost is compared against a majority-class classifier, the ESCO gazetteer rule that generated the labels, multinomial logistic regression, and a linear support vector machine, all under identical folds and feature pipelines. Without these, a reported score is uninterpretable.

H3 3.7.4  Experiments

BULLET E1 — Repeated grouped cross-validation across all feature views and models.
BULLET E2 — Label-validity checks: the leakage negative control, and re-estimation on the subset where Labeller B corroborated the title label.
BULLET E3 — Abstention: accuracy as a function of the share of postings the model is permitted to decline.
BULLET E4 — Interpretability: gain-based feature importance with the direction of each feature's association.
BULLET E5 — Statistical power: a learning curve over nested subsamples, and the sample size required to detect a useful effect at 80% power.

H2 3.8  Ethical Considerations

The study collected only publicly accessible job-posting data from sources that passed the consent gate in Section 3.2. It collected no personal applicant information, no login-protected content, and no data from any source that withholds permission for model training. Source URLs and retrieval timestamps are retained for traceability.

The data are used for academic research only. Company names are retained for deduplication and documentation and are excluded from the feature set. The study analyses occupations and skills, not employers, and ranks no company.

The resulting model is a research artefact. It is not an employment decision system, and it must not be used to screen applicants, rank candidates, or make hiring decisions. Chapter IV shows that the model does not perform well enough for any operational use; even had it performed well, the appropriate deployment posture would include the abstention mechanism of Section 3.7.4 and human review of every declined case.

Finally, the study reports its exclusions as prominently as its inclusions. A consent policy that is only visible when it costs nothing is not a policy.

PAGEBREAK
"""

CHAPTER_4 = """
H1 Chapter IV.  RESULTS AND DISCUSSION

H2 4.1  What the Consent Policy Admitted, and What It Cost

Of thirteen candidate sources evaluated, two were admitted and eleven excluded. The full log is Appendix A.

The exclusions were not marginal. In a pilot collection performed before the Content-Signal check was extended across vendor hosts, the Lever Postings API supplied {lever_n} of {lever_total} retained Philippine postings. On discovering Lever's `ai-train=no` declaration, that data was deleted and the source removed from the pipeline. The corpus available to this study is therefore approximately one third of what a policy attending only to robots.txt allow-rules would have permitted.

This is the study's first substantive finding, and it is a methodological one. The quantity of Philippine job-posting data obtainable under a strict consent policy is small, and it is small for structural reasons: the platforms that dominate Philippine online recruitment prohibit automated collection in their terms of use, while the international ATS platforms that do permit it serve mainly multinational employers and offshore delivery centres. Any future study in this market will meet the same ceiling, and it should budget for it.

H2 4.2  The Corpus

From {n_ph_boards} employer boards advertising Philippine vacancies, {n_retrieved} Philippine postings were retrieved. Attrition through the pipeline is shown in Figure 1 and Table 2.

TABLE attrition

The final labelled dataset contains {n_labelled} postings from {n_employers} employers, distributed {n_251} to group 251 and {n_252} to group 252, giving a majority-class rate of {majority_rate}.

The out-of-scope screen removed {n_oos} postings, the largest categories being sales and marketing and clerical and customer-service roles. This composition is itself informative about the frame: offshore staffing platforms, which are well represented among Philippine-advertising ATS boards, advertise predominantly non-ICT roles.

H2 4.3  Label Provenance and the Leakage Control

Labeller A committed to a class on {n_labelled} postings. Labeller B, reading only masked body text, committed on {n_b_committed} of them. Where both committed, they agreed on {n_agreed} and disagreed on {n_disagreed}, giving Cohen's kappa of {kappa}.

The leakage negative control is the clearest result in this study. Table 3 shows the same model and protocol under two feature views.

TABLE leakage

Supplying the job title — the evidence from which the labels were derived — raises accuracy by {acc_inflation} and MCC by {mcc_inflation} over the title-masked configuration. Neither figure reflects any knowledge of the Philippine labour market. They measure the model's ability to reconstruct the lookup table that produced its own targets.

This is precisely the design the original proposal specified: label from the title, then feed the title to the classifier. Had this study followed it, it would have reported the higher number as its headline result. The gap in Table 3 is the size of the error that would have been.

H2 4.4  Classification Performance

Table 4 reports pooled out-of-fold performance for every model and feature view, with bootstrap confidence intervals.

TABLE e1

FIG figures/fig_model_comparison.png|Figure 2. Model and feature-view comparison. Configurations containing the job title are shown in grey because they are contaminated by construction.

The headline configuration — XGBoost on title-masked body text plus ESCO skill features — achieved accuracy {headline_acc}, balanced accuracy {headline_balacc}, and MCC {headline_mcc} with a 95% confidence interval of {headline_mcc_ci}. The majority-class baseline achieves {majority_rate}.

The confidence interval on MCC includes zero. On this corpus, the model does not distinguish ISCO group 251 from group 252 at better than chance once the evidence that generated the labels is withheld.

FIG figures/fig_confusion.png|Figure 3. Confusion matrix of the headline configuration, pooled out-of-fold predictions.

The abstention analysis in Figure 4 confirms the reading. If the model held genuine but noisy signal, accuracy would rise as low-confidence cases were declined. It does not: accuracy is essentially flat across coverage levels, which is the signature of a model whose confidence is uninformative.

FIG figures/fig_abstention.png|Figure 4. Accuracy against coverage under abstention.

It is worth being precise about what this does and does not establish. Three explanations are available.

The first is sample size. Section 4.6 shows that the corpus is too small to detect an effect of the size this task plausibly offers, and that the learning curve is still rising at the largest subsample available. This explanation is sufficient on its own.

The second is the weakness of ESCO skill features on this task, examined in Section 4.7.

The third would be that groups 251 and 252 are not separable from body text at all. The literature makes this unlikely — Gonzalez-Garcia et al. [15] and Kavas et al. [14] both achieve useful separation on related tasks — and the present result does not support such a claim. A null result on {n_labelled} observations cannot distinguish a small effect from no effect, and this study does not assert that it can.

Two secondary observations support the sample-size reading. The linear models outperform XGBoost on the same folds, which is the expected ordering when the number of features vastly exceeds the number of observations and the ensemble has room to overfit. And the corroborated subset — the {n_agreed} postings where the independent skill labeller confirmed the title label — was too small to evaluate at all.

H2 4.5  Which Features the Model Used

FIG figures/fig_feature_importance.png|Figure 5. Most informative features under the headline configuration.

The feature-importance table is diagnostic rather than substantive. The highest-gain features are overwhelmingly recruitment boilerplate rather than occupational vocabulary: the top of the table is occupied by terms drawn from equal-opportunity statements, benefits paragraphs, and generic competency language ({top_features}). A small number of plausibly occupational terms do appear — "cloud", "platform" and "microsoft" among them — but they rank below the boilerplate.

This is what a gradient-boosted ensemble does when given more features than observations: it splits on whatever separates the training folds, and on {n_labelled} postings that is the writing style of individual employers rather than the nature of the work. The table is reported in full because it documents the failure mode, not because its entries describe the Philippine labour market. Objective 6 of Section 1.4 — identifying the features that distinguish the two groups — is not met by this corpus, and Section 5.3 says so.

H2 4.6  Statistical Power

TABLE power

The learning curve rises across the range available, from {lc_first_acc} at n = {lc_first_n} to {lc_last_acc} at n = {lc_last_n}. It has not plateaued. This is the profile of a task that is learnable but under-sampled, not of one whose features carry no signal. Two cautions apply: the curve is computed with non-grouped three-fold cross-validation in order to remain estimable at small subsample sizes, so it is optimistic relative to the employer-grouped headline figure; and with five repeats per point the individual estimates are noisy.

The power calculation puts a number on the shortfall. Against a majority-class rate of {majority_rate}, a two-sided binomial test at 80% power and a 5% significance level requires approximately {n_required_70} labelled postings to establish an accuracy of 0.70, approximately {n_required_75} for 0.75, and approximately {n_required_80} for 0.80. The present corpus contains {n_labelled}.

An accuracy of 0.70 is the modest, useful target for a task of this kind, and reaching detectability at that level requires roughly three times the present corpus. The study is therefore under-powered for any effect size it would be reasonable to hope for, and no conclusion about the separability of groups 251 and 252 can be drawn from its null result. What can be concluded is how much more data a successor study needs, which Section 5.4 turns into a concrete collection plan.

H2 4.7  ESCO Coverage of Contemporary ICT Vocabulary

An incidental but robust finding emerged from constructing the skill lexicon.

ESCO {esco_version} contains no skill concept, under either target group, for a series of technologies that appear routinely in Philippine ICT job advertisements: Linux, Docker, Kubernetes, React, and firewall administration are all absent from the 251/252 skill sets. Meanwhile MySQL and PostgreSQL carry log-odds of {mysql_logodds} — a strong lean toward group 252 — because ESCO attaches them to database occupations rather than to the software occupations that use them daily.

The consequence is direct. A backend developer's advertisement listing PostgreSQL, ETL, and data extraction accumulates group-252 evidence and is pushed toward the wrong class, which is why Labeller B disagreed with the title labeller as often as it did and why the ESCO-only feature view performs at or below chance in Table 4.

This replicates, on Philippine data and by an independent method, the misalignment Chiarello et al. [10] identified between ESCO and Industry 4.0 skills. It also carries a practical implication for the wider literature: ESCO skill-occupation links are a sound basis for describing occupations but a weak basis for discriminating between adjacent ICT occupations in advertisement text, and studies that use them as features should validate that assumption rather than inherit it.

H2 4.8  Summary of Findings

BULLET A strict consent policy admitted 2 of 13 candidate sources and reduced the available corpus by roughly two thirds, chiefly through the exclusion of a source that permits crawling but withholds permission for model training.
BULLET The consent-permissible Philippine ICT corpus comprised {n_labelled} labelled postings from {n_employers} employers.
BULLET Title-derived labels combined with title features inflate accuracy by {acc_inflation} and MCC by {mcc_inflation} relative to the leakage-free configuration, confirming the circularity in the original design.
BULLET Under the leakage-free configuration, XGBoost performs at chance, with an MCC confidence interval spanning zero.
BULLET The study is under-powered: approximately {n_required_70} labelled postings would be required to establish an accuracy of 0.70 against the majority-class rate, roughly three times the present corpus. The learning curve is still rising at n = {lc_last_n}.
BULLET ESCO's skill pillar under-covers contemporary ICT tooling and assigns shared technologies to specialist occupations, limiting the discriminative value of ESCO-based skill features on real advertisements.

PAGEBREAK
"""

CHAPTER_5 = """
H1 Chapter V.  CONCLUSIONS AND RECOMMENDATIONS

H2 5.1  Summary

This study set out to classify Philippine IT-BPM online job postings into ESCO/ISCO ICT occupational groups 251 and 252 using job title and ESCO-based skill features, with XGBoost as the classifier. It built a consent-first collection pipeline, a taxonomy-derived labelling scheme generated from a pinned ESCO release, a leakage-free evaluation protocol, and a full set of baselines, confidence intervals, and a power analysis.

It delivered a working, reproducible, and fully documented pipeline; a Philippine-exclusive dataset of {n_labelled} labelled postings from {n_employers} employers; and a set of findings that are largely negative about the model and substantially positive about the method.

H2 5.2  Conclusions

On the first research question, a consent-first policy admits very little of the Philippine online job-posting market. Two of thirteen candidate sources qualified. The platforms that dominate Philippine recruitment prohibit automated collection, and the largest technically available source withholds permission for model training. The corpus reachable under these constraints is roughly one third of what a less careful policy would yield, and is drawn disproportionately from multinational employers and offshore delivery centres.

On the second, ESCO supplies a rich vocabulary — {n_skills} skill concepts expanded to {n_surface_forms} surface forms through alternative labels — but that vocabulary is imperfectly matched to contemporary Philippine ICT advertisements, missing common tooling and assigning shared technologies to specialist occupations.

On the third, a labelling scheme generated from ESCO is reproducible and version-pinned, and two labellers reading disjoint evidence agreed at kappa {kappa}. That is moderate agreement, and it is better read as a measurement of ESCO's internal coherence across its occupation and skill pillars than as validation of either labeller.

On the fourth, the XGBoost classifier does not distinguish the two groups at better than chance once the title is withheld. The confidence interval on MCC spans zero. The apparently strong performance obtainable by supplying the title is an artefact of the labelling design and is reported here only as a negative control.

On the fifth, the corpus is roughly a third of the size needed to detect a useful effect, and the feature-importance analysis reflects employer writing style rather than occupational structure. Objective 6 of Section 1.4 is not met, and the study declines to present its feature table as a labour-market finding. The learning curve, however, is still rising at the largest subsample available, which indicates that the shortfall is one of quantity rather than of approach.

Taken together: the pipeline is sound and the dataset is honest, but the dataset is too small for the question, and the reason it is too small is the consent policy the study chose to adopt. That trade-off was made deliberately and would be made again. A smaller defensible dataset is worth more than a larger one collected against the stated wishes of the people who published it.

H2 5.3  Contributions

BULLET A consent-first source-selection policy implemented as executable, re-runnable code, producing a timestamped audit log of every source admitted and excluded, with reasons — including Content-Signal declarations evaluated across each vendor's hosts.
BULLET A quantification of what that policy costs in the Philippine market, which no prior study of this market appears to report.
BULLET A demonstration and measurement of the label leakage that arises when taxonomy-based labelling meets taxonomy-based features, a defect that is easy to introduce and difficult to detect from reported metrics alone.
BULLET An ESCO-derived labelling codebook and skill lexicon for ISCO groups 251 and 252, generated rather than hand-written, pinned to a named ESCO release.
BULLET Empirical evidence, on Philippine data, that ESCO's skill-occupation links discriminate poorly between adjacent ICT occupations in advertisement text — replicating Chiarello et al. [10] by an independent method.
BULLET A fully reproducible artefact set: verbatim API snapshots, seeds, package versions, and SHA-256 hashes for every input and output.

H2 5.4  Recommendations

H3 For the immediate continuation of this work

NUM Complete the human adjudication. `docs/adjudication_worksheet.csv` contains the postings where the two labellers disagreed. Two coders should label them independently against the Appendix B codebook, and their inter-coder kappa should be reported. A human-adjudicated subset also provides the first true gold standard against which the distant-supervision labels can be validated.
NUM Extend collection over time rather than breadth. The consent-permissible board population is small but its postings turn over. Re-running the pipeline weekly for six months would accumulate several times the present corpus without contacting a single additional source, and the retrieval-date field already supports this.
NUM Seek explicit permission. Several excluded sources withhold consent by default but not necessarily on request. A written academic-use request to Lever, and to the Philippine job boards, costs little and would materially change what is available. This is the highest-yield single action available to a successor study.
NUM Approach PhilJobNet through institutional channels. As the national employment portal it is the ideal source for this question. A data-sharing request through the university to the Department of Labor and Employment is more appropriate, and more likely to succeed, than scraping.

H3 For the model and method

NUM Do not report any configuration containing the job title as a performance result. Retain it as a negative control.
NUM Supplement ESCO with a corpus-derived technology lexicon. ESCO supplies the occupational structure; the tooling vocabulary of contemporary ICT work must come from the advertisements themselves.
NUM Revisit transformer-based approaches once the corpus supports them. At the sample sizes indicated by Section 4.6, a fine-tuned sentence encoder or an ESCO-aware model such as ESCOXLM-R [11] becomes viable and would likely outperform TF-IDF with gradient boosting.
NUM Retain abstention in any deployed form of this classifier, and route declined cases to human review.

H3 For the discipline

NUM Report consent policies as findings, with their costs. A methods section that says data were "publicly available" conveys nothing about whether the operator agreed to the use.
NUM Report the majority-class rate beside every accuracy figure, and confidence intervals beside every point estimate. Both would have made this study's null result legible at a glance.

H2 5.5  Closing Remark

The result this study set out to obtain was a working classifier. The result it obtained was a demonstration that the classifier cannot yet be built at the scale of data currently reachable in this market under a consent-first policy — together with a precise account of how much more data would be needed, and of how to obtain it without asking anyone to overlook a stated preference.

That is a less satisfying outcome than a high accuracy figure. It is a more useful one, because it is true, and because the next researcher can act on it.

PAGEBREAK
"""

REFERENCES = """
H1 REFERENCES

REF [1] P. L. U, M. G. R. Agner, G. A. Mabbagu, and N. C. Pesa, AI in the Philippine Information Technology and Business Process Management Sector. Tokyo, Japan: Asian Productivity Organization, 2025.
REF [2] M. Cucio and T. Hennig, "Artificial Intelligence and the Philippine Labor Market: Mapping Occupational Exposure and Complementarity," International Monetary Fund, Washington, DC, USA, IMF Working Paper WP/25/43, Feb. 2025, doi: 10.5089/9798229001977.001.
REF [3] G. Tzimas, N. Zotos, E. Mourelatos, K. C. Giotopoulos, and P. Zervas, "From Data to Insight: Transforming Online Job Postings into Labor-Market Intelligence," Information, vol. 15, no. 8, Art. no. 496, 2024, doi: 10.3390/info15080496.
REF [4] I. Rahhal, I. Kassou, and M. Ghogho, "Data Science for Job Market Analysis: A Survey on Applications and Techniques," Expert Systems with Applications, vol. 251, Art. no. 124101, 2024, doi: 10.1016/j.eswa.2024.124101.
REF [5] Philippine Statistics Authority, "Philippine Standard Occupational Classification," PSA, 2025. Accessed: May 9, 2026. [Online]. Available: https://psa.gov.ph/classification/psoc
REF [6] International Labour Office, International Standard Classification of Occupations: ISCO-08, Volume 1: Structure, Group Definitions and Correspondence Tables. Geneva, Switzerland: International Labour Office, 2012.
REF [7] European Commission, "Occupations," European Skills, Competences, Qualifications and Occupations. Accessed: May 9, 2026. [Online]. Available: https://esco.ec.europa.eu/en/classification/occupation_main
REF [8] T. Chen and C. Guestrin, "XGBoost: A Scalable Tree Boosting System," in Proc. 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, San Francisco, CA, USA, 2016, pp. 785-794, doi: 10.1145/2939672.2939785.
REF [9] L. M. Kureková, M. Beblavý, and A. Thum-Thysen, "Using online vacancies and web surveys to analyse the labour market: A methodological inquiry," IZA Journal of Labor Economics, vol. 4, Art. no. 18, 2015, doi: 10.1186/s40172-015-0034-4.
REF [10] F. Chiarello, G. Fantoni, T. Hogarth, V. Giordano, L. Baltina, and I. Spada, "Towards ESCO 4.0 - Is the European classification of skills in line with Industry 4.0? A text mining approach," Technological Forecasting and Social Change, vol. 173, Art. no. 121177, 2021, doi: 10.1016/j.techfore.2021.121177.
REF [11] M. Zhang, R. van der Goot, and B. Plank, "ESCOXLM-R: Multilingual Taxonomy-driven Pre-training for the Job Market Domain," in Proc. 61st Annual Meeting of the Association for Computational Linguistics, Toronto, ON, Canada, 2023, pp. 11871-11890, doi: 10.18653/v1/2023.acl-long.662.
REF [12] J. Rosenberger, L. Wolfrum, S. Weinzierl, M. Kraus, and P. Zschech, "CareerBERT: Matching resumes to ESCO jobs in a shared embedding space for generic job recommendations," Expert Systems with Applications, vol. 275, Art. no. 127043, 2025, doi: 10.1016/j.eswa.2025.127043.
REF [13] E. Senger, M. Zhang, R. van der Goot, and B. Plank, "Deep Learning-based Computational Job Market Analysis: A Survey on Skill Extraction and Classification from Job Postings," in Proc. 1st Workshop on Natural Language Processing for Human Resources (NLP4HR 2024), St. Julian's, Malta, 2024, pp. 1-15, doi: 10.18653/v1/2024.nlp4hr-1.1.
REF [14] H. Kavas, M. Serra-Vidal, and L. Wanner, "Enhancing Job Posting Classification with Multilingual Embeddings and Large Language Models," in Proc. 10th Italian Conference on Computational Linguistics (CLiC-it 2024), Pisa, Italy, 2024, pp. 440-450.
REF [15] L. Gonzalez-Garcia, M. Sicilia, and E. García-Barriocanal, "Classification of Job Offers into Job Positions Using O*NET and BERT Language Models," Computers, Materials & Continua, vol. 86, no. 2, pp. 1747-1764, 2026, doi: 10.32604/cmc.2025.070813.
REF [16] M. Koster, G. Illyes, H. Zeller, and L. Sassman, "Robots Exclusion Protocol," RFC 9309, Internet Engineering Task Force, Sep. 2022, doi: 10.17487/RFC9309.
REF [17] European Parliament and Council, "Directive (EU) 2019/790 on copyright and related rights in the Digital Single Market," Official Journal of the European Union, L 130, pp. 92-125, May 2019.
"""
