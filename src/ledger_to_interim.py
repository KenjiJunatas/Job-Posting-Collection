"""
ledger_to_interim.py — Bridge the cumulative ledger into the analysis pipeline.

daily_harvest.py accumulates every posting ever seen into
data/raw/postings_ledger.csv. build_dataset.py expects the single-run shape that
collect.py produces, data/interim/postings_raw.csv. This script is the join
between them, and it exists as a separate step rather than as a flag on either
side because the choice it makes is a research decision, not plumbing.

The decision is which slice of a longitudinal corpus to analyse:

  --all       (default) every posting ever observed, open or closed. This is
              the right default for a study whose binding constraint is sample
              size: a vacancy that closed last month is still a valid instance
              of how a Philippine employer described an ICT role.

  --open      only postings still live on their board. Smaller, but it is the
              snapshot a reader would reproduce by visiting the boards today.

  --as-of D   every posting first seen on or before date D. Makes any past day
              reproducible, and lets the learning curve be computed against
              real accumulation rather than by subsampling.

Closed postings are retained in the ledger precisely so this choice stays
available. Deleting them would silently make --all and --open the same thing.

Writes data/interim/postings_raw.csv, after which the existing pipeline runs
unchanged:  build_dataset.py -> model.py -> figures.py
"""

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from freshness import write_selection_manifest  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "data" / "raw" / "postings_ledger.csv"
INTERIM = ROOT / "data" / "interim"
INTERIM.mkdir(parents=True, exist_ok=True)

# The schema collect.py emits and build_dataset.py consumes.
OUT_FIELDS = ["ats", "board_token", "posting_id", "job_title", "company_name",
              "job_location", "posted_date", "department", "employment_type",
              "description_text", "duties_text", "qualifications_text",
              "source_url", "retrieved_utc", "ph_reason"]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--all", action="store_true", default=True,
                   help="every posting ever observed (default)")
    g.add_argument("--open", action="store_true",
                   help="only postings still live on their board")
    g.add_argument("--as-of", metavar="YYYY-MM-DD",
                   help="postings first seen on or before this date")
    ap.add_argument("--keep-duplicates", action="store_true",
                    help="keep content-identical postings (default: drop them, "
                         "keeping the first-seen copy of each)")
    args = ap.parse_args()

    if not LEDGER.exists():
        sys.exit(f"no ledger at {LEDGER} — run daily_harvest.py first")

    csv.field_size_limit(10 ** 9)
    with open(LEDGER, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    total = len(rows)
    if args.open:
        rows = [r for r in rows if r.get("status") != "closed"]
        basis = "open postings only"
    elif args.as_of:
        rows = [r for r in rows if (r.get("first_seen_utc") or "")[:10] <= args.as_of]
        basis = f"first seen on or before {args.as_of}"
    else:
        basis = "all postings ever observed"

    # Content-identical postings are dropped before analysis. An employer
    # publishing one requisition per headcount produces several posting ids
    # carrying the same text; feeding all of them to a 45-row corpus both
    # over-weights that vacancy and leaks it across cross-validation folds.
    # The first-seen copy is kept, so no vacancy disappears.
    n_dupes = 0
    if not args.keep_duplicates:
        kept = [r for r in rows if not (r.get("duplicate_of") or "").strip()]
        n_dupes = len(rows) - len(kept)
        rows = kept

    out = []
    for r in rows:
        rec = {k: r.get(k, "") for k in OUT_FIELDS}
        # build_dataset expects a single retrieval timestamp per row; for a
        # cumulative corpus the meaningful one is when the posting entered it.
        rec["retrieved_utc"] = r.get("first_seen_utc", "")
        out.append(rec)

    dest = INTERIM / "postings_raw.csv"
    with open(dest, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=OUT_FIELDS)
        w.writeheader()
        w.writerows(out)

    # Record what was cut and how big the ledger was at the time. build_dataset.py
    # and the model scripts compare against this rather than against a raw row
    # count, which --open and --as-of would make meaningless. See freshness.py.
    write_selection_manifest(basis, total, len(out), n_dupes)

    employers = len({r["board_token"] for r in out})
    first = min((r["retrieved_utc"] for r in out if r["retrieved_utc"]), default="?")
    last = max((r["retrieved_utc"] for r in out if r["retrieved_utc"]), default="?")
    print(f"selection : {basis}")
    if n_dupes:
        print(f"duplicates: {n_dupes} content-identical posting(s) dropped "
              f"(first-seen copy kept; --keep-duplicates to retain)")
    print(f"ledger    : {total} rows -> {len(out)} selected")
    print(f"employers : {employers}")
    print(f"first seen: {first[:10]}   most recent first-seen: {last[:10]}")
    print(f"-> {dest}")
    print("\nnext: python src/build_dataset.py && python src/model.py")


if __name__ == "__main__":
    main()
