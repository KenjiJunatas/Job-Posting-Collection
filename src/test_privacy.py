"""
test_privacy.py — Regression cases for the ingestion redactor.

This suite exists because the redactor runs unattended. Every case below is
either a real string observed in the collected corpus or a Philippine contact
form the corpus is likely to contain, and each one is here because getting it
wrong has a specific cost.

The failure mode that matters most is NOT under-redaction. It is
over-redaction: three separate rules in the first draft of privacy.py destroyed
legitimate corpus content while protecting nobody.

  1. A global re.I flag made [A-Z][a-z] match lowercase, so "contact center
     software", "contact us to" and "your recruiter" were all read as personal
     names — 1,762 hits across 260 distinct "names" in a single day's harvest.
     "Contact center" is the subject matter of a Philippine IT-BPM corpus.

  2. The PH-landline pattern matched bare 8-digit requisition IDs. Three IDs
     repeated 93 times each in board boilerplate were redacted as phone numbers.

  3. Corporate social handles were treated as personal profiles, so an
     employer's own Instagram link in its own posting was scrubbed 25 times.

So the suite asserts in both directions, and the KEEP cases outnumber the
REDACT cases deliberately.

Run:  python src/test_privacy.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from privacy import content_hash, redact, redact_record   # noqa: E402

# (text, expected_kind_or_None, note)
REDACT_CASES = [
    ("Please contact Juan Dela Cruz at 09171234567.", "named_contact",
     "PH surname particle: 'Dela' must not leave 'Cruz' stranded"),
    ("Contact Maria De los Santos for details.", "named_contact",
     "two-word particle"),
    ("Recruiter: Ana P. Del Rosario Jr. will reach out.", "named_contact",
     "middle initial + particle + generational suffix"),
    ("Reach out to Engr. Jose Santos.", "named_contact",
     "Philippine professional honorific"),
    ("Hiring manager Kenji Tanaka reviews applications.", "named_contact",
     "non-Filipino name, same rule"),
    ("Point of contact is Grace Lim.", "named_contact", "explicit POC phrasing"),

    ("Send your CV to juan.delacruz@acme.com", "email",
     "firstname.lastname mailbox is personal"),
    ("Write to j.delacruz@acme.com", "email", "initial.lastname mailbox"),

    ("Call +63 917 555 1234 today.", "phone", "international format"),
    ("Landline (02) 8888 1234.", "phone", "parenthesised PH area code"),
    ("Mobile 09171234567.", "phone", "bare PH mobile, the accepted exception"),
    ("Ring 0917-555-1234.", "phone", "separated PH mobile"),

    ("Profile: https://linkedin.com/in/juandelacruz", "personal_url",
     "LinkedIn /in/ is personal by definition"),
    ("See https://instagram.com/some.random.person for more.", "personal_url",
     "social handle unrelated to the employer"),
]

KEEP_CASES = [
    ("Experience with contact center software is required.",
     "'contact center' is IT-BPM subject matter, not a person"),
    ("You will support contact center operations and technologies.",
     "same, plural forms"),
    ("Contact center platforms such as Genesys and Avaya.", "vendor list"),
    ("Please contact us to learn more.", "'contact us' is not a name"),
    ("Your recruiter will share feedback via video.",
     "'your recruiter' is a role reference, not an individual"),
    ("Contact our Talent Acquisition team.", "org unit, not a person"),
    ("Contact the hiring team for details.", "role reference"),

    ("Send your resume to careers@acme.com.ph", "role mailbox is corporate"),
    ("Questions? recruiting@payscale.com", "observed in corpus; corporate"),
    ("Reach AskPeople@ClickUp.com", "observed in corpus; corporate function"),
    ("Email privacy@neweratech.com", "observed in corpus; DPO channel"),
    ("Write to ph-careers@acme.com", "compound role mailbox"),
    ("Contact support@acme.com", "role mailbox"),

    ("Requisition 86877399 refers.", "observed 93x; job ID, not a landline"),
    ("Job ID 86902236 and 86928751.", "observed; IDs"),
    ("Role open 2024 - 2026.", "year range"),
    ("Salary PHP 80,000 monthly.", "salary figure"),
    ("ISO 27001 certified environment.", "standard number"),
    ("Supports RFC 5322 parsing.", "spec number"),
]

# Cases where the employer's own social channel must survive.
ORG_CASES = [
    ({"board_token": "creatoriq", "company_name": "CreatorIQ",
      "description_text": "Follow us at https://www.instagram.com/creatoriq."},
     False, "observed 25x: employer's own Instagram is a corporate channel"),
    ({"board_token": "creatoriq", "company_name": "CreatorIQ",
      "description_text": "Reach https://www.instagram.com/some.person.here"},
     True, "unrelated handle on the same employer's posting is still personal"),
]


def main():
    failures = []
    n = 0

    print("REDACT — personal data that must be removed")
    print("=" * 72)
    for text, kind, note in REDACT_CASES:
        n += 1
        out, counts = redact(text)
        ok = kind in counts
        if not ok:
            failures.append((text, f"expected {kind}, got {counts or 'nothing'}"))
        print(f"  {'PASS' if ok else 'FAIL'}  {note}")
        if not ok:
            print(f"        in : {text}")
            print(f"        out: {out}")

    print("\nKEEP — legitimate corpus content that must survive")
    print("=" * 72)
    for text, note in KEEP_CASES:
        n += 1
        out, counts = redact(text)
        ok = not counts
        if not ok:
            failures.append((text, f"expected no redaction, got {counts}"))
        print(f"  {'PASS' if ok else 'FAIL'}  {note}")
        if not ok:
            print(f"        in : {text}")
            print(f"        out: {out}")

    print("\nORG CONTEXT — employer's own channels vs third-party profiles")
    print("=" * 72)
    for rec, expect_redaction, note in ORG_CASES:
        n += 1
        r = dict(rec)
        counts = redact_record(r)
        got = bool(counts)
        ok = got == expect_redaction
        if not ok:
            failures.append((rec["description_text"],
                             f"expected redaction={expect_redaction}, got {counts}"))
        print(f"  {'PASS' if ok else 'FAIL'}  {note}")
        if not ok:
            print(f"        out: {r['description_text']}")

    print("\nCONTENT HASH — stable across retrieval, sensitive to edits")
    print("=" * 72)
    base = {"job_title": "Backend Engineer", "job_location": "Manila, Philippines",
            "description_text": "Build APIs.", "retrieved_utc": "2026-08-26T00:00:00"}
    later = dict(base, retrieved_utc="2026-09-01T00:00:00")
    edited = dict(base, description_text="Build APIs and pipelines.")
    for label, other, want_same in [("timestamp change does not count as an edit", later, True),
                                    ("body change registers as a revision", edited, False)]:
        n += 1
        same = content_hash(base) == content_hash(other)
        ok = same == want_same
        if not ok:
            failures.append((label, f"hash same={same}, wanted {want_same}"))
        print(f"  {'PASS' if ok else 'FAIL'}  {label}")

    print("\n" + "=" * 72)
    if failures:
        print(f"{len(failures)} of {n} FAILED")
        for t, why in failures:
            print(f"  - {why}\n      {t[:80]}")
        return 1
    print(f"all {n} cases passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
