"""Proposed accounting policy ``count-once-v1``. NOT ACTIVE: nothing in this package calls it and ``reserve`` refuses to run.

Today every call must satisfy   L + H + P + O + r <= cap,   so a token counts twice once the provider reports it.
Proposed:                       max(L + H, P) + O + r <= cap.
  L  settled local charges today, from the provider's own per-call receipts     H  open and uncertain reservations
  P  tokens the provider reports today for this project                         O  the same for everything else
  r  this call's reservation
See ACCOUNTING_POLICY.md for the conditions, the reasoning and what activation needs."""
from dataclasses import dataclass
import json
import os
from urllib.parse import urlencode

from research_swarm import live, store

VERSION = "count-once-v1"
ACTIVE = False                      # only the owner's separate approval may change this
CEILING, BUFFER = 8_000_000, 2_000_000
TOLERANCE, TOLERANCE_SHARE = 10_000, .005


class Refused(RuntimeError):
    """A condition of the policy does not hold: halt, do not fall back silently."""


@dataclass(frozen=True)
class Attested:
    """What the operator checked in the dashboard today."""
    allowance: int                  # complimentary tokens per UTC day for this model group
    dedicated: bool                 # every request in this project goes through the shared ledger
    others_idle: bool               # nothing else in the organization will use the allowance today
    outside: int                    # tokens the rest of the organization had used when the run started


def cap(a, granted):
    """Never above 8M, never within 2M of the verified allowance, never above the owner's grant."""
    if any(type(v) is not int or v < 0 for v in (a.allowance, a.outside, granted)):
        raise Refused("allowance, outside use and granted cap must be whole numbers")
    return max(0, min(CEILING, a.allowance - BUFFER, granted))


def reconciled(settled, held, reported):
    """Did an earlier study day add up? ``held``: reservations of calls whose real use is unknown."""
    slack = max(TOLERANCE, int(TOLERANCE_SHARE * settled))
    return settled - slack <= reported <= settled + held + slack


def counted(attested, local, held, project, other):
    """Tokens to count for today, before this call."""
    if not attested.dedicated or not attested.others_idle:
        raise Refused("the project is not dedicated or others are active: use the current rule")
    if project > local + held:
        raise Refused(f"the provider reports {project} for this project, but the ledger explains only {local + held}")
    if other != attested.outside:
        raise Refused("use elsewhere in the organization changed during the run")
    return max(local + held, project) + other


def usage(org, now, project):
    """(this project, everything else) from the provider's usage report for today. Makes one read-only request."""
    start = int(now // 86400) * 86400
    page = live.request("organization/usage/completions?" + urlencode(
        dict(start_time=start, bucket_width="1d", limit=1, group_by="project_id")), os.environ["OPENAI_ADMIN_KEY"], org)
    if page["has_more"] is not False or [b["start_time"] for b in page["data"]] != [start]:
        raise ValueError("incomplete usage report")
    mine = rest = 0
    for r in page["data"][0]["results"]:
        n = live.integer(r["input_tokens"]) + live.integer(r["output_tokens"])
        if r.get("project_id") == project:
            mine += n
        elif n and not (isinstance(r.get("project_id"), str) and r["project_id"].startswith("proj_")):
            raise ValueError("usage without a project: the split cannot be trusted")
        else:
            rest += n
    return mine, rest


def ledger_today(db, day):
    """(settled, held) for a UTC day: the same rows today's rule counts, split by whether the real use is known."""
    settled = db.execute("SELECT coalesce(sum(charged),0) FROM calls WHERE day=? AND status='done'", (day,)).fetchone()[0]
    settled += db.execute("SELECT coalesce(sum(amount),0) FROM crossing WHERE day=?", (day,)).fetchone()[0]
    held = db.execute("""SELECT coalesce(sum(charged),0) FROM calls WHERE status<>'done' AND (day=? OR (day=date(?,'-1 day')
                         AND status IN ('pending','uncertain','overrun')))""", (day, day)).fetchone()[0]
    return settled, held


def reserve(db, arm, agent, amount, granted, attested, reading, now):
    """store.reserve with the proposed daily rule; lifetime budget, ledger row and event are the same."""
    if ACTIVE is not True:
        raise Refused(f"{VERSION} is not active")
    day = store.utc_day(now)
    with store.transaction(db):
        lifetime = db.execute("SELECT coalesce(sum(charged),0) FROM calls WHERE arm=?", (arm,)).fetchone()[0]
        if lifetime + amount > db.execute("SELECT budget FROM arms WHERE name=?", (arm,)).fetchone()[0]:
            return "lifetime"
        local, held = ledger_today(db, day)
        if counted(attested, local, held, *reading) + amount > cap(attested, granted):
            return "daily"
        call = db.execute("""INSERT INTO calls(arm,agent,day,reserved,charged,status,seen,cursor) VALUES(?,?,?,?,?,'pending',?,0)""",
                          (arm, agent, day, amount, amount, json.dumps([]))).lastrowid
        store.event(db, arm, agent, "dispatch", dict(call=call, seen=[], suggested_parent=None, reserved=amount, policy=VERSION,
                                                     settled=local, held=held, project=reading[0], other=reading[1]))
        return call
