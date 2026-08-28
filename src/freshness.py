"""
freshness.py — Refuse to analyse a corpus that is older than the ledger.

daily_harvest.py appends to data/raw/postings_ledger.csv every morning.
Nothing downstream reruns on its own, and that separation is deliberate:
ledger_to_interim.py exists precisely because choosing which slice of a
longitudinal corpus to analyse is a research decision, not plumbing.

The cost of that design is that data/processed/dataset.csv silently drifts
behind the ledger, and a stale dataset does not look stale. It loads, it
models, it prints an n — just not the current one. On 2026-08-27 the ledger
stood at 182 while dataset.csv still held the 180-row build from the previous
evening.

So the lag is not treated as a defect to be automated away. It is made loud:

  build_dataset.py   refuses if the ledger grew since the interim cut
  model.py           refuses if dataset.csv predates the interim it derives from
  model_3class.py    likewise

Every check is escapable with --allow-stale, because rebuilding a past state on
purpose is a legitimate thing to do (see ledger_to_interim.py --as-of). What is
not legitimate is doing it by accident.

The comparison runs against data/interim/selection.json, a manifest
ledger_to_interim.py writes recording which slice it cut and how many ledger
rows existed at the time. A bare row count would not do: the interim file is a
*selection* of the ledger, so under --open or --as-of it is smaller than the
ledger by design and a naive count would cry stale on a correct build.
"""

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "data" / "raw" / "postings_ledger.csv"
INTERIM = ROOT / "data" / "interim" / "postings_raw.csv"
MANIFEST = ROOT / "data" / "interim" / "selection.json"
DATASET = ROOT / "data" / "processed" / "dataset.csv"

ALLOW_STALE_FLAG = "--allow-stale"


def _row_count(path):
    """Data rows in a CSV. Counted with the csv module, not by lines: posting
    bodies contain embedded newlines, so wc -l overcounts by roughly 40x."""
    if not path or not Path(path).exists():
        return None
    csv.field_size_limit(10 ** 9)
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.reader(f)
        try:
            next(r)
        except StopIteration:
            return 0
        return sum(1 for _ in r)


def ledger_rows():
    return _row_count(LEDGER)


def dataset_rows():
    return _row_count(DATASET)


def write_selection_manifest(basis, ledger_total, selected, duplicates_dropped=0):
    """Record what slice was cut, and how big the ledger was when it was cut."""
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps({
        "basis": basis,
        "ledger_rows_at_cut": ledger_total,
        "selected": selected,
        "duplicates_dropped": duplicates_dropped,
        "cut_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }, indent=2), encoding="utf-8")


def read_selection_manifest():
    if not MANIFEST.exists():
        return None
    try:
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None


def lag_report():
    """Everything the callers need, with None where a file is absent.

    `lag` is ledger rows minus the ledger size recorded at the last interim cut
    — i.e. postings collected but never carried into the analysis pipeline. It
    is deliberately NOT ledger-minus-dataset: the dataset is smaller than the
    ledger for legitimate reasons at every stage of build_dataset.py, so that
    difference measures attrition, not staleness.
    """
    man = read_selection_manifest()
    led = ledger_rows()
    lag = None
    if man is not None and led is not None and man.get("ledger_rows_at_cut") is not None:
        lag = led - int(man["ledger_rows_at_cut"])
    return {
        "ledger_rows": led,
        "ledger_rows_at_cut": (man or {}).get("ledger_rows_at_cut"),
        "basis": (man or {}).get("basis"),
        "cut_utc": (man or {}).get("cut_utc"),
        "dataset_rows": dataset_rows(),
        "lag": lag,
    }


def _bail(headline, detail, remedy):
    """Refuse, or proceed loudly when the caller passed --allow-stale.

    These strings are deliberately plain ASCII. They are read in a Windows
    console under the default code page, where an em dash arrives as a
    replacement character, and an instruction that has to be read before it can
    be acted on is the wrong place for that to happen.
    """
    if ALLOW_STALE_FLAG in sys.argv:
        print("\n".join([f"{headline} - continuing anyway ({ALLOW_STALE_FLAG})"]
                        + detail) + "\n")
        return
    sys.exit("\n".join([f"{headline} - refusing to continue."] + detail + remedy
                       + ["", f"Or re-run with {ALLOW_STALE_FLAG} to work on the "
                              f"older corpus deliberately."]))


def assert_interim_fresh():
    """Called by build_dataset.py. The interim cut must not predate the ledger."""
    rep = lag_report()
    if rep["ledger_rows"] is None:
        return rep                      # no ledger: a pilot run off collect.py
    if rep["ledger_rows_at_cut"] is None:
        # No manifest - the interim file predates this check. Warn, do not
        # block: refusing here would break a working tree on upgrade.
        print("NOTE: data/interim/selection.json missing; cannot verify the "
              "interim cut against the ledger.\n"
              "      Run: python src/ledger_to_interim.py\n")
        return rep
    if rep["lag"] and rep["lag"] > 0:
        _bail("INTERIM IS STALE", [
            f"  ledger now                : {rep['ledger_rows']} rows",
            f"  ledger when interim cut   : {rep['ledger_rows_at_cut']} rows "
            f"({rep['cut_utc']}, {rep['basis']})",
            f"  uncarried postings        : {rep['lag']}",
        ], [
            "Refresh the cut first:",
            "  python src/ledger_to_interim.py",
        ])
    return rep


def assert_dataset_fresh():
    """Called by the model scripts. dataset.csv must not predate its interim."""
    rep = lag_report()
    if not DATASET.exists():
        sys.exit(f"{DATASET} missing - run build_dataset.py first")
    if INTERIM.exists() and DATASET.stat().st_mtime < INTERIM.stat().st_mtime:
        _bail("DATASET IS STALE", [
            f"  {INTERIM.name} rebuilt : "
            f"{datetime.fromtimestamp(INTERIM.stat().st_mtime).isoformat(timespec='seconds')}",
            f"  dataset.csv built      : "
            f"{datetime.fromtimestamp(DATASET.stat().st_mtime).isoformat(timespec='seconds')}",
        ], [
            "Rebuild it:",
            "  python src/build_dataset.py",
        ])
    if rep["lag"] and rep["lag"] > 0:
        _bail("DATASET IS STALE", [
            f"  ledger now              : {rep['ledger_rows']} rows",
            f"  ledger when interim cut : {rep['ledger_rows_at_cut']} rows ({rep['cut_utc']})",
            f"  uncarried postings      : {rep['lag']}",
        ], [
            "Refresh and rebuild:",
            "  python src/ledger_to_interim.py && python src/build_dataset.py",
        ])
    return rep


if __name__ == "__main__":
    r = lag_report()
    print(f"ledger rows          : {r['ledger_rows']}")
    print(f"ledger rows at cut   : {r['ledger_rows_at_cut']}  ({r['basis']})")
    print(f"interim cut          : {r['cut_utc']}")
    print(f"dataset rows         : {r['dataset_rows']}")
    print(f"uncarried postings   : {r['lag']}")
