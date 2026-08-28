# Reproducibility record

Generated 2026-08-25T15:51:33+00:00

## Environment

- Python 3.12.10 on Windows 10
- pandas 3.0.5
- numpy 2.5.2
- scikit-learn 1.9.0
- xgboost 3.4.1
- scipy 1.18.1

## Random seeds

- Global seed: `20260517`, used for the XGBoost seed, all cross-validation shuffles (offset by repeat index) and the bootstrap resampler.
- 5 repeats x 5 folds of StratifiedGroupKFold, grouped on employer.
- Bootstrap: 2000 resamples, percentile intervals.

## Pipeline order

1. `src/compliance_check.py` — consent gate; writes docs/source_compliance_log.csv
2. `src/esco_build.py` — ESCO occupations, gazetteer, skill profiles
3. `src/esco_skills_expand.py` — ESCO skill lexicon with alternative labels
4. `src/discover_boards.py` — locate employer boards advertising PH vacancies
5. `src/collect.py` — retrieve full postings; writes verbatim snapshots
6. `src/build_dataset.py` — dedup, screen, label, agreement statistics
7. `src/model.py` — experiments E1-E4
8. `src/figures.py` — figures from result files
9. `src/build_docs.py` — this document, codebook, data dictionary
10. `src/build_thesis.py` — assemble the thesis document

Tests: `python src/test_location_rule.py` (Philippine-location rule).

## Artefact hashes (SHA-256)

| Artefact | Bytes | SHA-256 (first 16) |
|---|---:|---|
| `esco_ref/esco_occupations.csv` | 33,526 | `660d958866b12980` |
| `esco_ref/esco_gazetteer.csv` | 20,484 | `2c9ad52afac4fe46` |
| `esco_ref/esco_skill_profiles.csv` | 45,743 | `cefbff9ec1ec61ef` |
| `esco_ref/esco_skill_lexicon.csv` | 570,182 | `ab9f6d4c181b39ce` |
| `esco_ref/esco_manifest.json` | 451 | `eccacb05ec83aa81` |
| `data/raw/board_registry.csv` | 47,559 | `3d9d8ce55d276581` |
| `data/interim/postings_raw.csv` | 1,125,547 | `52fccfe89fe93975` |
| `data/processed/dataset.csv` | 317,967 | `54bfc4c0d2e9a2de` |
| `docs/source_compliance_log.csv` | 6,834 | `615cce73c82a1f9a` |
| `results/e1_summary.csv` | 7,048 | `4d917faa82e263a7` |
| `results/best_config.json` | 1,802 | `d975f2179d5d58bb` |

Verbatim API snapshots: **36** files, 55,795,754 bytes, in `data/raw/snapshots/`. The pipeline can be re-run end to end from these without contacting any host again.
