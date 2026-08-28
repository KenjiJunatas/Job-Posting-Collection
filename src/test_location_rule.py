"""
test_location_rule.py — Regression tests for the Philippine-location rule.

The study's central scoping claim is that every posting in the dataset is a
Philippine vacancy. That claim rests entirely on looks_philippine(), so the
rule is tested rather than asserted. The cases below are drawn from location
strings actually observed in the collected ATS responses, plus the
international collisions the two-tier rule exists to defeat.

Run:  python src/test_location_rule.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from discover_boards import looks_philippine  # noqa: E402

CASES = [
    # --- must be accepted: unambiguous Philippine locations ----------------
    ("Taguig, Philippines", True),
    ("Manila", True),
    ("BGC, Taguig", True),
    ("BGC, Manila, Philippines", True),
    ("Remote in the Philippines", True),
    ("Makati City", True),
    ("Quezon City, Metro Manila", True),
    ("Mandaue, Cebu City", True),
    ("Angeles, Pampanga", True),
    ("Clark, Pampanga", True),
    ("Calabarzon, Philippines", True),
    ("Davao City", True),
    ("Cebu City", True),
    ("Iloilo", True),
    ("Alabang, Muntinlupa", True),

    # --- must be accepted: misspellings that occur in real ATS free text ---
    ("Phillippines - Remote", True),
    ("Remote, India; Remote, Phillipines", True),
    ("Philipines", True),

    # --- must be rejected: international collisions with PH place names ----
    ("San Juan, Puerto Rico", False),
    ("Santa Rosa, California", False),
    ("Valenzuela, Venezuela", False),
    ("Naga, Japan", False),
    ("Laguna Beach, CA", False),

    # --- must be rejected: substrings that merely look Philippine ----------
    ("Philadelphia, PA", False),
    ("Phoenix, AZ", False),
    ("Phnom Penh, Cambodia", False),

    # --- must be rejected: supranational / non-PH ---------------------------
    ("Remote - APAC", False),
    ("Singapore", False),
    ("Kuala Lumpur, Malaysia", False),
    ("Remote - European Union", False),
    ("", False),

    # --- weak token rescued by an explicit PH qualifier --------------------
    ("San Juan, Metro Manila", True),
    ("Cebu, Philippines", True),

    # --- Indian delivery centres, which dominate offshore job boards -------
    # "Delhi NCR" collides exactly with Metro Manila's NCR designation.
    ("Noida, Delhi NCR", False),
    ("Bengaluru, India", False),
    ("Gurugram, Haryana", False),
    ("Hyderabad", False),
    ("Chennai, Tamil Nadu", False),
    ("NCR", False),

    # --- other retired weak tokens -----------------------------------------
    ("Clark, NJ", False),
    ("Clark County, NV", False),
    ("Clark Freeport Zone", True),
    ("CDO Structuring Analyst, London", False),

    # --- country-code tokens must match as whole tokens --------------------
    # "Denver, Pheonix, Las Vegas" is a real location string from the sweep;
    # substring matching on ", ph" accepted it via the misspelt "Pheonix".
    ("Denver, Pheonix, Las Vegas", False),
    ("Philadelphia, Pennsylvania", False),
    ("Phuket, Thailand", False),
    ("Pharmacy Operations, Chicago", False),
    ("Makati, PH", True),
    ("Clark, PHL", True),
    ("Remote (PH)", True),
    ("Cebu City, PH", True),
]


def main():
    failures = []
    for text, expected in CASES:
        got = looks_philippine(text)
        if got != expected:
            failures.append((text, expected, got))

    for text, expected, got in failures:
        print(f"FAIL {text!r}: expected {expected}, got {got}")

    print(f"{len(CASES) - len(failures)}/{len(CASES)} location-rule cases passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
