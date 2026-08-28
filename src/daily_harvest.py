"""
daily_harvest.py — Unattended daily collection with a re-verified consent gate.

The thesis needs a bigger corpus, and the permitted board population is small
(~36 boards). What grows the corpus is not contacting more hosts; it is
contacting the same permitted hosts over time, because vacancies turn over. A
board holding 12 postings today holds a partly different 12 next month. Run
daily for six months and the union is several times the single-day snapshot.

That is the whole design. This script is meant to run under a scheduler with no
one watching, so every property that protects the study has to be enforced in
code rather than by the operator remembering:

  FAIL CLOSED ON CONSENT.  The consent gate is re-run at the top of every
      harvest, not once at project start. A vendor can add a Content-Signal
      reservation, tighten robots.txt, or change its ToS on any given morning,
      and an unattended job that assumed yesterday's verdict would keep
      collecting straight through the refusal. If a source that was cleared
      yesterday is not cleared today, this script collects nothing from it and
      says so. If NO source clears, it exits without contacting a single host.

  APPEND, NEVER OVERWRITE.  collect.py rewrites postings_raw.csv each run,
      which is right for a one-shot study and fatal for a longitudinal one —
      day 2 would erase day 1. Here every posting is upserted into a ledger
      keyed by (ats, board_token, posting_id) carrying first_seen_utc,
      last_seen_utc, times_seen and a content hash. A posting that disappears
      from its board keeps its row and simply stops being re-seen, so the
      corpus is cumulative and the turnover itself becomes measurable.

  MINIMISE AT INGESTION.  Personal identifiers are stripped by privacy.py
      before anything reaches the ledger, and the counts are logged.

  STAY POLITE UNATTENDED.  Per-host rate limiting is inherited from
      discover_boards. One request per board per day is a trivial load, and the
      script refuses to run twice in one day unless forced.

Outputs:
  data/raw/postings_ledger.csv          cumulative, one row per posting ever seen
  data/raw/snapshots/YYYY-MM-DD/*.json  dated verbatim provenance
  logs/daily/harvest_YYYY-MM-DD.json    per-run audit record
  logs/daily/harvest.log                append-only human-readable trail
"""

import argparse
import csv
import io
import json
import sys
import traceback
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import compliance_check                                    # noqa: E402
from collect import ENDPOINTS, fetch, ph_verdict           # noqa: E402
from privacy import content_hash, redact_record            # noqa: E402
import freshness                                           # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
SNAP = RAW / "snapshots"
LOGDIR = ROOT / "logs" / "daily"
LEDGER = RAW / "postings_ledger.csv"
for d in (SNAP, LOGDIR):
    d.mkdir(parents=True, exist_ok=True)

# The sources this study is permitted to read. Anything not named here is not
# collected even if the gate would clear it — adding a source is a deliberate
# act, not something a config drift can do silently.
EXPECTED_SOURCES = {
    "greenhouse": "Greenhouse Job Board API",
    "ashby": "Ashby Job Posting API",
}

LEDGER_FIELDS = [
    "ats", "board_token", "posting_id", "company_name", "job_title",
    "job_location", "posted_date", "department", "employment_type",
    "description_text", "duties_text", "qualifications_text", "source_url",
    "ph_reason", "first_seen_utc", "last_seen_utc", "times_seen",
    "content_sha", "content_revisions", "status", "closed_utc",
    "duplicate_of",
]


def mark_duplicates(ledger):
    """Flag content-identical postings against a single canonical row.

    Employers routinely publish one requisition per headcount, so the same
    vacancy text appears under several posting ids: cteph posted an identical
    'DevOps Engineer' three times, delinea an identical 'Technical Support
    Engineer II' four times. The primary key (ats, token, posting_id) treats
    these as distinct, and it is right to — three openings is a real fact about
    the labour market and the ledger should record it.

    But they must not all enter a model. Identical bodies split across
    cross-validation folds is leakage: the classifier sees the test document
    during training. Three copies also trebles that vacancy's weight in a corpus
    of 45.

    So duplicates are marked, never deleted. The canonical row is the one seen
    first (ties broken on posting_id for determinism); the rest carry
    duplicate_of = the canonical posting_id. ledger_to_interim.py drops them by
    default and can be asked to keep them.
    """
    groups = {}
    for key, row in ledger.items():
        groups.setdefault(row.get("content_sha", ""), []).append((key, row))

    n_dupes = 0
    for sha, members in groups.items():
        if not sha or len(members) == 1:
            for _, row in members:
                row["duplicate_of"] = ""
            continue
        members.sort(key=lambda kr: (kr[1].get("first_seen_utc") or "",
                                     kr[1].get("posting_id") or ""))
        canonical = members[0][1]
        canonical["duplicate_of"] = ""
        for _, row in members[1:]:
            row["duplicate_of"] = canonical.get("posting_id", "")
            n_dupes += 1
    return n_dupes


# --------------------------------------------------------------------------
# Consent gate
# --------------------------------------------------------------------------

def verify_consent(log):
    """Re-run the full compliance gate. Returns the set of cleared ATS keys.

    compliance_check.main() prints a long report; it is captured rather than
    echoed so the daily log stays readable, and written to the run record in
    full so the evidence is preserved.
    """
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            rows = compliance_check.main()
    except Exception as e:
        log(f"CONSENT GATE FAILED TO RUN: {type(e).__name__}: {e}")
        log("Refusing to collect. No host contacted.")
        return set(), buf.getvalue(), []

    cleared_names = {r["source"] for r in rows if r["disposition"] == "COLLECT"}
    cleared_ats = {ats for ats, name in EXPECTED_SOURCES.items()
                   if name in cleared_names}

    for ats, name in EXPECTED_SOURCES.items():
        if ats in cleared_ats:
            log(f"  consent OK      {name}")
        else:
            # Not an error to handle quietly. A source dropping out is the
            # single most important thing this log can record.
            row = next((r for r in rows if r["source"] == name), None)
            why = "source absent from gate output"
            if row:
                if row.get("ai_train_declined"):
                    why = (f"Content-Signal declines ai-train: "
                           f"{row.get('content_signal') or row.get('sibling_content_signals')}")
                elif not row.get("robots_allows_target"):
                    why = f"robots.txt now disallows target ({row.get('robots_status')})"
                elif str(row.get("tos_prohibits_automated_access")).lower() != "no":
                    why = f"ToS position = {row.get('tos_prohibits_automated_access')}"
                else:
                    why = f"gate returned {row.get('disposition')}"
            log(f"  CONSENT WITHDRAWN  {name}: {why}")
            log(f"  -> {ats} will NOT be contacted today.")

    return cleared_ats, buf.getvalue(), rows


# --------------------------------------------------------------------------
# Ledger
# --------------------------------------------------------------------------

def load_ledger():
    if not LEDGER.exists():
        return {}
    csv.field_size_limit(10 ** 9)
    out = {}
    with open(LEDGER, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[(r["ats"], r["board_token"], r["posting_id"])] = r
    return out


def write_ledger(ledger):
    """Write via a temp file so an interrupted run cannot truncate the corpus."""
    tmp = LEDGER.with_suffix(".csv.tmp")
    rows = sorted(ledger.values(),
                  key=lambda r: (r["first_seen_utc"], r["ats"], r["board_token"]))
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LEDGER_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(LEDGER)


# --------------------------------------------------------------------------
# Harvest
# --------------------------------------------------------------------------

def harvest(cleared_ats, log, day, force=False, from_snapshots=None):
    reg = RAW / "board_registry.csv"
    if not reg.exists():
        log("board_registry.csv missing — run discover_boards.py first")
        return None

    with open(reg, newline="", encoding="utf-8") as f:
        boards = [r for r in csv.DictReader(f)
                  if r["has_ph"] == "1" and r["ats"] in cleared_ats]

    skipped = 0
    with open(reg, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["has_ph"] == "1" and r["ats"] not in cleared_ats:
                skipped += 1
    if skipped:
        log(f"  {skipped} PH board(s) skipped: their ATS is not cleared today")

    log(f"  contacting {len(boards)} board(s) on {sorted(cleared_ats)}")

    # Employer-host consent, resolved BEFORE ingestion rather than audited after.
    # A warning issued once the data is already on disk is not a gate: the
    # Payoneer postings had to be purged retroactively precisely because nothing
    # stopped them entering. This blocks them at the point of ingestion.
    blocked_hosts = set()
    try:
        import employer_consent as _ec
        _cache = _ec.load_cache()
        blocked_hosts = {h for h, c in _cache.items() if c.get("blocked")}
        if blocked_hosts:
            log(f"  employer consent: {len(blocked_hosts)} host(s) on the block list")
    except Exception as e:
        log(f"  employer consent cache unavailable ({type(e).__name__}) — "
            f"no employer filtering this run")

    ledger = load_ledger()
    before = len(ledger)
    daydir = SNAP / day
    daydir.mkdir(parents=True, exist_ok=True)

    if from_snapshots is not None:
        # Backfilling or reprocessing a past day must date its rows by the day
        # the host actually served them. Stamping them "now" would collapse the
        # first_seen history the longitudinal design depends on — every posting
        # would look like it appeared today, and turnover would be unmeasurable.
        ts = f"{day}T00:00:00+00:00"
    else:
        ts = datetime.now(timezone.utc).isoformat(timespec="seconds")

    stats = {"boards_ok": 0, "boards_failed": 0, "postings_seen": 0,
             "new": 0, "reseen": 0, "revised": 0, "dropped_non_ph": 0,
             "employer_declined": 0}
    redaction_totals = {}
    failures = []
    seen_keys = set()

    for i, b in enumerate(boards, 1):
        ats, token = b["ats"], b["board_token"]
        url_fn, norm = ENDPOINTS[ats]

        if from_snapshots is not None:
            # Reprocess mode: read what the host already gave us. Used after a
            # parsing or privacy-rule change, so a corrected corpus never costs
            # the hosts a second round of requests for data we already hold.
            snap = from_snapshots / f"{ats}__{token}.json"
            if not snap.exists():
                stats["boards_failed"] += 1
                failures.append({"ats": ats, "token": token,
                                 "error": "no snapshot for this day"})
                continue
            payload = json.loads(snap.read_text(encoding="utf-8"))
            stats["boards_ok"] += 1
        else:
            try:
                payload = fetch(url_fn(token))
            except Exception as e:
                stats["boards_failed"] += 1
                failures.append({"ats": ats, "token": token,
                                 "error": f"{type(e).__name__}: {e}"})
                log(f"  [{i:>2}/{len(boards)}] {ats}/{token}: FAILED {type(e).__name__}")
                continue

            (daydir / f"{ats}__{token}.json").write_text(
                json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            stats["boards_ok"] += 1

        n_new = n_re = 0
        for rec in norm(token, payload):
            ok, reason = ph_verdict(rec["job_location"])
            if not ok:
                stats["dropped_non_ph"] += 1
                continue

            # Employer's own host declines, or its policy cannot be read.
            if blocked_hosts:
                from urllib.parse import urlparse as _up
                _h = _up(rec.get("source_url") or "").netloc
                if _h and _h in blocked_hosts:
                    stats["employer_declined"] = stats.get("employer_declined", 0) + 1
                    continue

            counts = redact_record(rec)
            for k, v in counts.items():
                redaction_totals[k] = redaction_totals.get(k, 0) + v

            stats["postings_seen"] += 1
            key = (ats, token, rec["posting_id"])
            seen_keys.add(key)
            sha = content_hash(rec)
            prior = ledger.get(key)

            if prior is None:
                ledger[key] = {
                    **{k: rec.get(k, "") for k in LEDGER_FIELDS if k in rec},
                    "ats": ats, "board_token": token,
                    "posting_id": rec["posting_id"], "ph_reason": reason,
                    "first_seen_utc": ts, "last_seen_utc": ts,
                    "times_seen": 1, "content_sha": sha,
                    "content_revisions": 0, "status": "open",
                }
                stats["new"] += 1
                n_new += 1
            else:
                revised = prior.get("content_sha") != sha
                prior.update({k: rec.get(k, prior.get(k, ""))
                              for k in LEDGER_FIELDS if k in rec})
                # min/max rather than assignment, so a backfill of an earlier
                # day cannot push first_seen forwards or last_seen backwards.
                prior["first_seen_utc"] = min(prior.get("first_seen_utc") or ts, ts)
                prior["last_seen_utc"] = max(prior.get("last_seen_utc") or ts, ts)
                prior["times_seen"] = int(prior.get("times_seen") or 0) + 1
                prior["status"] = "open"
                prior["ph_reason"] = reason
                if revised:
                    prior["content_sha"] = sha
                    prior["content_revisions"] = int(prior.get("content_revisions") or 0) + 1
                    stats["revised"] += 1
                stats["reseen"] += 1
                n_re += 1

        log(f"  [{i:>2}/{len(boards)}] {ats:<11} {token:<26} "
            f"{n_new:>3} new  {n_re:>3} re-seen")

    # Postings no longer returned by a board we successfully contacted are
    # closed, not deleted. The vacancy filling is itself an observation.
    #
    # Only a live harvest may close a posting. Reprocessing an OLDER day would
    # otherwise close everything that day had not yet advertised — marking
    # postings as filled because they had not been posted yet.
    closed = 0
    if from_snapshots is None:
        contacted = {(b["ats"], b["board_token"]) for b in boards}
        ok_boards = contacted - {(f["ats"], f["token"]) for f in failures}
        for key, row in ledger.items():
            if (key[0], key[1]) in ok_boards and key not in seen_keys \
                    and row.get("status") != "closed":
                row["status"] = "closed"
                row["closed_utc"] = ts
                closed += 1
    stats["closed"] = closed
    stats["content_duplicates"] = mark_duplicates(ledger)

    write_ledger(ledger)
    stats["ledger_before"] = before
    stats["ledger_after"] = len(ledger)
    stats["unique_content"] = len(ledger) - stats["content_duplicates"]
    stats["redactions"] = redaction_totals
    stats["failures"] = failures
    # How far the analysis pipeline has fallen behind collection. Recorded, not
    # acted on: which slice of a longitudinal corpus to analyse is a research
    # decision (see ledger_to_interim.py). But an unreported lag is how a stale
    # n reaches a results table, so it goes in the day's record either way.
    stats["pipeline_lag"] = freshness.lag_report()
    return stats


# --------------------------------------------------------------------------
# Retention
# --------------------------------------------------------------------------

def enforce_retention(log, keep_days=180):
    """Delete dated snapshot directories older than the retention period.

    Verbatim snapshots are the only place unredacted posting text is held. They
    exist for provenance — a reader must be able to check that the processed
    corpus reflects what the host actually returned — but provenance does not
    require keeping them forever, and storage limitation is a principle under
    both RA 10173 and GDPR Art. 5(1)(e). The processed ledger, which is already
    minimised, is what survives.
    """
    cutoff = (datetime.now(timezone.utc) - timedelta(days=keep_days)).date()
    removed = []
    for d in SNAP.iterdir():
        if not d.is_dir():
            continue
        try:
            day = datetime.strptime(d.name, "%Y-%m-%d").date()
        except ValueError:
            continue                     # legacy flat snapshots; left alone
        if day < cutoff:
            for f in d.iterdir():
                f.unlink()
            d.rmdir()
            removed.append(d.name)
    if removed:
        log(f"  retention: removed {len(removed)} snapshot day(s) older than "
            f"{keep_days}d: {', '.join(sorted(removed)[:5])}"
            + (" ..." if len(removed) > 5 else ""))
    return removed


# --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="Daily consent-gated harvest.")
    ap.add_argument("--force", action="store_true",
                    help="run even if today's harvest already completed")
    ap.add_argument("--retention-days", type=int, default=180)
    ap.add_argument("--reprocess", metavar="YYYY-MM-DD",
                    help="rebuild the ledger from that day's stored snapshots "
                         "instead of contacting any host (use after changing a "
                         "parsing or privacy rule)")
    ap.add_argument("--skip-consent-recheck", action="store_true",
                    help=argparse.SUPPRESS)   # testing only; never in the scheduler
    args = ap.parse_args()

    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    runlog = LOGDIR / f"harvest_{day}.json"
    trail = LOGDIR / "harvest.log"
    lines = []

    def log(msg):
        stamp = datetime.now(timezone.utc).strftime("%H:%M:%S")
        line = f"{stamp} {msg}"
        lines.append(line)
        print(line, flush=True)

    snap_dir = None
    if args.reprocess:
        day = args.reprocess
        snap_dir = SNAP / day
        if not snap_dir.is_dir():
            print(f"no snapshots stored for {day} ({snap_dir})")
            return 1
        runlog = LOGDIR / f"reprocess_{day}.json"
        args.force = True

    if runlog.exists() and not args.force:
        print(f"harvest for {day} already completed ({runlog.name}); "
              f"use --force to re-run")
        return 0

    log(f"=== daily harvest {day} ===")
    record = {"day": day, "started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}

    try:
        if snap_dir is not None:
            # No host is contacted in reprocess mode, so there is nothing to
            # seek consent for: the data is already lawfully held. The gate is
            # skipped here and only here.
            log(f"REPROCESS from stored snapshots {day} — no host contacted")
            cleared, gate_out, gate_rows = set(EXPECTED_SOURCES), "", []
        elif args.skip_consent_recheck:
            log("  WARNING: consent re-check skipped (testing mode)")
            cleared, gate_out, gate_rows = set(EXPECTED_SOURCES), "", []
        else:
            log("Re-verifying consent for every source before contacting any host")
            cleared, gate_out, gate_rows = verify_consent(log)

        record["cleared_ats"] = sorted(cleared)
        record["consent_gate_output"] = gate_out

        if not cleared:
            log("NO SOURCE CLEARED CONSENT. Nothing collected. No host contacted.")
            record["result"] = "aborted_no_consent"
        else:
            stats = harvest(cleared, log, day, force=args.force,
                            from_snapshots=snap_dir)
            if stats is None:
                record["result"] = "aborted_no_registry"
            else:
                record["stats"] = stats
                record["result"] = "ok"
                log(f"  ledger {stats['ledger_before']} -> {stats['ledger_after']} "
                    f"(+{stats['new']} new, {stats['reseen']} re-seen, "
                    f"{stats['revised']} revised, {stats['closed']} closed)")
                log(f"  content duplicates flagged: {stats['content_duplicates']} "
                    f"-> {stats['unique_content']} unique postings for analysis")
                _lag = (stats.get("pipeline_lag") or {}).get("lag")
                if _lag:
                    log(f"  analysis pipeline is {_lag} posting(s) behind the "
                        f"ledger; rebuild with ledger_to_interim.py + build_dataset.py")
                elif _lag == 0:
                    log("  analysis pipeline is level with the ledger")
                if stats.get("employer_declined"):
                    log(f"  {stats['employer_declined']} posting(s) not ingested: "
                        f"the employer's own host declines ai-train or its policy "
                        f"cannot be established")
                if stats["redactions"]:
                    log(f"  personal data removed at ingestion: {stats['redactions']}")
                else:
                    log("  personal data removed at ingestion: none found")
                if stats["failures"]:
                    log(f"  {len(stats['failures'])} board(s) failed; "
                        f"they are simply re-tried tomorrow")

        # Employer-host consent. The vendor gate above checks Greenhouse and
        # Ashby; this checks the EMPLOYER whose posting it is. Payoneer declared
        # ai-train=no on its own careers host while its postings were being read
        # through Greenhouse's API — the Lever situation one level down. Running
        # it here means an employer that adds a reservation tomorrow is caught
        # the next morning rather than at the next manual audit.
        try:
            import employer_consent as _ec
            hosts = _ec.employer_hosts_in_ledger()
            if hosts:
                cache = _ec.refresh(sorted(hosts), _ec.load_cache())
                blocked = {h: cache[h] for h in hosts if cache[h].get("blocked")}
                if blocked:
                    n = sum(len(hosts[h]) for h in blocked)
                    log(f"  EMPLOYER CONSENT: {len(blocked)} host(s) now blocked, "
                        f"{n} posting(s) affected")
                    for h, c in blocked.items():
                        log(f"    {h}: {c['reason'][:70]}")
                    log("    -> run: python src/employer_consent.py --purge")
                    record["employer_consent_blocked"] = {h: c["reason"]
                                                          for h, c in blocked.items()}
                else:
                    log(f"  employer consent: {len(hosts)} host(s) checked, none declining")
        except Exception as e:
            log(f"  employer consent check failed: {type(e).__name__}: {e}")

        record["retention_removed"] = enforce_retention(log, args.retention_days)

    except Exception:
        log("UNHANDLED ERROR — harvest aborted")
        record["result"] = "error"
        record["traceback"] = traceback.format_exc()
        for ln in traceback.format_exc().splitlines():
            log("    " + ln)

    record["finished_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    record["log"] = lines
    runlog.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(trail, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    log(f"run record -> {runlog}")
    return 0 if record.get("result") == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
