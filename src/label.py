"""
label.py — Two information-disjoint labellers, plus the in-scope screen.

WHY TWO LABELLERS
-----------------
The proposal as drafted labelled each posting from its job title and then fed
the job title to the classifier as a feature. That makes the target a
deterministic function of an input: the model recovers the lookup table and
reports near-perfect accuracy that means nothing. (See docs/methodology_review.md, C1.)

The fix implemented here is to build two labellers that read *disjoint* parts
of the posting:

  Labeller A (title)  reads ONLY the job title, scored against term-level
                      evidence derived from the ESCO occupation gazetteer.
  Labeller B (body)   reads ONLY the description / duties / qualifications,
                      with every occurrence of the title string masked out,
                      scored against the ESCO skill lexicon.

Neither sees the other's evidence. Their agreement is therefore informative
rather than tautological, and is quantified with Cohen's kappa. The subset on
which they agree becomes the high-confidence evaluation set; the subset on
which they disagree is the genuine ambiguity zone, exported for human
adjudication rather than silently resolved by machine.

WHY TERM-LEVEL EVIDENCE RATHER THAN STRING MATCHING
---------------------------------------------------
ESCO's 535 occupation labels for groups 251/252 are written in ESCO's register
and miss ordinary industry variants: "backend developer", "full stack
developer", "site reliability engineer" and "network engineer" are all absent,
though "ict network engineer" and "software developer" are present. Exact
matching would abstain on a large share of real postings.

So instead of matching whole strings, the gazetteer is decomposed into token
and bigram evidence: for every term appearing in an ESCO label, a smoothed
log-odds is computed for how strongly that term leans 251 vs 252. A title is
then scored by summing evidence over its own terms. The evidence is still
entirely ESCO-derived -- no hand-written keyword list -- but it generalises to
title forms ESCO does not spell out.
"""

import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "esco_ref"
DOCS = ROOT / "docs"

# --- title normalisation ----------------------------------------------------

# NOTE: "assistant" and "associate" are deliberately NOT treated as seniority
# markers. In Philippine IT-BPM postings they are usually the role noun itself
# ("Virtual Assistant", "Executive Assistant", "Accounts Associate"); stripping
# them turns an out-of-scope clerical vacancy into a bare adjective that the
# out-of-scope screen can no longer recognise.
SENIORITY = r"""(?:^|\s)(?:senior|sr\.?|junior|jr\.?|lead|principal|staff|
    entry[- ]level|mid[- ]level|intermediate|chief|head\s+of|
    apprentice|intern|trainee|graduate|
    i{1,3}v?|iv|v|1|2|3|4|5)(?=\s|$)"""

EMPLOYMENT_NOISE = r"""(?:full[- ]time|part[- ]time|contract|contractual|
    permanent|temporary|remote|hybrid|onsite|on[- ]site|wfh|work\s+from\s+home|
    night\s+shift|day\s+shift|graveyard|urgent\s+hiring|now\s+hiring|
    open\s+for\s+pooling|pooling|php\s*[\d,]+k?)"""


def normalise_title(title: str) -> str:
    """Lowercase, strip seniority/employment noise, drop bracketed asides."""
    if not title:
        return ""
    t = title.lower()
    t = re.sub(r"[\(\[\{].*?[\)\]\}]", " ", t)        # (Remote), [Urgent], {PH}
    t = re.sub(r"\s*[-–—|/]\s*(?:ph|philippines|manila|cebu|remote|hybrid|onsite).*$", " ", t)
    t = re.sub(EMPLOYMENT_NOISE, " ", t, flags=re.X)
    t = re.sub(r"[^a-z0-9+#.\s-]", " ", t)
    t = re.sub(SENIORITY, " ", t, flags=re.X)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def terms(text: str):
    """Unigrams + bigrams, the unit of evidence for both labellers."""
    toks = [w for w in re.split(r"[\s/,]+", text) if w and len(w) > 1]
    out = list(toks)
    out += [f"{a} {b}" for a, b in zip(toks, toks[1:])]
    return out


# --- out-of-scope screen ----------------------------------------------------
# Grounded in ISCO-08 group boundaries, not in convenience. Each pattern names
# the ISCO group the posting belongs to *instead of* 251/252, so the exclusion
# is auditable rather than arbitrary.

OUT_OF_SCOPE = [
    # ISCO 351 -- ICT operations and user support technicians. This is the
    # exclusion the proposal named explicitly in its scope section.
    (r"\b(help ?desk|service ?desk|desktop support|deskside|user support|"
     r"technical support (representative|engineer|specialist|associate|agent)?|"
     r"it support|pc technician|field (service )?technician|noc (analyst|technician)|"
     r"tech support|support engineer i\b)", "351 ICT technicians"),
    # ISCO 422 / 524 -- customer service and BPO front-line roles. The
    # virtual-assistant patterns matter disproportionately here: offshore
    # staffing boards are a large part of the Philippine ATS population and
    # advertise these roles in volume.
    (r"\b(customer (service|support|experience|care|onboarding)|csr\b|"
     r"call cent(er|re)|contact cent(er|re)|collections? (agent|specialist)|"
     r"telemarketer|cold caller|chat support|email support|content moderator|"
     r"moderation (analyst|specialist)|virtual assistant|executive assistant|"
     r"personal assistant|admin assistant|legal assistant|lawyer assistant|"
     r"healthcare assistant|airbnb assistant|data entry|transcriptionist|"
     r"appointment setter|inside sales|customer success|client (relations|success)|"
     r"escalation|team leader|onboarding (&|and)? ?activation|"
     r"general virtual|aspiring general)", "422/524 clerical & service"),
    # ISCO 243 / 122 -- sales and marketing.
    (r"\b(sales|account (executive|manager|director)|business development|"
     r"marketing|brand |social media|copywriter|content writer|content strategist|"
     r"growth (manager|lead|operator)|partnerships?|public relations|"
     r"demand generation|lead generation|e-?commerce specialist|"
     r"seo (specialist|analyst)?$)", "243/122 sales & marketing"),
    # ISCO 241/331/121 -- finance, accounting, HR, administration.
    (r"\b(accountant|accounting|bookkeep|finance|financial analyst|payroll|"
     r"tax |audit|treasury|recruit(er|ment)|talent acquisition|sourcing specialist|"
     r"human resources?|hr \w+|people operations|admin(istrative)? (assistant|officer)|"
     r"office manager|procurement|legal counsel|paralegal)", "241/331/121 finance, HR, admin"),
    # ISCO 133 -- ICT service managers (management, not professional practice).
    (r"\b(chief (technology|information|digital) officer|cto\b|cio\b|"
     r"it manager|it director|engineering manager|director of engineering|"
     r"vp of engineering|head of (engineering|technology|it)|delivery manager|"
     r"project manager|program manager|scrum master|product (manager|owner))",
     "133/122 ICT & project management"),
    # Clearly unrelated occupations that appear in IT-BPM employers' boards.
    (r"\b(nurse|physician|pharmacist|medical (coder|biller|scribe)|"
     r"driver|rider|warehouse|logistics (coordinator|associate)|"
     r"teacher|tutor|trainer|instructional designer|"
     r"graphic designer|video editor|animator|illustrator|"
     r"architect \(building\)|civil engineer|mechanical engineer|"
     r"electrical engineer|industrial engineer|chemical engineer)",
     "other ISCO major groups"),
]


def out_of_scope_reason(title: str):
    """Screen a posting out of the 251/252 frame.

    Applied to the raw lowercased title *and* the normalised form. Testing both
    matters: normalisation removes bracketed asides and grade markers that
    sometimes carry the only occupational signal ("Analyst (Collections)"),
    while the raw string retains punctuation the patterns rely on.
    """
    raw = re.sub(r"\s+", " ", (title or "").lower()).strip()
    norm = normalise_title(title)
    for pattern, isco in OUT_OF_SCOPE:
        if re.search(pattern, raw) or re.search(pattern, norm):
            return isco
    return None


# --- evidence construction --------------------------------------------------

def build_title_evidence(gazetteer_path=REF / "esco_gazetteer.csv", alpha=0.5):
    """
    Term-level log-odds from the ESCO occupation gazetteer.

    For each unigram/bigram appearing in ESCO's labels, count how many 251
    labels and how many 252 labels contain it, normalise by group size, and
    take a smoothed log-odds. Positive leans 251, negative leans 252.
    """
    c = {"251": defaultdict(float), "252": defaultdict(float)}
    n = {"251": 0, "252": 0}
    with open(gazetteer_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["ambiguous"] == "1":
                continue                        # label maps to both groups
            g = row["group"]
            if g not in c:
                continue
            n[g] += 1
            for t in set(terms(row["label"])):
                c[g][t] += 1.0

    ev = {}
    # sorted(), not set iteration. Python randomises string hashing per process,
    # so a bare set gives this dict a different insertion order on every run —
    # which propagates into the regex alternation built from it at line ~299 and
    # makes the whole pipeline non-reproducible.
    for t in sorted(set(c["251"]) | set(c["252"])):
        a = c["251"][t] / max(n["251"], 1)
        b = c["252"][t] / max(n["252"], 1)
        ev[t] = math.log((a + alpha / max(n["251"], 1)) / (b + alpha / max(n["252"], 1)))
    return ev, n


# Short surface forms that are ordinary English words or acronyms with a
# dominant non-technical sense. Matching these inside a job advertisement
# produces noise, not evidence -- "data", "access", "chef" and "salt" all name
# real technologies in ESCO but occur far more often in their plain sense.
# Everything NOT on this list survives, including genuinely discriminative
# short forms (sql, php, css, git, dns, ios, java, perl, bash, ldap, cisco),
# which a blanket minimum-length rule would have discarded.
AMBIGUOUS_SHORT_FORMS = {
    # common English words that are also product names
    "data", "access", "chef", "salt", "less", "hack", "ethics", "agile",
    "maths", "stats", "spark", "swift", "turing", "sequel", "cops", "curl",
    "crypto", "supra", "dylan", "occam", "myrtle", "trojan", "seed7", "pos",
    "pow", "ort", "sai", "vam", "cta", "ann", "spe", "spl", "rdb", "hitask",
    "any.do", "trello", "toggl", "prezi", "emaze", "snagit", "picasa",
    # acronyms whose dominant sense is not the ESCO one
    "apl", "cmm", "dmx", "dsp", "ide", "idl", "nec", "sk1", "x10", "ppc",
    "qfx", "qve", "pdi", "owb", "odi", "mdx", "ocl", "byod", "caas", "saas",
    "gdpr", "cobit", "iplan", "staf", "dids", "ioms", "pikt", "tacl",
}


def build_skill_evidence(lexicon_path=REF / "esco_skill_lexicon.csv",
                         fallback=REF / "esco_skill_profiles.csv"):
    """
    Surface-form -> (log_odds, skill_uri) from the ESCO skill lexicon.

    Retention rule: multi-word forms need >= 5 characters; single-word forms
    need >= 3 characters and must not be on the ambiguity stoplist above.
    Matching is word-bounded (see BodyLabeller), so a short form cannot match
    inside a longer word -- the risk being guarded against here is a short form
    that is a legitimate word on its own, which length alone cannot detect.
    """
    ev = {}
    path = lexicon_path if lexicon_path.exists() else fallback
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            form = (row.get("surface_form") or row.get("skill") or "").strip().lower()
            if not form or form in AMBIGUOUS_SHORT_FORMS:
                continue
            if " " in form:
                if len(form) < 5:
                    continue
            elif len(form) < 3:
                continue
            lo = float(row["log_odds_251_over_252"])
            uri = row.get("skill_uri", row.get("pref_label", form))
            prev = ev.get(form)
            if prev is None or abs(lo) > abs(prev[0]):
                ev[form] = (lo, uri)
    return ev, path.name


# --- Labeller A: title only -------------------------------------------------

class TitleLabeller:
    """Reads the job title and nothing else."""

    def __init__(self, evidence, gazetteer_path=REF / "esco_gazetteer.csv",
                 margin=0.60):
        self.ev = evidence
        self.margin = margin
        self.exact = {}
        with open(gazetteer_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["ambiguous"] != "1":
                    self.exact[row["label"].strip().lower()] = row["group"]

    def label(self, title: str):
        nt = normalise_title(title)
        if not nt:
            return {"label": None, "score": 0.0, "basis": "empty_title", "evidence": []}

        if nt in self.exact:
            g = self.exact[nt]
            score = 4.0 if g == "251" else -4.0
            # evidence is always [(term, weight)] so callers can format it
            # uniformly regardless of which branch produced the label
            return {"label": g, "score": score,
                    "basis": "esco_gazetteer_exact", "evidence": [(nt, score)]}

        # sorted(), not set iteration: the evidence STRING written to
        # dataset.csv is assembled from this list, and a bare set reorders it
        # per process. Labels were unaffected (verified over three runs), but
        # the file was not byte-reproducible, which is enough to make an
        # examiner doubt everything else.
        hits = [(t, self.ev[t]) for t in sorted(set(terms(nt))) if t in self.ev]
        if not hits:
            return {"label": None, "score": 0.0, "basis": "no_esco_term_evidence",
                    "evidence": []}

        # Bigrams carry more occupational meaning than unigrams ("network
        # engineer" is more informative than "network" plus "engineer").
        score = sum(v * (1.6 if " " in t else 1.0) for t, v in hits)
        # Total sort key so equal-magnitude terms tie-break deterministically.
        top = sorted(hits, key=lambda kv: (-abs(kv[1]), kv[0]))[:6]
        if abs(score) < self.margin:
            return {"label": None, "score": score, "basis": "below_margin",
                    "evidence": top}
        return {"label": "251" if score > 0 else "252", "score": score,
                "basis": "esco_term_evidence", "evidence": top}


# --- Labeller B: body only, title masked ------------------------------------

class BodyLabeller:
    """Reads description/duties/qualifications with the title masked out."""

    def __init__(self, evidence, margin=1.0, min_hits=3):
        self.ev = evidence
        self.margin = margin
        self.min_hits = min_hits
        # Sort key is TOTAL: length descending, then the form itself. Sorting by
        # length alone leaves equal-length forms in dict order, and Python's sort
        # is stable, so that order survives into the alternation. In a regex
        # alternation the first matching branch wins, so two equal-length surface
        # forms that both match at a position resolve differently between runs —
        # a different ESCO skill is recorded, and the label can change.
        #
        # This was the root cause of build_dataset.py producing a different
        # dataset.csv on every run (2026-08-26).
        forms = sorted(evidence, key=lambda f: (-len(f), f))
        # One alternation, longest-first, so "database administration" wins
        # over "database" and each span is consumed once.
        self.rx = re.compile(
            r"(?<![a-z0-9])(" + "|".join(re.escape(f) for f in forms) + r")(?![a-z0-9])")

    @staticmethod
    def mask_title(body: str, title: str) -> str:
        """Remove the title and its constituent phrases from the body text.

        Without this the two labellers are not independent: job ads routinely
        restate the title in the first line of the description.
        """
        if not title:
            return body
        b = body
        nt = normalise_title(title)
        # Deterministic order, longest first. Masking is destructive — removing
        # one phrase changes whether an overlapping phrase still matches — so set
        # iteration order would alter the masked body between runs.
        phrases = sorted({title.strip().lower(), nt} | set(terms(nt)),
                         key=lambda s: (-len(s), s))
        for phrase in phrases:
            if len(phrase) < 4:
                continue
            b = re.sub(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])",
                       " ", b, flags=re.I)
        return b

    def label(self, body: str, title: str = ""):
        text = self.mask_title((body or "").lower(), title)
        seen = {}
        for m in self.rx.finditer(text):
            form = m.group(1)
            lo, uri = self.ev[form]
            seen.setdefault(uri, (form, lo))       # count each ESCO skill once

        if len(seen) < self.min_hits:
            return {"label": None, "score": 0.0, "basis": "insufficient_skill_evidence",
                    "n_skills": len(seen), "evidence": []}

        score = sum(lo for _, lo in seen.values())
        # Normalise by evidence count so long ads do not dominate short ones.
        norm = score / math.sqrt(len(seen))
        top = sorted(((f, lo) for f, lo in seen.values()), key=lambda kv: -abs(kv[1]))[:8]
        if abs(norm) < self.margin:
            return {"label": None, "score": norm, "basis": "below_margin",
                    "n_skills": len(seen), "evidence": top}
        return {"label": "251" if norm > 0 else "252", "score": norm,
                "basis": "esco_skill_evidence", "n_skills": len(seen), "evidence": top}


# --- agreement statistics ---------------------------------------------------

def _committed(v):
    """True when a labeller actually returned a class.

    Guards against pandas' NaN, which is truthy and would otherwise be counted
    as a committed label and then break comparison against the string classes.
    """
    return isinstance(v, str) and v in ("251", "252")


def cohens_kappa(a, b):
    """Cohen's kappa on the pairs where both labellers committed to a class."""
    pairs = [(x, y) for x, y in zip(a, b) if _committed(x) and _committed(y)]
    if not pairs:
        return float("nan"), 0
    cats = sorted({c for p in pairs for c in p})
    n = len(pairs)
    obs = sum(1 for x, y in pairs if x == y) / n
    exp = sum((sum(1 for x, _ in pairs if x == c) / n) *
              (sum(1 for _, y in pairs if y == c) / n) for c in cats)
    if exp == 1.0:
        return 1.0, n
    return (obs - exp) / (1 - exp), n


if __name__ == "__main__":
    ev_t, n_t = build_title_evidence()
    ev_s, src = build_skill_evidence()
    print(f"title evidence : {len(ev_t)} terms from {sum(n_t.values())} ESCO labels "
          f"({n_t['251']} x251 / {n_t['252']} x252)")
    print(f"skill evidence : {len(ev_s)} surface forms from {src}")

    tl, bl = TitleLabeller(ev_t), BodyLabeller(ev_s)
    for t in ["Senior Software Engineer (Backend)", "Database Administrator III",
              "Network Engineer - Manila", "Full Stack Developer",
              "Customer Service Representative", "IT Helpdesk Support",
              "Site Reliability Engineer", "Systems Administrator (Linux)"]:
        oos = out_of_scope_reason(normalise_title(t))
        r = tl.label(t)
        print(f"  {t:42} -> {r['label']} ({r['score']:+.2f}, {r['basis']})"
              + (f"  [OUT: {oos}]" if oos else ""))
