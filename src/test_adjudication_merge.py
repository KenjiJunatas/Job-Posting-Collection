"""
test_adjudication_merge.py — The worksheet must survive a rebuild.

docs/adjudication_worksheet.csv is the only artefact in this pipeline a human
writes into, and build_dataset.py rewrites it on every run — after each daily
harvest grows the corpus, after an ESCO version bump, after any threshold is
tuned. Until 2026-08-27 it was written with a plain to_csv, so each rerun
silently blanked human_label_251_or_252_or_out, coder_initials and note.

The bug cost nothing only because the worksheet was still empty. Completing it
is the first recommendation of Chapter V, so the window in which this is
harmless is closing. These cases hold the merge shut.

Run:  python src/test_adjudication_merge.py
"""

import shutil
import sys
import tempfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_dataset as bd  # noqa: E402
from build_dataset import HUMAN_COLS, WORKSHEET_COLS  # noqa: E402

EVIDENCE_COLS = [c for c in WORKSHEET_COLS if c not in HUMAN_COLS]


def _disagree(urls):
    """A minimal stand-in for the disagreement frame build_dataset produces."""
    return pd.DataFrame([{
        "board_token": "acme", "job_title": f"Engineer {i}",
        "job_location": "Manila", "source_url": u,
        "labelA_title": "251", "labelA_score": 1.0, "labelA_evidence": "engineer",
        "labelB_body": "252", "labelB_score": -1.0, "labelB_evidence": "sql",
    } for i, u in enumerate(urls)])[EVIDENCE_COLS]


def _code(tmp, url, label="251", coder="AB", note="clear 251"):
    """Simulate a human filling in one row of the worksheet."""
    ws = tmp / "adjudication_worksheet.csv"
    df = pd.read_csv(ws, dtype=str).fillna("")
    m = df.source_url == url
    df.loc[m, "human_label_251_or_252_or_out"] = label
    df.loc[m, "coder_initials"] = coder
    df.loc[m, "note"] = note
    df.to_csv(ws, index=False, encoding="utf-8")


def run_case(name, fn, failures):
    tmp = Path(tempfile.mkdtemp(prefix="adj_"))
    prev = bd.DOCS
    bd.DOCS = tmp
    try:
        fn(tmp)
        print(f"  PASS  {name}")
    except AssertionError as e:
        print(f"  FAIL  {name}\n          {e}")
        failures.append(name)
    finally:
        bd.DOCS = prev
        shutil.rmtree(tmp, ignore_errors=True)


# --- cases ------------------------------------------------------------------

def case_fresh(tmp):
    adj, carried, retired = bd.write_adjudication_worksheet(_disagree(["u1", "u2"]))
    assert len(adj) == 2, f"expected 2 rows, got {len(adj)}"
    assert (carried, retired) == (0, 0), f"nothing to carry on a fresh build, got {carried}/{retired}"
    assert list(adj.columns) == WORKSHEET_COLS, f"column order changed: {list(adj.columns)}"
    assert (adj[HUMAN_COLS] == "").all().all(), "human columns should start empty"


def case_carry_forward(tmp):
    bd.write_adjudication_worksheet(_disagree(["u1", "u2"]))
    _code(tmp, "u1", label="252", coder="JK", note="ops-heavy")
    # corpus grows; u1 is still in disagreement
    adj, carried, retired = bd.write_adjudication_worksheet(_disagree(["u1", "u2", "u3"]))
    assert carried == 1, f"expected 1 carried label, got {carried}"
    row = adj[adj.source_url == "u1"].iloc[0]
    assert row.human_label_251_or_252_or_out == "252", f"label lost: {row.to_dict()}"
    assert row.coder_initials == "JK", "coder initials lost"
    assert row.note == "ops-heavy", "note lost"
    assert (adj[adj.source_url == "u3"][HUMAN_COLS] == "").all().all(), \
        "a new row must not inherit anyone's coding"


def case_retire_not_delete(tmp):
    bd.write_adjudication_worksheet(_disagree(["u1", "u2"]))
    _code(tmp, "u1", label="251", coder="AB")
    # the labellers now agree on u1, so it leaves the worksheet
    adj, carried, retired = bd.write_adjudication_worksheet(_disagree(["u2"]))
    assert retired == 1, f"expected 1 retired row, got {retired}"
    assert "u1" not in set(adj.source_url), "u1 should have left the worksheet"
    ret = pd.read_csv(tmp / "adjudication_retired.csv", dtype=str).fillna("")
    assert list(ret.source_url) == ["u1"], f"retired file wrong: {list(ret.source_url)}"
    assert ret.iloc[0].human_label_251_or_252_or_out == "251", "retired label lost"


def case_uncoded_rows_not_retired(tmp):
    bd.write_adjudication_worksheet(_disagree(["u1", "u2"]))
    # nobody coded anything; u1 drops out
    adj, carried, retired = bd.write_adjudication_worksheet(_disagree(["u2"]))
    assert retired == 0, f"an uncoded row is not worth retiring, got {retired}"
    assert not (tmp / "adjudication_retired.csv").exists(), \
        "retired file should not be created for uncoded rows"


def case_idempotent(tmp):
    bd.write_adjudication_worksheet(_disagree(["u1", "u2"]))
    _code(tmp, "u1")
    for i in range(3):
        adj, carried, _ = bd.write_adjudication_worksheet(_disagree(["u1", "u2"]))
        assert carried == 1, f"rebuild {i + 1} lost the coding (carried={carried})"
    assert adj[adj.source_url == "u1"].iloc[0].coder_initials == "AB"


def case_no_temp_left(tmp):
    bd.write_adjudication_worksheet(_disagree(["u1"]))
    leftovers = list(tmp.glob("*.tmp"))
    assert not leftovers, f"temp files left behind: {leftovers}"


CASES = [
    ("fresh build leaves human columns empty", case_fresh),
    ("existing coding survives a rebuild", case_carry_forward),
    ("coding on a row that leaves is retired, not deleted", case_retire_not_delete),
    ("uncoded rows that leave are not retired", case_uncoded_rows_not_retired),
    ("repeated rebuilds keep the coding", case_idempotent),
    ("no .tmp file left behind", case_no_temp_left),
]


def main():
    print("=" * 72)
    print("adjudication worksheet merge")
    print("=" * 72)
    failures = []
    for name, fn in CASES:
        run_case(name, fn, failures)
    print("=" * 72)
    if failures:
        print(f"{len(failures)} of {len(CASES)} FAILED")
        return 1
    print(f"all {len(CASES)} cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
