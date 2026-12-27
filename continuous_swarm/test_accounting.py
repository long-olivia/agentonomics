import json
import pathlib
import random
import re

import pytest

from continuous_swarm import accounting as acc
from research_swarm import live, store

NOON, DAY = 1798632000., "2026-12-30"
OK = acc.Attested(allowance=10_000_000, dedicated=True, others_idle=True, outside=0)


def ledger(budget=50_000_000):
    db = store.connect(":memory:")
    db.execute("INSERT INTO arms VALUES('a',20,?,'v')", (budget,))
    return db


def add(db, status, charged, day=DAY):
    return db.execute("INSERT INTO calls(arm,agent,day,reserved,charged,status) VALUES('a',99,?,?,?,?)", (day, charged, charged, status)).lastrowid


def test_it_is_inactive_and_nothing_uses_it():
    assert acc.ACTIVE is False
    with pytest.raises(acc.Refused, match="not active"):
        acc.reserve(ledger(), "a", 0, 1, 8_000_000, OK, (0, 0), NOON)
    here = pathlib.Path(acc.__file__).parent
    users = [f.name for f in here.glob("*.py") if f.name not in ("accounting.py", "test_accounting.py") and re.search(r"\baccounting\b(?!\")", f.read_text().replace("accounting rule", "")
             .replace("accounting=live.POLICY", ""))]
    assert users == []


def test_the_cap_keeps_the_buffer():
    cap = lambda allowance, granted=8_000_000: acc.cap(acc.Attested(allowance, True, True, 0), granted)
    assert cap(10_000_000) == cap(20_000_000) == 8_000_000 and cap(2_500_000) == 500_000 and cap(1_000_000) == 0
    assert cap(10_000_000, 5_000_000) == 5_000_000 and cap(10_000_000, 99_000_000) == 8_000_000
    with pytest.raises(acc.Refused):
        cap(10_000_000.)


def test_tokens_count_once_and_never_below_either_record():
    for local, held, project in ((100, 50, 0), (100, 50, 100), (100, 50, 150)):
        assert acc.counted(OK, local, held, project, 0) == 150
    for a, reading in ((OK, (151, 0)), (OK, (0, 1)), (acc.Attested(10**7, False, True, 0), (0, 0)), (acc.Attested(10**7, True, False, 0), (0, 0))):
        with pytest.raises(acc.Refused):
            acc.counted(a, 100, 50, *reading)
    assert acc.counted(acc.Attested(10**7, True, True, 40), 100, 50, 0, 40) == 190


def test_it_counts_the_same_ledger_rows_as_todays_rule():
    db = ledger()
    for status in ("done", "pending", "uncertain", "overrun"):
        add(db, status, {"done": 1, "pending": 10, "uncertain": 100, "overrun": 1000}[status])
        db.execute("UPDATE calls SET status=status")
        if status != "pending":
            add(db, status, {"done": 5, "uncertain": 10_000, "overrun": 100_000}[status], "2026-12-29")
    db.execute("INSERT INTO crossing VALUES(1,?,1000000)", (DAY,))
    local, held = acc.ledger_today(db, DAY)
    assert (local, held) == (1_000_001, 111_110)
    # The current rule's own total: the largest cap at which it still refuses a one-token call.
    total = local + held
    assert store.reserve(db, "a", 1, 1, total, 0, [], 0, NOON) == "daily"
    assert isinstance(store.reserve(db, "a", 1, 1, total + 1, 0, [], 0, NOON), int)


def test_reconciliation():
    assert acc.reconciled(5_000_000, 0, 5_024_000) and not acc.reconciled(5_000_000, 0, 5_026_000)
    assert acc.reconciled(100_000, 40_000, 149_000) and not acc.reconciled(100_000, 0, 111_000) and not acc.reconciled(100_000, 40_000, 80_000)


def test_usage_is_split_by_project_or_refused(monkeypatch):
    start = int(NOON // 86400) * 86400
    monkeypatch.setenv("OPENAI_ADMIN_KEY", "test")
    rows = [dict(project_id="proj_a", input_tokens=5, output_tokens=1), dict(project_id="proj_b", input_tokens=7, output_tokens=0)]
    page = dict(has_more=False, data=[dict(start_time=start, results=rows)])
    monkeypatch.setattr(live, "request", lambda path, key, org: page)
    assert acc.usage("org", NOON, "proj_a") == (6, 7)
    rows.append(dict(project_id=None, input_tokens=1, output_tokens=0))
    with pytest.raises(ValueError, match="without a project"):
        acc.usage("org", NOON, "proj_a")
    rows.pop()
    for bad in (dict(page, has_more=True), dict(page, data=[]), dict(page, data=[dict(start_time=start - 86400, results=rows)])):
        page = bad
        with pytest.raises(ValueError):
            acc.usage("org", NOON, "proj_a")


def day(seed, once, granted, hidden=0):
    """One simulated UTC day of concurrent calls with delayed reporting, lost replies and optional unseen outside use."""
    rng, db, real, open_, reported = random.Random(seed), ledger(), 0, {}, 0
    while True:
        reported = max(reported, int(real * rng.random()))              # reports lag and catch up unevenly
        size, agent = rng.randint(20_000, 42_000), next(a for a in range(20) if a not in open_)
        got = acc.reserve(db, "a", agent, size, granted, OK, (reported, 0), NOON) if once else \
            store.reserve(db, "a", agent, size, granted, reported, [], 0, NOON)
        if not isinstance(got, str):
            open_[agent] = (got, size)
        if isinstance(got, str) and not open_:
            return real + hidden
        if isinstance(got, str) or len(open_) == 4:
            who = rng.choice(list(open_))
            call, size = open_.pop(who)
            used = rng.randint(size // 6, size // 2)
            real += used
            if rng.random() < .02:          # the reply was lost: used but unknown, so the reservation stays
                db.execute("UPDATE calls SET status='uncertain' WHERE id=?", (call,))
            else:
                db.execute("UPDATE calls SET status='done',charged=? WHERE id=?", (used, call))


@pytest.mark.parametrize("seed", range(6))
def test_simulated_days_stay_inside_the_cap_and_use_most_of_it(seed, monkeypatch):
    monkeypatch.setattr(acc, "ACTIVE", True)
    new, old = day(seed, True, 8_000_000), day(seed, False, 7_000_000)
    assert 7_000_000 < new <= 8_000_000 and old < 5_000_000
    assert day(seed, True, 8_000_000, hidden=acc.BUFFER) <= 10_000_000       # the buffer absorbs 2M of unseen outside use


def test_lifetime_budget_still_binds(monkeypatch):
    monkeypatch.setattr(acc, "ACTIVE", True)
    assert acc.reserve(ledger(100), "a", 0, 101, 8_000_000, OK, (0, 0), NOON) == "lifetime"
    db = ledger()
    call = acc.reserve(db, "a", 0, 101, 8_000_000, OK, (0, 0), NOON)
    row = db.execute("SELECT reserved,charged,status FROM calls WHERE id=?", (call,)).fetchone()
    assert tuple(row) == (101, 101, "pending") and json.loads(db.execute("SELECT data FROM events").fetchone()[0])["policy"] == acc.VERSION
