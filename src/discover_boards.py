"""
discover_boards.py — Locate employer job boards that (a) sit on a cleared ATS
public API and (b) actually advertise Philippine vacancies.

None of the cleared ATS vendors exposes a global search endpoint, so a board
must be addressed by its employer token. This script therefore sweeps a
candidate frame of employers with a documented Philippine presence -- IT-BPM
and BPO providers, Philippine-headquartered technology firms, global shared
service centres, and offshore staffing platforms -- and keeps only the boards
that answer and that contain at least one posting located in the Philippines.

The candidate frame is deliberately recorded in this file rather than
discovered ad hoc, because the thesis has to describe its sampling frame
precisely. The frame is a *convenience* frame, and Chapter 3 says so.

CONSENT STATUS OF EACH CANDIDATE ATS (see docs/source_compliance_log.csv):

  COLLECTED
    greenhouse  boards-api.greenhouse.io  "Disallow: /embed/" only, so our
                /v1/boards/ path is permitted. No Content-Signal reservation on
                the API host or on either public board host.
    ashby       api.ashbyhq.com  robots.txt returns 401; RFC 9309 §2.3.1.3
                treats an unavailable (4xx) robots.txt as "no restrictions".
                No Content-Signal reservation. Rate-limited regardless.

  EXCLUDED -- and these exclusions are the point, not an accident:
    lever       jobs.lever.co declares
                  Content-Signal: search=yes,ai-train=no,use=reference
                together with a statement that content-signal restrictions are
                express reservations of rights under Article 4 of EU Directive
                2019/790. This study trains a classifier, which is exactly
                "ai-train". api.lever.co serves the same postings without
                repeating the reservation, but harvesting there to route around
                a reservation the operator publishes plainly would defeat its
                evident intent. Lever was the LARGEST single source of
                Philippine postings in the pilot run -- 297 of 412 retained
                postings, roughly two thirds of the corpus. It is excluded
                anyway, and the study reports the smaller dataset that results.
    smartrecruiters  robots.txt is "User-agent: * / Disallow: /", allowing only
                LinkedInBot. Never contacted.
    workable    Content-Signal: "search=yes, ai-input=yes, ai-train=no".

  Consent, not technical feasibility, decides every one of these.

Politeness: one request per board per ATS, per-host rate limiting, and a
resumable checkpoint so an interrupted sweep never re-requests what it
already has. Boards that 404 are simply employers not using that ATS.

Output: data/raw/board_registry.csv
"""

import csv
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

UA = "AdamsonU-CS-Thesis-Research/1.0 (academic, non-commercial; ESCO/ISCO occupational classification)"
TIMEOUT = 25

# Per-host minimum seconds between requests. Lever's value is not a guess: its
# robots.txt declares "Crawl-delay: 1".
HOST_DELAY = {"greenhouse": 0.35, "ashby": 0.35}


class RateLimiter:
    """One lock+timestamp per host, so hosts are throttled independently."""

    def __init__(self, delay):
        self.delay = delay
        self.lock = threading.Lock()
        self.last = 0.0

    def wait(self):
        with self.lock:
            gap = time.monotonic() - self.last
            if gap < self.delay:
                time.sleep(self.delay - gap)
            self.last = time.monotonic()


LIMITERS = {k: RateLimiter(v) for k, v in HOST_DELAY.items()}

# --- Philippine location detection -----------------------------------------
# Employer location strings are free text, so this is a two-tier rule rather
# than a flat keyword list. The distinction matters: several Philippine city
# names are not unique in the world ("San Juan" is both a Metro Manila city and
# the capital of Puerto Rico; "Santa Rosa" and "Valenzuela" likewise collide
# with places in the Americas). A flat list silently admits those, which would
# break the study's Philippine-exclusivity claim.
#
#   STRONG  unambiguous evidence of a Philippine location -> accept outright.
#   WEAK    a Philippine place name that also exists elsewhere -> accept only
#           if no competing country/territory is named in the same string.

PH_STRONG = [
    # Country name and the misspellings that genuinely occur in ATS free text.
    "philippines", "philippine", "phillipines", "philipines", "phillippines",
    "philippnes", "pilipinas", "metro manila",
    # Metro Manila and other unambiguous Philippine localities.
    "manila", "makati", "taguig", "bgc", "bonifacio global", "quezon city",
    "ortigas", "mandaluyong", "muntinlupa", "alabang", "paranaque",
    "parañaque", "pasay", "caloocan", "las pinas", "las piñas", "marikina",
    "malabon", "navotas", "pateros", "mandaue", "lapu-lapu", "cagayan de oro",
    "bacolod", "iloilo", "dasmarinas", "dasmariñas", "antipolo", "muntinlupa",
    "cavite", "bulacan", "pampanga", "batangas", "zamboanga", "dumaguete",
    "tacloban", "general santos", "butuan", "iligan", "olongapo", "tarlac",
    "baguio", "legazpi", "subic", "clark freeport", "angeles city",
    "eastwood city", "mckinley hill", "alabang muntinlupa", "pasig",
]

# Philippine place names that also exist outside the Philippines.
#
# Several candidates were removed after they produced false positives in the
# pilot sweep and are listed here so the omissions are not mistaken for
# oversights:
#   "ncr"   -- Delhi NCR (India's National Capital Region) collides exactly
#              with Metro Manila's NCR. Philippine postings that use it almost
#              always also name Manila or the Philippines, so nothing is lost.
#   "clark" -- Clark, New Jersey and Clark County, Nevada. The Philippine sense
#              is retained via the STRONG entries "clark freeport"/"pampanga".
#   "cdo"   -- also a common finance abbreviation (collateralised debt
#              obligation) appearing in banking vacancies.
#   "lipa"  -- too short and too common across languages to carry evidence.
PH_WEAK = [
    "cebu", "davao", "san juan", "valenzuela", "santa rosa", "sta rosa",
    "laguna", "rizal", "naga",
]

# If any of these appear, a WEAK match is not sufficient evidence.
COMPETING_PLACES = [
    "puerto rico", ", pr", "argentina", "chile", "peru", "mexico", "spain",
    "california", "texas", "florida", "united states", ", us", "usa",
    "japan", "venezuela", "costa rica", "colombia", "brazil",
    "guam", "trinidad", "dominican", "ecuador", "bolivia", "uruguay",
    "india", "vietnam", "indonesia", "malaysia", "thailand", "singapore",
    "australia", "new zealand", "canada", "portugal",
    # Indian metros, which recur constantly in offshore-delivery job boards.
    "noida", "delhi", "gurgaon", "gurugram", "bengaluru", "bangalore",
    "hyderabad", "chennai", "pune", "mumbai", "kolkata", "ahmedabad",
    "kochi", "coimbatore", "trivandrum", "thiruvananthapuram",
]

# US state abbreviations that commonly trail a city name ("Laguna Beach, CA").
US_STATE_SUFFIXES = [
    ", ca ", ", ny ", ", tx ", ", fl ", ", wa ", ", az ", ", nv ", ", or ",
    ", co ", ", il ", ", ga ", ", nc ", ", nj ", ", ma ", ", pa ", ", va ",
    ", oh ", ", mi ", ", mn ", ", ut ", ", md ", ", dc ",
]

# Multi-word non-Philippine places whose first word is a PH weak token.
NON_PH_COMPOUNDS = [
    "laguna beach", "laguna niguel", "laguna hills", "laguna woods",
    "santa rosa beach", "san juan capistrano", "san juan island",
    "cebu city, texas", "naga, japan",
]


# Country codes must match as whole tokens. Substring matching on ", ph" was
# accepting "Denver, Pheonix, Las Vegas" -- a real posting from the sweep --
# because ", Ph" appears inside a misspelt "Phoenix". Anchoring on word
# boundaries is the difference between a Philippine-only corpus and one that
# quietly contains Arizona.
PH_CODE_RE = re.compile(r"(?<![a-z])(ph|phl)(?![a-z])")

# Substrings that merely look Philippine, including misspellings seen in the
# wild ("Pheonix"). Removed before any matching happens.
LOOKALIKES = ("philadelphia", "phoenix", "pheonix", "phnom penh", "phuket",
              "pharmacy", "pharma", "physician", "physical", "photography")


def looks_philippine(text: str) -> bool:
    """Two-tier Philippine-location test. See the rule note above."""
    if not text:
        return False
    t = " " + " ".join(text.lower().split()) + " "
    # Neutralise strings that merely contain a Philippine token as a substring
    # of an unrelated word, before any matching happens.
    for bad in (*LOOKALIKES, *NON_PH_COMPOUNDS):
        t = t.replace(bad, " ")

    if any(tok in t for tok in PH_STRONG) or PH_CODE_RE.search(t):
        return True
    if any(tok in t for tok in PH_WEAK):
        competing = (any(c in t for c in COMPETING_PLACES)
                     or any(s in t for s in US_STATE_SUFFIXES))
        return not competing
    return False


# --- Candidate employer frame ----------------------------------------------
# Grouped by stratum so Chapter 3 can report frame composition.
FRAME = {
    # Verified by direct observation during the pilot sweep or located via
    # public web search of the ATS's own public board domains.
    "verified_ph_board": [
        "coins", "lalamove", "ninjavan", "appen", "rws", "gitlab", "thumbtack",
        "shopback-2", "shopback", "aleph", "coda", "getwingapp", "lwolf",
        "bluelightconsulting", "binance", "thortech-solutions", "cteph",
        "evismart", "neweratech", "remotecom", "opremote", "creatoriq",
        "teamified",
    ],
    "ph_itbpm_bpo_provider": [
        "concentrix", "taskus", "telusinternational", "telusdigital", "sutherland",
        "alorica", "teleperformance", "cognizant", "accenture", "genpact", "wns",
        "ttec", "ibex", "transcom", "startek", "everise", "inspiro", "iqor",
        "resultscx", "foundever", "sitel", "vxi", "qualfon", "hgs", "wipro",
        "infosys", "techmahindra", "firstsource", "conduent", "exlservice", "exl",
        "hinduja", "atento", "majorel", "webhelp", "arvato", "openaccessbpo",
        "sixeleven", "etelecare", "supportninja", "peak-support", "peaksupport",
        "helpware", "influx", "transcosmos", "callbox", "shiftsmart", "tdcx",
        "select-voicecom", "selectvoicecom", "stackph", "jobyoda",
    ],
    "ph_offshore_staffing": [
        "emapta", "kmcsolutions", "kmc", "boldr", "boldrimpact", "cloudstaff",
        "penbrothers", "satelliteoffice", "acquirebpo", "connectos",
        "isupportworldwide", "isupport", "outsourced", "microsourcing",
        "boothandpartners", "twoconnect", "remotestaff", "cyberbacker",
        "supportshepherd", "shepherd", "pearltalent", "somewhere", "athena",
        "magic", "aux", "growthassistant", "sourcefit", "d1bpo", "cloudemployee",
        "arcanys", "syntactics", "fullscale", "aspiredigital", "manilarecruitment",
        "virtualstaffing", "hellorache", "wing", "getmagic", "athenago",
    ],
    "ph_tech_startup": [
        "maya", "mayaph", "voyagerinnovations", "mynt", "gcash", "paymongo",
        "kumu", "sproutsolutions", "sprout", "firstcircle", "coinsph", "pdax",
        "growsari", "edamama", "greatdeals", "packworks", "peddlr", "etaily",
        "lista", "plentina", "salmon", "atome", "cashalo", "tala", "homecredit",
        "billease", "tonik", "seabank", "gotyme", "komo", "unobank", "tayocash",
        "dragonpay", "moneybees", "symph", "multisys", "novare", "pointwest",
        "exist", "stratpoint", "orangeapps", "sysgen", "questronix", "yondu",
        "ecpay", "angkas", "joyride", "transportify", "mober", "kalibrr",
        "bossjob", "workbank", "medgrocer", "seriousmd", "zennya", "ubx",
        "917ventures", "kroma", "xurpas", "talino",
    ],
    "global_with_ph_delivery": [
        "canva", "shopify", "grab", "grabtaxi", "sea", "shopee", "seagroup",
        "foodpanda", "deliveryhero", "trendmicro", "carousell", "traveloka",
        "zalora", "iprice", "lazada", "bytedance", "tiktok", "circles",
        "circleslife", "payoneer", "wise", "revolut", "nium", "thunes", "xendit",
        "coinbase", "kraken", "okx", "bybit", "kucoin", "bitget", "animoca",
        "deel", "remote", "oysterhr", "velocityglobal", "papayaglobal",
        "multiplier", "rippling", "omnipresent", "safeguardglobal", "globalization-partners",
        "zendesk", "freshworks", "intercom", "gorgias", "front", "automattic",
        "canonical", "mozilla", "elastic", "hashicorp", "digitalocean", "vercel",
        "netlify", "stripe", "block", "plaid", "brex", "ramp", "mercury",
        "bigcommerce", "wix", "squarespace", "webflow", "atlassian", "asana",
        "monday", "clickup", "notion", "airtable", "figma", "miro", "datadog",
        "newrelic", "sentry", "grafana", "sumologic", "splunk", "twilio",
        "sendgrid", "vonage", "bandwidth", "messagebird", "plivo", "hubspot",
        "salesforce", "klaviyo", "braze", "iterable", "segment", "amplitude",
        "mixpanel", "heap", "fullstory", "snowflake", "databricks", "fivetran",
        "dbtlabs", "airbyte", "hightouch", "census", "mongodb", "cockroachlabs",
        "planetscale", "neon", "supabase", "timescale", "redis", "couchbase",
        "singlestore", "yugabyte", "confluent", "redpanda", "temporal",
        "camunda", "github", "circleci", "buildkite", "harness", "jfrog",
        "sonarsource", "cloudflare", "fastly", "akamai", "okta", "auth0",
        "jumpcloud", "cyberark", "sailpoint", "crowdstrike", "sentinelone",
        "paloaltonetworks", "fortinet", "sophos", "rapid7", "tenable", "qualys",
        "snyk", "veracode", "checkmarx", "wiz", "orca", "lacework", "aquasec",
        "sysdig", "nutanix", "veeam", "rubrik", "cohesity", "commvault", "druva",
        "netapp", "purestorage", "juniper", "arista", "extremenetworks",
        "ubiquiti", "cisco", "servicenow", "ivanti", "zoho", "odoo", "sage",
        "xero", "intuit", "workday", "ukg", "dayforce", "bamboohr", "personio",
        "hibob", "lattice", "cultureamp", "greenhouse", "lever", "ashbyhq",
        "workable", "smartrecruiters", "jobvite", "icims", "unisys", "dxc",
        "fujitsu", "nec", "lexmark", "nokia", "ericsson", "iqvia", "optum",
        "unitedhealthgroup", "cigna", "manulife", "sunlife", "prudential",
        "axa", "allianz", "aia", "chubb", "generali", "zurich", "fwd",
        "jpmorgan", "wellsfargo", "citi", "hsbc", "standardchartered",
        "deutschebank", "bnymellon", "statestreet", "northerntrust", "macquarie",
        "anz", "westpac", "ubs", "barclays", "natwest", "maersk", "dhl",
        "fedex", "ups", "flexport", "expeditors",
    ],
    "remote_first_hiring_ph": [
        "andela", "turing", "crossover", "x-team", "xteam", "arc", "gun",
        "clevertech", "toggl", "buffer", "doist", "zapier", "invisible",
        "invisibletech", "scaleai", "surgehq", "labelbox", "superannotate",
        "encord", "welocalize", "lionbridge", "transperfect", "keywords",
        "keywordsstudios", "ptwglobal", "side", "modsquad", "liveperson",
        "assembled", "hostinger", "namecheap", "godaddy", "grammarly",
        "duolingo", "coursera", "udemy", "chegg", "quizlet", "roblox", "unity",
        "epicgames", "riotgames", "garena", "moonton", "playtika", "zynga",
        "scopely", "tripledot", "voodoo", "homa", "toptal", "upwork", "fiverr",
        "freelancer", "revelo", "terminal", "gitstart", "teladoc", "hims",
        "oscar", "carbonhealth",
    ],
}

def _load_extra_frame():
    """Optional frame extension: data/raw/candidate_tokens_extra.txt.

    Kept in a data file rather than in this module because the extension is a
    long, mechanical list of employer tokens, and because the sampling frame
    should be inspectable by a reader who does not read Python. Format is
    'token,stratum' per line; blank lines and '#' comments are ignored.
    """
    path = RAW / "candidate_tokens_extra.txt"
    extra = {}
    if not path.exists():
        return extra
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        tok, _, stratum = line.partition(",")
        tok = tok.strip().lower()
        if tok:
            extra[tok] = (stratum.strip() or "frame_extension")
    return extra


_EXTRA = _load_extra_frame()
STRATUM = {c: k for k, v in FRAME.items() for c in v}
for _tok, _st in _EXTRA.items():
    STRATUM.setdefault(_tok, _st)
ALL_CANDIDATES = sorted(set(STRATUM))


ATTEMPTS = RAW / "sweep_attempts.csv"


def already_attempted():
    """Every (ats, token) pair previously requested, hit or miss.

    Recording misses as well as hits is what makes the sweep resumable without
    re-requesting: most candidate tokens are 404s, and re-issuing thousands of
    known-404 requests on each re-run would be both slow and impolite.
    """
    done = set()
    if ATTEMPTS.exists():
        with open(ATTEMPTS, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                done.add((row["ats"], row["board_token"]))
    return done


def load_existing_registry():
    path = RAW / "board_registry.csv"
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8", errors="replace"))


# --- Per-ATS adapters: return (n_total, n_ph, sample_locations) -------------

def try_greenhouse(token):
    d = fetch_json(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs")
    jobs = d.get("jobs", [])
    locs = [(j.get("location") or {}).get("name", "") for j in jobs]
    return len(jobs), sum(looks_philippine(l) for l in locs), locs


# try_lever() was removed after the compliance re-check: jobs.lever.co declares
# "Content-Signal: ...ai-train=no...". Lever was the largest single contributor
# of Philippine postings in the pilot run, and dropping it cost roughly two
# thirds of the corpus. It is dropped anyway.


def try_ashby(token):
    d = fetch_json(f"https://api.ashbyhq.com/posting-api/job-board/{token}")
    jobs = d.get("jobs", [])
    locs = [j.get("location", "") for j in jobs]
    return len(jobs), sum(looks_philippine(l) for l in locs), locs


# NOTE: neither SmartRecruiters nor Lever appears here, by design. Both were
# technically trivial to read and both were excluded on consent grounds; see
# the module docstring and docs/source_compliance_log.csv. The absences are
# findings, not oversights.

ADAPTERS = {
    "greenhouse": try_greenhouse,
    "ashby": try_ashby,
}

FIELDS = ["discovered_utc", "ats", "board_token", "stratum",
          "n_postings_total", "n_postings_ph", "has_ph", "sample_ph_locations"]


def sweep_ats(ats, fn, ts, results, lock, skip, attempts):
    limiter = LIMITERS[ats]
    for token in ALL_CANDIDATES:
        if (ats, token) in skip:
            continue
        limiter.wait()
        try:
            n_total, n_ph, locs = fn(token)
        except urllib.error.HTTPError:
            with lock:
                attempts.append({"ats": ats, "board_token": token, "outcome": "not_found"})
            continue              # employer does not use this ATS
        except Exception as e:
            with lock:
                attempts.append({"ats": ats, "board_token": token,
                                 "outcome": f"error:{type(e).__name__}"})
            continue
        with lock:
            attempts.append({"ats": ats, "board_token": token, "outcome": "live"})
        if n_total == 0:
            continue
        ph_locs = sorted({l for l in locs if looks_philippine(l)})
        row = {
            "discovered_utc": ts,
            "ats": ats,
            "board_token": token,
            "stratum": STRATUM.get(token, ""),
            "n_postings_total": n_total,
            "n_postings_ph": n_ph,
            "has_ph": int(n_ph > 0),
            "sample_ph_locations": " | ".join(ph_locs[:6]),
        }
        with lock:
            results.append(row)
            if n_ph:
                print(f"  [PH] {ats:<12} {token:<24} {n_ph:>4}/{n_total:<5} {ph_locs[:3]}", flush=True)


def main():
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lock = threading.Lock()
    attempts = []
    skip = already_attempted()
    results = load_existing_registry()          # carry prior findings forward
    todo = sum(1 for t in ALL_CANDIDATES for a in ADAPTERS if (a, t) not in skip)

    print(f"Frame: {len(ALL_CANDIDATES)} candidate employers x {len(ADAPTERS)} ATS. "
          f"{len(skip)} pairs already attempted, {todo} to request.\n" + "=" * 70,
          flush=True)

    # One worker per host: hosts progress in parallel, each host stays serial
    # and rate-limited, which is what politeness actually requires.
    with ThreadPoolExecutor(max_workers=len(ADAPTERS)) as ex:
        futures = [ex.submit(sweep_ats, ats, fn, ts, results, lock, skip, attempts)
                   for ats, fn in ADAPTERS.items()]
        for f in futures:
            f.result()

    # append this run's attempts to the durable attempt log
    new_file = not ATTEMPTS.exists()
    with open(ATTEMPTS, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["ats", "board_token", "outcome"])
        if new_file:
            w.writeheader()
        w.writerows(attempts)

    # de-duplicate in case a prior registry row was re-observed
    seen, deduped = set(), []
    for r in results:
        key = (r["ats"], r["board_token"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append({k: r.get(k, "") for k in FIELDS})
    results = deduped
    results.sort(key=lambda r: (-int(r["n_postings_ph"] or 0), r["ats"], r["board_token"]))
    out = RAW / "board_registry.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(results)

    ph = [r for r in results if int(r["has_ph"] or 0)]
    print(f"\n{len(results)} live boards known; {len(ph)} advertise PH vacancies")
    print(f"total PH postings visible: {sum(int(r['n_postings_ph'] or 0) for r in ph)}")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
