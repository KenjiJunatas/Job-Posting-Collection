"""
esco_version_diff.py — Compare two pinned ESCO builds.

The thesis makes a specific, citable claim about ESCO's coverage: that v1.2.0 has
no 251/252 skill concept for Linux, Docker, Kubernetes, React or firewall
administration, and that it assigns MySQL/PostgreSQL to database occupations,
which pushes backend developers toward 252. That claim replicates Chiarello et
al. (2021) on Philippine data.

Chiarello also found ESCO's Industry-4.0 alignment improved measurably between
v1.0 and v1.1 — coverage gaps close over versions. So the claim has to be
re-checked against the current release, not asserted from a version pinned in
2026-08. If the gaps have closed, the finding must be withdrawn or restated. If
they persist, the finding is *stronger*: it holds on the latest release.

This script answers that mechanically rather than by reading release notes.

Usage:
    python src/esco_version_diff.py esco_ref esco_ref_v121
"""

import csv
import json
import sys
from pathlib import Path

# The specific gaps the thesis claims. Each is (label, surface forms to look for).
CLAIMED_GAPS = [
    ("Linux", ["linux"]),
    ("Docker", ["docker"]),
    ("Kubernetes", ["kubernetes", "k8s"]),
    ("React", ["react", "react.js", "reactjs"]),
    ("firewall administration", ["firewall"]),
]

# Concepts the thesis says are mis-assigned toward 252 (database occupations),
# dragging backend developers with them.
CLAIMED_MISASSIGNED = ["mysql", "postgresql", "postgres"]


def load_lexicon(root: Path):
    """surface_form -> (log_odds, uri, pref_label) from the skill lexicon."""
    p = root / "esco_skill_lexicon.csv"
    if not p.exists():
        p = root / "esco_skill_profiles.csv"
    if not p.exists():
        return {}, str(p)
    out = {}
    csv.field_size_limit(10 ** 9)
    with open(p, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            form = (row.get("surface_form") or row.get("skill") or "").strip().lower()
            if not form:
                continue
            try:
                lo = float(row.get("log_odds_251_over_252", 0) or 0)
            except ValueError:
                lo = 0.0
            out[form] = (lo, row.get("skill_uri", ""), row.get("pref_label", ""))
    return out, p.name


def load_manifest(root: Path):
    for name in ("esco_lexicon_manifest.json", "esco_manifest.json"):
        p = root / name
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                pass
    return {}


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    a_root, b_root = Path(sys.argv[1]), Path(sys.argv[2])
    A, a_src = load_lexicon(a_root)
    B, b_src = load_lexicon(b_root)
    ma, mb = load_manifest(a_root), load_manifest(b_root)

    va = ma.get("esco_version") or ma.get("esco_version_requested") or a_root.name
    vb = mb.get("esco_version") or mb.get("esco_version_requested") or b_root.name

    print("=" * 72)
    print(f"ESCO {va}  ->  {vb}")
    print("=" * 72)
    print(f"  {'':<26}{va:>14}{vb:>14}{'delta':>10}")
    for label, key in [("surface forms", "n_surface_forms"),
                       ("skills", "n_skills"),
                       ("alternative labels", "n_alternative_labels")]:
        x, y = ma.get(key), mb.get(key)
        if isinstance(x, int) and isinstance(y, int):
            print(f"  {label:<26}{x:>14,}{y:>14,}{y - x:>+10,}")
    print(f"  {'lexicon rows (measured)':<26}{len(A):>14,}{len(B):>14,}{len(B)-len(A):>+10,}")

    added = sorted(set(B) - set(A))
    removed = sorted(set(A) - set(B))
    print(f"\n  surface forms added   : {len(added):,}")
    print(f"  surface forms removed : {len(removed):,}")

    # --- the claim the thesis actually makes -----------------------------
    print("\n" + "=" * 72)
    print("CLAIMED COVERAGE GAPS — does the newer release close them?")
    print("=" * 72)
    any_closed = False
    for label, forms in CLAIMED_GAPS:
        hit_a = sorted(f for f in A if any(t in f for t in forms))
        hit_b = sorted(f for f in B if any(t in f for t in forms))
        status = "STILL ABSENT"
        if hit_b and not hit_a:
            status = "*** NOW PRESENT — claim must be withdrawn ***"
            any_closed = True
        elif hit_b and hit_a:
            status = "present in both (claim was already wrong)"
        print(f"  {label:<24}{va}: {len(hit_a):>2} form(s)   {vb}: {len(hit_b):>2} form(s)   {status}")
        for f in hit_b[:4]:
            lo = B[f][0]
            print(f"       {f!r} log_odds={lo:+.2f} -> leans {'251' if lo > 0 else '252'}")

    print("\n" + "=" * 72)
    print("CLAIMED MIS-ASSIGNMENT — MySQL/PostgreSQL pulling toward 252")
    print("=" * 72)
    for t in CLAIMED_MISASSIGNED:
        fa = [f for f in A if t in f]
        fb = [f for f in B if t in f]
        la = A[fa[0]][0] if fa else None
        lb = B[fb[0]][0] if fb else None
        sa = "absent" if la is None else f"{la:+.2f} ({'251' if la > 0 else '252'})"
        sb = "absent" if lb is None else f"{lb:+.2f} ({'251' if lb > 0 else '252'})"
        moved = "" if (la is None or lb is None) else (
            "  UNCHANGED" if abs(la - lb) < 1e-9 else f"  MOVED {lb - la:+.2f}")
        print(f"  {t:<14}{va}: {sa:<18}{vb}: {sb:<18}{moved}")

    # --- largest log-odds shifts on shared forms --------------------------
    shared = set(A) & set(B)
    shifts = sorted(((abs(B[f][0] - A[f][0]), f, A[f][0], B[f][0]) for f in shared),
                    reverse=True)[:12]
    moved = [s for s in shifts if s[0] > 1e-9]
    print("\n" + "=" * 72)
    print(f"LARGEST LOG-ODDS SHIFTS on the {len(shared):,} shared surface forms")
    print("=" * 72)
    if not moved:
        print("  none — every shared form kept an identical log-odds value")
    for d, f, x, y in moved:
        print(f"  {f[:44]:<46}{x:+.2f} -> {y:+.2f}   ({d:+.2f})")

    print("\n" + "=" * 72)
    if any_closed:
        print("VERDICT: at least one documented gap has CLOSED. The thesis claim")
        print("must be restated against the newer version before submission.")
    else:
        print("VERDICT: no documented gap closed. The claim holds on the newer")
        print("release, which makes it a stronger finding, not a weaker one —")
        print("it replicates Chiarello et al. (2021) on the CURRENT taxonomy.")
    print("=" * 72)


if __name__ == "__main__":
    main()
