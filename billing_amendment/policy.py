"""Accounting policy ``count-once-v2``: arithmetic, reservation and reconciliation. Operational only; see AMENDMENT.md.

Frozen rule:  L + H + P + r <= cap        (a token counts twice once the provider reports it)
This rule:    max(L, P) + H + r <= cap    (P once, plus what is settled here but not yet reported, plus every held reservation)
  L  settled local charges today, from the provider's own per-call receipts
  H  open, uncertain and overrun calls of today, and yesterday's unresolved ones
  P  tokens the provider reports today for the whole organization
  r  this call's reservation
The cap is not raised. If P exceeds L + H, something the ledger does not know is using the API, and the run halts."""
from hashlib import sha256
import json
import os
from pathlib import Path
from urllib.parse import urlencode

from research_swarm import live, store

NAME = "count-once-v2"
ALLOWANCE = 10_000_000          # complimentary mini tokens a UTC day; the operator confirms it in the dashboard for every grant
BUFFER = 2_000_000              # never plan to come closer than this to the allowance
TOLERANCE, SHARE = 10_000, .005
SETTLE = 3600                   # calls sent longer ago than this should be in the provider's report
FILES = ("billing_amendment/policy.py", "billing_amendment/__main__.py", "billing_amendment/pair.py", "unattended_pair/run_pair.py")
ROOT = Path(__file__).resolve().parents[1]


class Refused(RuntimeError):
    """A condition of the policy does not hold: halt. It never falls back to another rule."""


def digest():
    """The operational hash. It is separate from the studies' version and config, and a grant must name all three."""
    parts = [NAME, ALLOWANCE, BUFFER, *(sha256((ROOT / f).read_bytes()).hexdigest() for f in FILES)]
    return sha256(json.dumps(parts).encode()).hexdigest()


def limit(cap):
    """The study's own approved cap, unless the global ceiling or the buffered allowance is lower."""
    return min(cap, live.MAX_DAILY, ALLOWANCE - BUFFER)


def books(db, now):
    """(settled, held) for this UTC day."""
    day = store.utc_day(now)
    settled = db.execute("SELECT coalesce(sum(charged),0) FROM calls WHERE day=? AND status='done'", (day,)).fetchone()[0]
    settled += db.execute("SELECT coalesce(sum(amount),0) FROM crossing WHERE day=?", (day,)).fetchone()[0]
    held = db.execute("""SELECT coalesce(sum(charged),0) FROM calls WHERE status<>'done' AND
                         (day=? OR (day=date(?,'-1 day') AND status IN ('pending','uncertain','overrun')))""", (day, day)).fetchone()[0]
    return settled, held


def counted(settled, held, reported):
    if type(reported) is not int or reported < 0:
        raise Refused("no valid usage reading")
    if reported > settled + held:
        raise Refused(f"the provider reports {reported} tokens today but the ledger explains only {settled + held}")
    return max(settled, reported) + held


def reserve(db, arm, agent, amount, cap, external, seen, cursor, now, parent=None):
    """store.reserve with this daily rule. The lifetime check, the ledger row and the single transaction are the same."""
    day = store.utc_day(now)
    with store.transaction(db):
        lifetime = db.execute("SELECT coalesce(sum(charged),0) FROM calls WHERE arm=?", (arm,)).fetchone()[0]
        if lifetime + amount > db.execute("SELECT budget FROM arms WHERE name=?", (arm,)).fetchone()[0]:
            return "lifetime"
        settled, held = books(db, now)
        if counted(settled, held, external) + amount > limit(cap):
            return "daily"
        call = db.execute("""INSERT INTO calls(arm,agent,day,reserved,charged,status,seen,cursor) VALUES(?,?,?,?,?,'pending',?,?)""",
                          (arm, agent, day, amount, amount, json.dumps(seen), cursor)).lastrowid
        store.event(db, arm, agent, "dispatch", dict(call=call, seen=seen, suggested_parent=parent, reserved=amount, policy=NAME,
                                                     settled=settled, held=held, reported=external))
        return call


def usage(org, now):
    """(yesterday, today) as the provider reports them for the organization. One read-only request."""
    start = int(now // 86400) * 86400
    page = live.request("organization/usage/completions?" + urlencode(dict(start_time=start - 86400, bucket_width="1d", limit=2)),
                        os.environ["OPENAI_ADMIN_KEY"], org)
    if page["has_more"] is not False or [b["start_time"] for b in page["data"]] != [start - 86400, start]:
        raise ValueError("incomplete usage report")
    return tuple(sum(live.integer(r["input_tokens"]) + live.integer(r["output_tokens"]) for r in b["results"]) for b in page["data"])


def reconcile(db, now, reported):
    """Counting once is only safe if both records describe the same tokens, so they must agree before a study starts."""
    before, today = reported
    settled, held = books(db, now)
    counted(settled, held, today)
    slack = lambda n: max(TOLERANCE, int(SHARE * n))
    recent = db.execute("""SELECT coalesce(sum(c.charged),0) FROM calls c WHERE c.day=? AND c.status='done' AND EXISTS(SELECT 1 FROM events e
                           WHERE e.kind='dispatch' AND e.ts>=? AND json_extract(e.data,'$.call')=c.id)""", (store.utc_day(now), now - SETTLE)).fetchone()[0]
    due = settled - recent
    if today < due - slack(due):
        raise Refused(f"the provider reports {today} tokens today, but {due} were settled more than an hour ago")
    done, open_ = books_of(db, now - 86400)
    if not done - slack(done) <= before <= done + open_ + slack(done):
        raise Refused(f"yesterday does not add up: provider {before}, ledger {done} settled and {open_} held")
    return dict(today=dict(provider=today, settled=settled, held=held), yesterday=dict(provider=before, settled=done, held=open_))


def books_of(db, then):
    """(settled, held) of a finished UTC day by itself."""
    day = store.utc_day(then)
    one = lambda q: db.execute(q, (day,)).fetchone()[0]
    return (one("SELECT coalesce(sum(charged),0) FROM calls WHERE day=? AND status='done'") + one("SELECT coalesce(sum(amount),0) FROM crossing WHERE day=?"),
            one("SELECT coalesce(sum(charged),0) FROM calls WHERE day=? AND status<>'done'"))
