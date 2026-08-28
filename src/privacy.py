"""
privacy.py — Data minimisation at ingestion.

The strongest privacy position available to this study is not to hold personal
data at all. A job posting is corporate content: an employer describing a role.
It is not *about* an identifiable person, and nothing in the research question
requires one. Where a posting nevertheless carries a personal identifier — a
named recruiter's direct address, a mobile number, a personal profile link —
that identifier is incidental to the vacancy and is removed before the record
is written to disk.

This matters legally as well as ethically. Under RA 10173 (Data Privacy Act of
2012, Philippines) "personal information" is any information from which the
identity of an individual is apparent or can reasonably and directly be
ascertained. A named recruiter's work mobile qualifies. A generic corporate
mailbox does not: careers@company.com identifies a function, not a person, and
is published by the employer precisely so that it will be contacted.

So the rule implemented here is a distinction, not a blanket scrub:

    ROLE-BASED corporate contact points   -> RETAINED
        careers@, jobs@, recruiting@, hr@, info@, support@, privacy@, legal@
        These are the employer's own published channels. Redacting them would
        destroy legitimate corpus content and protect no one.

    PERSON-IDENTIFYING contact points     -> REDACTED at ingestion
        firstname.lastname@, mobile numbers, personal profile URLs.
        Replaced with a stable tag, never stored, never recoverable from the
        processed corpus.

Every redaction is counted and logged, so the pipeline can state exactly how
much personal data it encountered and removed — an auditable claim rather than
an assurance. Counts are logged, never values.

Verbatim API snapshots are the one place raw text is retained, because
provenance requires it; they are quarantined by retention policy (see
docs/privacy_impact_assessment.md) and are not the analysis surface.

NOTE: this module implements technical safeguards. It is not legal advice and
does not substitute for the researcher's own review with the university's
ethics board.
"""

import hashlib
import re

# --- Role-based local parts: corporate function, not a natural person --------
ROLE_LOCALPARTS = {
    "careers", "career", "jobs", "job", "recruiting", "recruitment", "recruit",
    "hr", "humanresources", "people", "askpeople", "talent", "talentacquisition",
    "hiring", "apply", "applications", "info", "information", "contact",
    "support", "help", "helpdesk", "privacy", "dpo", "legal", "compliance",
    "admin", "administration", "hello", "hi", "team", "office", "enquiries",
    "inquiries", "general", "mail", "email", "webmaster", "noreply",
    "no-reply", "donotreply", "accommodations", "accommodation",
    "accessibility", "benefits", "payroll", "sales", "marketing", "press",
    "media", "security", "abuse", "billing", "finance", "reception",
}

EMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")

# Philippine mobile (09xx / +639xx), Philippine landline with area code, and
# generic international forms. Deliberately conservative: anything that could
# plausibly be a year range or salary figure is caught by the guard below.
PHONE_PATTERNS = [
    re.compile(r"(?:\+?63[\s.-]?|0)9\d{2}[\s.-]?\d{3}[\s.-]?\d{4}\b"),
    re.compile(r"(?:\+?63[\s.-]?)?\(?0?[2-8]\)?[\s.-]?\d{3,4}[\s.-]?\d{4}\b"),
    re.compile(r"\+\d{1,3}[\s.-]?\(?\d{2,4}\)?[\s.-]?\d{3,4}[\s.-]?\d{3,4}\b"),
]

# A LinkedIn /in/ path is a personal profile by definition — always redacted.
LINKEDIN_PERSONAL_RE = re.compile(
    r"\b(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/in/([\w%-]+)/?", re.I)

# Other social platforms host corporate and personal accounts on identical URL
# shapes, so the handle decides. An employer linking its own Instagram in its
# own job posting is publishing a corporate channel, exactly like careers@ —
# CreatorIQ's postings link instagram.com/creatoriq 25 times, and redacting that
# would protect nobody while damaging the record of who posted the vacancy.
SOCIAL_HANDLE_PATTERNS = [
    re.compile(r"\b(?:https?://)?(?:www\.)?facebook\.com/(?!pages/|groups/)([\w.]+)/?", re.I),
    re.compile(r"\b(?:https?://)?(?:www\.)?(?:twitter|x)\.com/(?!i/|home)([\w]+)/?", re.I),
    re.compile(r"\b(?:https?://)?(?:www\.)?instagram\.com/([\w.]+)/?", re.I),
]

# A named individual offered as the contact for the vacancy.
#
# The surname alternation is not decoration. Philippine surnames very commonly
# carry a particle — Dela Cruz, De los Santos, San Juan, Del Rosario — and a
# plain two-token name pattern redacts "Juan Dela" and leaves "Cruz" standing,
# which is worse than not redacting at all: it looks handled and is not.
_PARTICLE = r"(?:De\s+[Ll]a|De\s+[Ll]os|De\s+[Ll]as|Dela|Del|De|San|Santa|Sto\.?|Sta\.?)"

# Case sensitivity is load-bearing here, so the trigger phrase is the ONLY part
# matched case-insensitively — via an inline (?i:...) group rather than a global
# re.I flag.
#
# A global flag was tried first and was actively harmful: it makes [A-Z][a-z]
# match lowercase, so "contact us to", "contact center software" and "your
# recruiter" all parsed as personal names. On this corpus that fired 1,762 times
# across 260 distinct "names", nearly all false. "Contact center" is not an
# incidental phrase in a Philippine IT-BPM corpus — it is the subject matter, and
# redacting it would corrupt exactly the text the classifier reads.
_TRIGGER = (
    r"(?i:\breach out to|\bplease contact|\bcontact person(?:\s+is)?|"
    r"\bpoint of contact(?:\s+is)?|\brecruiter(?:\s+is)?|\bhiring manager(?:\s+is)?|"
    r"\bsend (?:your )?(?:cv|resume|application)[^.\n]{0,30}\bto|"
    r"\bcontact(?!\s+(?:us|center|centre|our|the|your|this|a|an|and|info|support|"
    r"details|number|form|page|list|tracing|management|centres|centers)\b))"
)

NAMED_CONTACT_RE = re.compile(
    _TRIGGER + r"[\s:,-]{0,4}"
    r"((?:Mr\.|Ms\.|Mrs\.|Dr\.|Engr\.|Atty\.)?\s?"
    r"[A-Z][a-z]{1,20}(?:\s+[A-Z]\.)?"           # given name, optional middle initial
    rf"(?:\s+{_PARTICLE})?"                       # optional surname particle
    r"\s+[A-Z][a-z]{1,20}"                        # surname
    r"(?:\s+(?:Jr\.|Sr\.|III|IV))?)"              # optional generational suffix
)

# Capitalised phrases that are titles or org units, not people. Job postings are
# full of Title Case, so a two-capitalised-word run is weak evidence on its own.
_NOT_A_NAME = re.compile(
    r"(?i)\b(?:center|centre|software|solutions?|technolog\w+|services?|systems?|"
    r"team|teams|department|group|division|manager|director|engineer|analyst|"
    r"specialist|lead|head|officer|associate|partner|operations?|support|"
    r"resources?|acquisition|talent|business|customer|client|account|product|"
    r"project|program|platform|industry|market|environments?|experience|"
    r"video|email|phone|the|us|our|your|their|and|for|via|with|this|that|"
    r"immediately|directly|number|share|all|feedback|an|to|at|is|are)\b"
)

REDACTION_TAGS = {
    "email": "[PERSONAL-EMAIL-REDACTED]",
    "phone": "[PHONE-REDACTED]",
    "personal_url": "[PERSONAL-PROFILE-REDACTED]",
    "named_contact": "[CONTACT-NAME-REDACTED]",
}

# Strings that match a phone pattern but are not phone numbers. Job postings are
# dense with years, salary bands and version numbers.
_FALSE_POSITIVE_RE = re.compile(
    r"(?i)\b(?:19|20)\d{2}\s*[-–]\s*(?:19|20)\d{2}\b"
    r"|\bphp\s*[\d,]+\b|\b[\d,]+\s*(?:php|pesos|k/mo)\b"
    r"|\bversion\s*[\d.]+\b|\biso\s*\d+\b|\brfc\s*\d+\b"
)


def _is_role_based(localpart: str) -> bool:
    """True if the mailbox names a function rather than a person."""
    lp = localpart.lower().strip(".")
    if lp in ROLE_LOCALPARTS:
        return True
    # Compound role addresses: ph-careers, careers-apac, jobs_ph, talent.ph
    parts = re.split(r"[._\-+]", lp)
    if parts and any(p in ROLE_LOCALPARTS for p in parts):
        return True
    return False


def _is_dialable(span: str) -> bool:
    """True if a digit run is written the way a phone number is written.

    An undivided run of digits is almost never a phone number in a job posting —
    it is a requisition or job ID. This corpus contained three such IDs
    ('86877399' and friends) repeated 93 times each in boilerplate, and the
    PH-landline pattern matched all of them. A real number carries structure:
    an international prefix, parenthesised area code, or separators between
    groups. Bare 09xx mobiles are the one accepted exception, because Filipino
    postings routinely write them unseparated.
    """
    s = span.strip()
    if s.startswith("+") or "(" in s:
        return True
    if re.search(r"\d[\s.\-]\d", s):
        return True
    return bool(re.match(r"^0?9\d{9}$", re.sub(r"\D", "", s)))


def _looks_like_person(localpart: str) -> bool:
    """firstname.lastname / f.lastname heuristics."""
    lp = localpart.lower()
    if _is_role_based(lp):
        return False
    if re.fullmatch(r"[a-z]{2,15}[._-][a-z]{2,20}\d{0,3}", lp):
        return True          # juan.delacruz
    if re.fullmatch(r"[a-z][._-][a-z]{2,20}", lp):
        return True          # j.delacruz
    return False


def _norm_handle(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def redact(text: str, org_hints=()):
    """Remove person-identifying contact points. Returns (clean_text, counts).

    Corporate/role-based identifiers survive; personal ones do not. Counts are
    returned so the pipeline can report exposure without logging any value.

    org_hints: names of the employer publishing the posting (board token,
    company name). A social handle matching one of these is a corporate
    channel and is kept.
    """
    if not text:
        return text or "", {}

    org_norms = {_norm_handle(h) for h in org_hints if h}
    org_norms.discard("")

    counts = {}

    def _bump(kind, n=1):
        counts[kind] = counts.get(kind, 0) + n

    # 1. Emails — decide per address.
    def _email_sub(m):
        local = m.group(1)
        if _is_role_based(local):
            return m.group(0)
        if _looks_like_person(local):
            _bump("email")
            return REDACTION_TAGS["email"]
        return m.group(0)          # ambiguous mailbox on a corporate domain

    text = EMAIL_RE.sub(_email_sub, text)

    # 2a. LinkedIn personal profiles — always personal.
    text, n = LINKEDIN_PERSONAL_RE.subn(REDACTION_TAGS["personal_url"], text)
    if n:
        _bump("personal_url", n)

    # 2b. Other social handles — corporate unless the handle is not the employer's.
    def _social_sub(m):
        handle = _norm_handle(m.group(1))
        if handle in org_norms:
            return m.group(0)
        if any(handle in o or o in handle for o in org_norms if len(o) >= 4):
            return m.group(0)
        _bump("personal_url")
        return REDACTION_TAGS["personal_url"]

    for rx in SOCIAL_HANDLE_PATTERNS:
        text = rx.sub(_social_sub, text)

    # 3. Phone numbers, guarding against years/salaries/versions/IDs.
    def _phone_sub(m):
        span = m.group(0)
        if _FALSE_POSITIVE_RE.search(span):
            return span
        digits = re.sub(r"\D", "", span)
        if not 7 <= len(digits) <= 15:
            return span
        if not _is_dialable(span):
            return span
        _bump("phone")
        return REDACTION_TAGS["phone"]

    for rx in PHONE_PATTERNS:
        text = rx.sub(_phone_sub, text)

    # 4. A named individual given as the contact for the vacancy.
    #    Guarded twice: the trigger must be a genuine contact cue, and the
    #    captured span must not contain an org/title word. Under-redacting a
    #    corporate phrase is recoverable; shredding the corpus is not.
    def _name_sub(m):
        candidate = m.group(1)
        if _NOT_A_NAME.search(candidate):
            return m.group(0)
        _bump("named_contact")
        return m.group(0).replace(candidate, REDACTION_TAGS["named_contact"])

    text = NAMED_CONTACT_RE.sub(_name_sub, text)

    return text, counts


def redact_record(rec: dict, fields=("description_text", "duties_text",
                                     "qualifications_text")):
    """Redact the free-text fields of one posting in place. Returns counts.

    The employer's own identifiers are passed as hints so its corporate social
    channels are not mistaken for personal profiles.
    """
    hints = (rec.get("board_token"), rec.get("company_name"))
    total = {}
    for f in fields:
        if f in rec and rec[f]:
            rec[f], c = redact(rec[f], org_hints=hints)
            for k, v in c.items():
                total[k] = total.get(k, 0) + v
    return total


def content_hash(rec: dict) -> str:
    """Stable hash of the substantive content, for change detection.

    Excludes retrieval timestamps so that re-seeing an unchanged posting does
    not register as an edit.
    """
    material = "␟".join(str(rec.get(k, "")) for k in (
        "job_title", "job_location", "department", "employment_type",
        "description_text", "duties_text", "qualifications_text"))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:16]


if __name__ == "__main__":
    sample = (
        "Send your CV to careers@acme.com.ph or contact Juan Dela Cruz at "
        "juan.delacruz@acme.com / +63 917 555 1234. "
        "Connect: https://linkedin.com/in/juandelacruz . "
        "Questions? recruiting@acme.com. Role open 2024 - 2026. Salary PHP 80,000."
    )
    out, c = redact(sample)
    print(out)
    print(c)
