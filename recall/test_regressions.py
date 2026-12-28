"""Failures found by the independent Codex review of December 28, 2026, and close relatives.

Written and run before the fixes. REVIEW.md records which of these failed on the old code."""
import itertools
import json
import random
from unittest.mock import patch

import pytest

from .envelope import Refused, seal
from .node import Disclosure, Node
from .test_recall import A1, A3, A5, World, claim, standing


def source(folder=None, claims=("x",)):
    """A5 delivers to A1. Nothing rests on it yet."""
    w = World(folder=folder)
    d = w.n[A5].do("issue", task="source", commitments=[w.agree(A1, A5, list(claims))], claims={c: claim("1") for c in claims})
    w.settle()
    return w, d


def correct(w, d, value="2", c="x"):
    w.n[A5].do("resolve", deliverable=d, claim=c, how="correct", value=value)


def relay(w, d, **more):
    """A1 opens x and passes work based on it to A3."""
    k = w.agree(A3, A1, ["y"])
    w.n[A1].do("open", task="relay", deliverable=d, claim="x")
    return w.n[A1].do("issue", task="relay", commitments=[k], claims=dict(y=claim("1", [(d, "x")])), **more)


def pick(envelopes, kind, to=None):
    return next(e for e in envelopes if e["kind"] == kind and to in (None, e["to"]))


# 1. Stale deliveries and early acknowledgements

def test_1_work_in_progress_is_not_reported_as_resolved():
    w, d = source()
    w.n[A1].do("open", task="in flight", deliverable=d, claim="x")
    correct(w, d)
    w.settle()
    assert w.n[A5].tracking(d) == {A1: "contained"}


def test_1_work_on_a_superseded_input_is_never_sent():
    w, d = source()
    w.n[A1].do("open", task="in flight", deliverable=d, claim="x")
    correct(w, d)
    w.settle()
    k = w.agree(A3, A1, ["y"])
    with pytest.raises(ValueError, match="changed since"):
        w.n[A1].do("issue", task="in flight", commitments=[k], claims=dict(y=claim("1", [(d, "x")])))
    assert not [e for e in w.n[A1].outgoing() if e["kind"] == "deliver"] and not w.n[A1].s["issued"]
    w.n[A1].do("open", task="in flight", deliverable=d, claim="x")
    w.n[A1].do("issue", task="in flight", commitments=[k], claims=dict(y=claim("2", [(d, "x")])))
    w.settle()
    assert w.n[A5].tracking(d) == {A1: "resolved"}


def test_1_finishing_a_task_without_issuing_releases_the_acknowledgement():
    w, d = source()
    w.n[A1].do("open", task="just looking", deliverable=d, claim="x")
    correct(w, d)
    w.settle()
    w.n[A1].do("close", task="just looking")
    w.settle()
    assert w.n[A5].tracking(d) == {A1: "resolved"}
    with pytest.raises(ValueError, match="changed since"):          # closing does not let the old reading through
        w.n[A1].do("issue", task="just looking", claims=dict(y=claim("1")))


def test_1_work_in_progress_two_steps_down_counts_too():
    w, d = source()
    f = relay(w, d)
    w.settle()
    w.n[A3].do("open", task="deciding", deliverable=f, claim="y")
    correct(w, d)
    w.settle()
    w.n[A1].do("open", task="relay", deliverable=d, claim="x")
    w.n[A1].do("resolve", deliverable=f, claim="y", how="correct", value="2", task="relay", uses=[[d, "x"]])
    w.settle()
    assert w.n[A5].tracking(d) == {A1: "contained"}
    w.n[A3].do("close", task="deciding")
    w.settle()
    assert w.n[A5].tracking(d) == {A1: "resolved"}


@pytest.mark.parametrize("notice_first", [False, True])
def test_1_a_delivery_overtaken_by_a_correction_never_arrives_as_active(notice_first):
    """The work was issued in time but had not left when the correction came in."""
    w, d = source()
    f = relay(w, d)
    correct(w, d)
    w.n[A1].receive(pick(w.n[A5].outgoing(), "notice"))
    out = [e for e in w.n[A1].outgoing() if e["to"] == A3]
    for e in out if notice_first else out[::-1]:
        try:
            w.n[A3].receive(e)
        except Refused:
            pass
        if f in w.n[A3].s["held"]:
            assert standing(w, A3, f, "y") == "on hold"
    w.settle()
    assert standing(w, A3, f, "y") == "on hold" and w.n[A5].tracking(d) == {A1: "contained"}


def test_1_admitted_partial_lineage_is_never_reported_as_contained():
    w, d = source()
    p = w.n[A1].do("issue", task="other", claims=dict(q=claim("1")), lineage="partial")
    correct(w, d)
    w.settle()
    assert w.n[A5].tracking(d) == {A1: "received"}
    w.n[A1].do("resolve", deliverable=p, claim="q", how="withdraw")
    w.settle()
    assert w.n[A5].tracking(d) == {A1: "resolved"}


def test_1_partial_work_older_than_the_input_does_not_block():
    w = World()
    w.n[A1].do("issue", task="before", claims=dict(q=claim("1")), lineage="partial")
    d = w.n[A5].do("issue", task="s", commitments=[w.agree(A1, A5, ["x"])], claims=dict(x=claim("1")))
    w.settle()
    correct(w, d)
    w.settle()
    assert w.n[A5].tracking(d) == {A1: "resolved"}


# 2. Dependencies follow the revision that was read

def test_2_reading_in_one_task_and_declaring_in_another():
    w, d = source()
    w.n[A1].do("open", task="read here", deliverable=d, claim="x")
    correct(w, d)
    w.settle()
    with pytest.raises(ValueError, match="changed since"):
        w.n[A1].do("issue", task="issue there", claims=dict(q=claim("1", [(d, "x")])))


def test_2_an_unread_input_has_an_unknown_revision_and_is_held_on_any_change():
    w, d = source()
    q = w.n[A1].do("issue", task="t", claims=dict(q=claim("1", [(d, "x")])))
    assert w.n[A1].dependencies(q)["q"] == [dict(deliverable=d, claim="x", basis="reported", revision=None)]
    assert standing(w, A1, q, "q") == "active"
    correct(w, d)
    w.settle()
    assert standing(w, A1, q, "q") == "on hold"


def test_2_reaffirming_keeps_the_old_lineage():
    w, d = source()
    f = relay(w, d)
    correct(w, d)
    w.settle()
    before = w.n[A1].dependencies(f)
    for how in (dict(how="reaffirm"), dict(how="correct", value="1.5")):
        for task in (None, "unrelated"):
            with pytest.raises(ValueError, match="changed since"):
                w.n[A1].do("resolve", deliverable=f, claim="y", task=task, **how)
    assert w.n[A1].dependencies(f) == before and standing(w, A1, f, "y") == "on hold"


def test_2_correcting_keeps_inputs_that_did_not_change():
    w, d = source(claims=("x", "z"))
    w.n[A1].do("open", task="t", deliverable=d, claim="x")
    w.n[A1].do("open", task="t", deliverable=d, claim="z")
    q = w.n[A1].do("issue", task="t", claims=dict(q=claim("1", [(d, "x"), (d, "z")])))
    correct(w, d)
    w.settle()
    w.n[A1].do("open", task="again", deliverable=d, claim="x")
    w.n[A1].do("resolve", deliverable=q, claim="q", how="correct", value="2", task="again", uses=[[d, "x"]])
    assert {x["claim"] for x in w.n[A1].dependencies(q)["q"]} == {"x", "z"}
    correct(w, d, "3", "z")
    w.settle()
    assert standing(w, A1, q, "q") == "on hold"


def test_2_an_input_is_dropped_only_by_name():
    w, d = source()
    f = relay(w, d)
    correct(w, d)
    w.settle()
    for wrong in ([[d, "nothing"]], [["D-none", "x"]]):
        with pytest.raises(ValueError):
            w.n[A1].do("resolve", deliverable=f, claim="y", how="reaffirm", task="own rerun", drops=wrong)
    w.n[A1].do("resolve", deliverable=f, claim="y", how="reaffirm", task="own rerun", drops=[[d, "x"]])
    assert w.n[A1].dependencies(f)["y"] == [] and standing(w, A1, f, "y") == "reaffirmed"


# 3. One state for one revision, and no writing after a doubtful write

@pytest.mark.parametrize("order", itertools.permutations(range(3)))
def test_3_what_a_recipient_can_read_depends_only_on_the_revision(order):
    """Three notices, every order, every choice of which ones were lost before the last."""
    ends = []
    for lost in range(4):
        w, d = source()
        f = relay(w, d)
        w.settle()
        notices = []

        def step(act):
            act()
            for _ in range(2):
                for e in [e for n in (w.n[A5], w.n[A1]) for e in n.outgoing()]:
                    if e["to"] == A3 and e["kind"] == "notice":
                        if e not in notices:
                            notices.append(e)
                    elif e["to"] != A3:
                        w.n[e["to"]].receive(e)
        w.n[A1].do("open", task="relay", deliverable=d, claim="x")
        step(lambda: w.n[A1].do("resolve", deliverable=f, claim="y", how="correct", value="1.5", task="relay", uses=[[d, "x"]]))
        step(lambda: correct(w, d))
        step(lambda: w.n[A1].do("resolve", deliverable=f, claim="y", how="withdraw"))
        assert [n["body"]["revision"] for n in notices] == [2, 3, 4]
        for stop in (3, 2):         # with the last notice, and without it
            again = World()
            again.n[A3] = Node(A3, w.seeds[A3], w.directory)
            again.n[A3].s = json_free_copy(w.n[A3].s)
            for i in order:
                if i < stop and (i == stop - 1 or not lost >> i & 1):
                    again.n[A3].receive(notices[i])
            seen = again.n[A3].do("open", task="compare", deliverable=f, claim="y")
            ends.append((stop, json.dumps([seen, again.n[A3].s["held"][f]["claims"]], sort_keys=True)))
    assert len(set(ends)) == 2


def json_free_copy(state):
    import copy
    return copy.deepcopy(state)


def test_3_a_held_claim_from_someone_else_shows_no_value():
    w, d = source()
    f = relay(w, d)
    w.settle()
    correct(w, d)
    w.settle()
    seen = w.n[A3].do("open", task="look", deliverable=f, claim="y")
    assert seen["standing"] == "on hold" and seen["value"] is None and not seen["statement"]
    assert "look" not in w.n[A3].s["opened"]                        # nothing was read, so nothing was used
    assert w.n[A1].do("open", task="review", deliverable=f, claim="y")["value"] == "1"      # its owner still can


def test_3_a_term_marked_later_does_not_stop_a_hold():
    w, d = source()
    f = relay(w, d)
    w.settle()
    w.n[A1].do("mark", terms=["a number"])                          # already in what A3 was sent
    correct(w, d)
    w.settle()
    assert standing(w, A3, f, "y") == "on hold"


@pytest.mark.parametrize("reached_disk", [True, False])
def test_3_no_further_work_after_a_doubtful_write(tmp_path, reached_disk):
    w, d = source(tmp_path)
    n, before = w.n[A1], w.n[A1].path.read_bytes()
    with patch("recall.node.os.fsync", side_effect=OSError("simulated")):
        with pytest.raises(OSError):
            n.do("mark", terms=["first"])
    if not reached_disk:
        n.path.write_bytes(before + n.path.read_bytes()[len(before):][:20])         # only part of the line survived
    left = n.path.read_bytes()
    message = seal(w.seeds[A5], A5, A1, "ask", dict(ref="E-none", nonce="1"), "t")
    for attempt in (lambda: n.do("mark", terms=["second"]), lambda: n.receive(message), n.outgoing, lambda: n.view(d, "x"),
                    lambda: n.tracking(d), lambda: n.dependencies(d)):
        with pytest.raises(Exception, match="restart"):
            attempt()
    assert n.path.read_bytes() == left
    again = w.node(A1)
    assert ("first" in again.s["terms"]) == reached_disk
    again.do("mark", terms=["second"])
    assert "second" in w.node(A1).s["terms"]


def test_3_a_refused_command_does_not_stop_the_gateway(tmp_path):
    w, d = source(tmp_path)
    with pytest.raises(ValueError):
        w.n[A1].do("open", task="t", deliverable="D-none", claim="x")
    w.n[A1].do("mark", terms=["fine"])


# The guarantee itself, checked against every gateway's records at every step

def broken_promises(w, d, sender, stage):
    """Work that rests on an old state of ``d``, by recorded dependencies, although its recipients all reported ``stage``."""
    works = {did: e for n in w.n.values() for did, e in n.s["issued"].items()}

    def old(key, revision):
        c = works[key[0]]["claims"][key[1]]
        return c["standing"] in ("on hold", "withdrawn") or c["since"] > (revision or 1)
    reach, grew = {(d, c) for c in works[d]["claims"]}, True
    while grew:
        more = {(did, c) for did, e in works.items() for c, x in e["claims"].items() if set(x["deps"]) & reach} - reach
        grew, reach = bool(more), reach | more
    bad = []
    for did, c in reach - {(d, x) for x in works[d]["claims"]}:
        x = works[did]["claims"][c]
        if x["standing"] == "on hold" and stage == "resolved":
            bad.append(("still on hold", did, c))
        if x["standing"] not in ("on hold", "withdrawn") and any(old(k, dep["revision"]) for k, dep in x["deps"].items() if k in reach):
            bad.append(("active on an old input", did, c))
    if stage == "resolved":
        bad += [("in progress", a, task) for a, n in w.n.items() for task, keys in n.s["reading"].items() for k in keys
                if a != sender and k in reach and old(k, n.s["opened"][task][k])]
    return bad


@pytest.mark.parametrize("seed", range(40))
def test_an_acknowledgement_is_true_of_everything_recorded(seed, tmp_path):
    """One source corrected again and again while others read, issue, resolve, crash and lose messages."""
    rng = random.Random(seed)
    agents = [f"org{i}/w{i}" for i in range(4)]
    top, rest = agents[0], agents[1:]
    w = World(agents, tmp_path)
    ks = {(b, s): [w.agree(b, s, ["y"]) for _ in range(3)] for i, s in enumerate(rest) for b in rest[i + 1:]}
    d = w.n[top].do("issue", task="s", commitments=[w.agree(b, top, ["x"]) for b in rest[:2]], claims=dict(x=claim("0")))
    w.settle()
    seen = set()
    for step in range(90):
        me = rng.choice(rest)
        n, task = w.n[me], f"t{rng.randrange(4)}"
        readable = [(i, c) for i, e in (n.s["held"] | n.s["issued"]).items() for c in e["claims"]]
        try:
            act = rng.random()
            if act < .04:
                w.n[top].do("resolve", deliverable=d, claim="x", how="correct", value=str(step))
            elif act < .3 and readable:
                i, c = rng.choice(readable)
                n.do("open", task=task, deliverable=i, claim=c)
            elif act < .45:
                free = [k for b in rest for k in ks.get((b, me), ()) if n.s["commitments"][k]["status"] == "accepted"][:1]
                uses = rng.sample(readable, min(len(readable), rng.randint(0, 2)))
                n.do("issue", task=task, commitments=free if rng.random() < .8 else (), claims=dict(y=claim("1", uses)))
            elif act < .65:
                held = [(i, c, x) for i, e in n.s["issued"].items() for c, x in e["claims"].items() if x["standing"] == "on hold"]
                if held:
                    i, c, x = rng.choice(held)
                    for key in x["deps"]:
                        n.do("open", task="fix", deliverable=key[0], claim=key[1])
                    n.do("resolve", deliverable=i, claim=c, task="fix", **rng.choice(
                        [dict(how="reaffirm"), dict(how="correct", value="2"), dict(how="withdraw")]))
            elif act < .72:
                n.do("close", task=task)
            elif act < .76:
                w.n[me] = w.node(me)
        except ValueError:
            pass
        batch = [e for x in w.n.values() for e in x.outgoing()]
        rng.shuffle(batch)
        for e in batch[:rng.randint(0, 6)]:
            try:
                w.n[e["to"]].receive(json.loads(json.dumps(e)))
            except Refused:
                pass
        stages = set(w.n[top].tracking(d).values())
        if w.n[top].s["issued"][d]["revision"] > 1 and stages <= {"contained", "resolved"}:
            stage = "resolved" if stages == {"resolved"} else "contained"
            seen.add(stage)
            assert not broken_promises(w, d, top, stage)
    counts.append(seen)


counts = []


def test_the_random_runs_did_reach_both_stages():
    assert not counts or len(counts) < 40 or all(sum(s in x for x in counts) >= 5 for s in ("contained", "resolved"))


# Gaps in the tests above, found by undoing each fix in turn

def test_2_only_an_earlier_unused_input_can_be_dropped():
    w, d = source()
    f = relay(w, d)
    correct(w, d)
    w.settle()
    w.n[A1].do("open", task="relay", deliverable=d, claim="x")
    for drops in ([[d, "x"]], [[d, "nothing"]]):                    # used by this very task; never an input
        with pytest.raises(ValueError, match="can drop only"):
            w.n[A1].do("resolve", deliverable=f, claim="y", how="correct", value="2", task="relay", uses=[[d, "x"]], drops=drops)


def test_3_early_notices_out_of_order_keep_the_newest():
    w, d = source()
    f = relay(w, d)
    out = w.n[A1].outgoing()
    deliver, notices = pick(out, "deliver"), []
    for how in (dict(how="correct", value="2"), dict(how="correct", value="3")):
        w.n[A1].do("resolve", deliverable=f, claim="y", **how)
        notices.append(pick(w.n[A1].outgoing(), "notice"))
    for e in (notices[1], notices[0], deliver):
        w.n[A3].receive(e)
    assert w.n[A3].do("open", task="t", deliverable=f, claim="y")["value"] == "3"


def test_3_two_versions_of_an_early_notice_are_refused():
    w, d = source()
    f = relay(w, d)
    w.n[A1].do("resolve", deliverable=f, claim="y", how="correct", value="2")
    e = pick(w.n[A1].outgoing(), "notice")
    w.n[A3].receive(e)
    with pytest.raises(Refused, match="two versions"):
        w.n[A3].receive(seal(w.seeds[A1], A1, A3, "notice", e["body"], "later"))


def test_3_a_correction_is_still_checked_for_marked_terms():
    w, d = source()
    f = relay(w, d)
    w.n[A1].do("mark", terms=["secret mine"])
    with pytest.raises(Disclosure):
        w.n[A1].do("resolve", deliverable=f, claim="y", how="correct", value="2", statement="from the secret mine")
    assert standing(w, A1, f, "y") == "active"
