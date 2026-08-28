# Data dictionary — `data/processed/dataset.csv`

Rows: **50**  ·  Columns: **25**  ·  Employers: **23**

One row per Philippine job posting that survived deduplication, the out-of-scope screen and the ICT-evidence requirement.

| Column | Type | Non-null | Distinct | Meaning |
|---|---|---:|---:|---|
| `ats` | str | 50 | 2 | Applicant tracking system the posting was retrieved from (greenhouse | ashby). |
| `board_token` | str | 50 | 23 | Employer's board identifier on that ATS. Used as the CV grouping key. |
| `company_name` | str | 50 | 23 | Employer name as published by the ATS. |
| `posting_id` | str | 50 | 50 | Vendor's identifier for the vacancy. With `ats`, uniquely identifies a posting. |
| `job_title` | str | 50 | 49 | Job title exactly as published. |
| `scope_basis` | str | 50 | 3 | Which evidence admitted the posting to scope: body, title, or body+title. |
| `norm_title` | str | 50 | 49 | Title after normalisation (lowercased, seniority and employment-noise removed). |
| `job_location` | str | 50 | 24 | Location string as published. The Philippine-exclusivity rule is applied to this field. |
| `posted_date` | str | 50 | 49 | Publication timestamp where the ATS supplies one, else retrieval date. |
| `department` | str | 50 | 32 | Employer-assigned department/team. Documentation only; not a feature. |
| `employment_type` | str | 9 | 2 | Employment type where published. Documentation only; not a feature. |
| `body` | str | 50 | 50 | Concatenated description, duties and qualifications text, HTML stripped. |
| `source_url` | str | 50 | 50 | Public URL of the original posting. Provenance and verification. |
| `retrieved_utc` | str | 50 | 1 | UTC timestamp of retrieval. |
| `labelA_title` | float64 | 45 | 2 | Labeller A's class (251/252) from the title alone, or blank if it abstained. |
| `labelA_score` | float64 | 50 | 37 | Labeller A's signed ESCO term-evidence score. Positive leans 251. |
| `labelA_basis` | str | 50 | 3 | How Labeller A decided: gazetteer exact match, term evidence, or abstention reason. |
| `labelA_evidence` | str | 50 | 40 | Top contributing title terms with their weights. |
| `labelB_body` | float64 | 12 | 2 | Labeller B's class from the body alone with the title masked, or blank. |
| `labelB_score` | float64 | 50 | 35 | Labeller B's evidence-count-normalised ESCO skill score. Positive leans 251. |
| `labelB_basis` | str | 50 | 3 | How Labeller B decided, or why it abstained. |
| `labelB_n_skills` | int64 | 50 | 13 | Distinct ESCO 251/252 skill concepts matched in the body. |
| `labelB_evidence` | str | 34 | 34 | Top contributing ESCO skill surface forms with their weights. |
| `label` | float64 | 45 | 2 | TARGET. Labeller A's title-derived class. Distant supervision, not expert ground truth. |
| `label_source` | str | 50 | 4 | Provenance of the target, including whether Labeller B corroborated it. |

## Fields collected but deliberately excluded from the feature set

`company_name`, `board_token`, `job_location`, `posted_date`, `department`, `employment_type` and `source_url` are retained for documentation, deduplication, grouping and traceability. None is used as a predictive feature. Employer identity in particular would let the model memorise which company posts which kind of role rather than learn the occupational distinction, which is why it is used as the cross-validation *grouping* key instead.
