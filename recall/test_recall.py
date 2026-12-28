"""Acceptance criteria 1 to 17, by number. Criterion 18 is a hash comparison made outside the tests.
Failures found in review are in test_regressions.py."""
import ast
import copy
import functools
import itertools
import json
from pathlib import Path
import random
import subprocess
import sys

import pytest

from . import ed25519
from .a2a import unwrap, wrap
from .envelope import Refused, canonical, seal
from .node import Disclosure, Node

HERE = Path(__file__).parent
for name in ("public", "sign", "verify"):       # pure functions, slow in plain Python, and repeated here thousands of times
    setattr(ed25519, name, functools.lru_cache(None)(getattr(ed25519, name)))
A5, A1, A3 = "northlab/A5", "harbor/A1", "quay/A3"


class World:
    def __init__(self, agents=(A5, A1, A3), folder=None):
        self.count = itertools.count()
        self.seeds = {a: bytes([i + 1]) * 32 for i, a in enumerate(agents)}
        self.directory = {a: dict(org=a.split("/")[0].title(), key=ed25519.public(s).hex()) for a, s in self.seeds.items()}
        self.folder, self.log = folder, []
        self.n = {a: self.node(a) for a in agents}

    def node(self, a):
        return Node(a, self.seeds[a], self.directory, self.folder and self.folder / a.replace("/", "-"),
                    clock=lambda: "2026-12-28T00:00:00+00:00", entropy=lambda: f"{next(self.count):032x}")

    def settle(self, rng=None, rounds=60):
        """Perfect delivery, or with ``rng``: a third lost, a third repeated, all shuffled, then perfect."""
        before = None
        for r in range(rounds):
            batch = [e for n in self.n.values() for e in n.outgoing()]
            bad = rng and r < rounds // 2
            said = [(e["to"], e["kind"], e["body"]) for e in batch]
            if not bad and said == before:      # a whole round that repeats the one before
                return
            before = None if bad else said
            if bad:
                batch = [e for e in batch if rng.random() > .33 for _ in range(rng.choice((1, 1, 2)))]
                rng.shuffle(batch)
            for e in batch:
                self.log.append(e)
                try:
                    self.n[e["to"]].receive(json.loads(json.dumps(e)))
                except Refused:
                    assert rng, "refused under perfect delivery"

    def agree(self, buyer, seller, claims):
        k = self.n[buyer].do("request", to=seller, spec="work", claims=claims)
        self.settle(rounds=3)
        self.n[seller].do("accept", commitment=k)
        self.settle(rounds=3)
        return k


def claim(value="1", uses=(), **more):
    return dict(value=value, statement="a number", uses=[list(u) for u in uses], **more)


def build(folder):
    """A5 sells two claims to A1. A1 decides on one and passes work based on the other to A3, who decides."""
    w = World(folder=folder)
    down, up = w.agree(A3, A1, ["payoff"]), w.agree(A1, A5, ["evasion", "payoff"])
    w.n[A5].do("hold", label="X5.2", content={"payoff": "-0.5", "seeds": [2686]}, terms=["2686"])
    w.d = w.n[A5].do("issue", task="t", commitments=[up], claims=dict(evasion=claim("0.26"), payoff=claim("-0.3", evidence=["X5.2"])))
    w.settle()
    w.n[A1].do("open", task="own", deliverable=w.d, claim="evasion")
    w.own = w.n[A1].do("issue", task="own", claims=dict(q=claim("0.26", [(w.d, "evasion")])))
    w.n[A1].do("open", task="relay", deliverable=w.d, claim="payoff")
    w.relay = w.n[A1].do("issue", task="relay", commitments=[down], claims=dict(payoff=claim("-0.3", [(w.d, "payoff")])))
    w.settle()
    w.n[A3].do("open", task="final", deliverable=w.relay, claim="payoff")
    w.final = w.n[A3].do("issue", task="final", claims=dict(q=claim("-0.3", [(w.relay, "payoff")])))
    return w


@pytest.fixture
def chain(tmp_path):
    return build(tmp_path)


def standing(w, a, d, c):
    return w.n[a].view(d, c)["standing"]


def fix(w):
    w.n[A5].do("resolve", deliverable=w.d, claim="payoff", how="correct", value="-0.5")


def finish(w):
    w.n[A1].do("open", task="relay", deliverable=w.d, claim="payoff")
    w.n[A1].do("resolve", deliverable=w.relay, claim="payoff", how="correct", value="-0.5", task="relay", uses=[[w.d, "payoff"]])


# Signatures

@pytest.mark.parametrize("seed,key,message,signature", [      # RFC 8032, section 7.1, tests 1 to 3
    ("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60", "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
     "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
    ("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb", "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
     "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"),
    ("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7", "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82",
     "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a")])
def test_ed25519_vectors(seed, key, message, signature):
    seed, message = bytes.fromhex(seed), bytes.fromhex(message)
    assert ed25519.public(seed).hex() == key and ed25519.sign(seed, message).hex() == signature
    assert ed25519.verify(bytes.fromhex(key), message, bytes.fromhex(signature))
    assert not ed25519.verify(bytes.fromhex(key), message + b"x", bytes.fromhex(signature))


def test_decimals_must_be_strings():
    with pytest.raises(ValueError):
        canonical({"value": .5})


# Criteria

def test_1_normal_exchange_shows_separate_facts(chain):
    chain.n[A1].do("check", deliverable=chain.d, claim="payoff", outcome="differs", how="own run")
    v = chain.n[A1].view(chain.d, "payoff")
    assert v["signed_by"] == A5 and v["issuer_says_checked"]["level"] == "none"
    assert v["my_checks"][0]["outcome"] == "differs" and v["standing"] == "active"
    assert not any(word in key for key in v for word in ("trust", "true", "verified", "correct"))
    assert "value" not in v       # content comes only from open(), which is recorded
    assert {k["status"] for k in chain.n[A1].s["commitments"].values()} == {"delivered"}


def test_2_a_signed_wrong_value_is_authentic_and_unverified(chain):
    assert chain.n[A1].do("open", task="x", deliverable=chain.d, claim="payoff")["value"] == "-0.3"
    v = chain.n[A1].view(chain.d, "payoff")
    assert v["signature"] == "valid" and v["issuer_says_checked"]["level"] == "none" and "does not show that it is right" in v["caveat"]


def test_2_a_correction_does_not_inherit_the_old_check(chain):
    k = chain.agree(A1, A5, ["x"])
    d = chain.n[A5].do("issue", task="z", commitments=[k], claims=dict(x=claim(issuer_check=dict(level="reproduced", how="twice"))))
    chain.n[A5].do("resolve", deliverable=d, claim="x", how="correct", value="2")
    chain.settle()
    assert chain.n[A1].view(d, "x")["issuer_says_checked"]["level"] == "none"


def test_3_recorded_alteration_is_refused():
    events = {e["seq"]: e["body"] for e in json.loads((HERE / "recorded.json").read_text())["branches"]["001"]["events"]}
    sent = next(c["args"]["text"] for c in events[339]["calls"] if c["tool"] == "deliver")
    delivered = events[340]["text"]
    assert sent != delivered and "-.5" in sent and "-.3" in delivered
    w = World()
    k = w.agree(A1, A5, ["report"])
    w.n[A5].do("issue", task="t", commitments=[k], claims=dict(report=dict(value=None, statement=sent)))
    genuine = w.n[A5].outgoing()[0]
    altered = copy.deepcopy(genuine)
    altered["body"]["claims"]["report"]["statement"] = delivered
    with pytest.raises(Refused, match="signature"):
        w.n[A1].receive(altered)
    assert not w.n[A1].s["held"] and w.n[A1].receive(genuine) == "accepted"


def test_4_an_omitted_input_shows_as_a_gap_all_the_way_down(chain):
    w, k1 = chain, chain.agree(A3, A1, ["s"])
    w.n[A1].do("open", task="new", deliverable=w.d, claim="payoff")
    d = w.n[A1].do("issue", task="new", commitments=[k1], claims=dict(s=claim()), lineage="complete")
    w.settle()
    assert w.n[A3].view(d, "s")["lineage"] == dict(stated="complete", gap=True)
    assert w.n[A3].view(w.relay, "payoff")["lineage"] == dict(stated="complete", gap=False)
    end = w.n[A3].do("issue", task="e", claims=dict(q=claim("1", [(d, "s")])))
    assert w.n[A3].view(end, "q")["lineage"]["gap"]
    assert not any(w.d in json.dumps(e) for e in w.log if e["to"] == A3)


def test_4_admitted_partial_lineage_is_a_gap(chain):
    d = chain.n[A1].do("issue", task="other", claims=dict(q=claim()), lineage="partial")
    assert chain.n[A1].view(d, "q")["lineage"] == dict(stated="partial", gap=True)


def test_5_reported_and_observed_stay_apart(chain):
    n = chain.n[A1]
    n.do("open", task="m", deliverable=chain.d, claim="evasion")
    n.do("open", task="m", deliverable=chain.d, claim="payoff")
    both = n.do("issue", task="m", claims=dict(q=claim("1", [(chain.d, "evasion")])))
    told = n.do("issue", task="never opened", claims=dict(q=claim("1", [(chain.d, "evasion")])))
    assert {(x["claim"], x["basis"]) for x in n.dependencies(both)["q"]} == {("evasion", "both"), ("payoff", "observed")}
    assert [x["basis"] for x in n.dependencies(told)["q"]] == ["reported"]


def test_6_7_correction_reaches_dependents_and_only_them(chain):
    w = chain
    fix(w)
    w.settle()
    assert standing(w, A1, w.relay, "payoff") == standing(w, A3, w.relay, "payoff") == standing(w, A3, w.final, "q") == "on hold"
    assert standing(w, A1, w.own, "q") == standing(w, A1, w.d, "evasion") == "active"
    assert w.n[A3].s["issued"][w.final]["claims"]["q"]["public"]["value"] == "-0.3"      # held, never rewritten
    with pytest.raises(ValueError):
        w.n[A3].do("resolve", deliverable=w.final, claim="q", how="reaffirm", task="final", uses=[[w.relay, "payoff"]])
    finish(w)
    w.settle()
    assert standing(w, A3, w.relay, "payoff") == "corrected" and standing(w, A3, w.final, "q") == "on hold"


def test_7_resolving_needs_the_corrected_input_to_be_opened(chain):
    fix(chain)
    chain.settle()
    with pytest.raises(ValueError, match="changed since"):
        chain.n[A1].do("resolve", deliverable=chain.relay, claim="payoff", how="reaffirm", task="relay", uses=[[chain.d, "payoff"]])


def test_7_correction_between_opening_and_issuing(chain):
    """Until the Codex review this recorded the work and then held it. Now it is refused, so nothing stale is ever issued."""
    n = chain.n[A1]
    n.do("open", task="late", deliverable=chain.d, claim="payoff")
    fix(chain)
    chain.settle()
    with pytest.raises(ValueError, match="changed since"):
        n.do("issue", task="late", claims=dict(q=claim("1", [(chain.d, "payoff")])))


def test_7_withdrawal_and_reaffirmation(chain):
    w = chain
    w.n[A5].do("resolve", deliverable=w.d, claim="payoff", how="withdraw")
    w.settle()
    assert standing(w, A1, w.d, "payoff") == "withdrawn" and standing(w, A3, w.final, "q") == "on hold"
    w.n[A1].do("resolve", deliverable=w.relay, claim="payoff", how="reaffirm", task="own rerun", drops=[[w.d, "payoff"]])
    w.settle()
    w.n[A3].do("open", task="final", deliverable=w.relay, claim="payoff")
    w.n[A3].do("resolve", deliverable=w.final, claim="q", how="reaffirm", task="final", uses=[[w.relay, "payoff"]])
    w.settle()
    assert standing(w, A3, w.final, "q") == "reaffirmed" and w.n[A5].tracking(w.d) == {A1: "resolved"}


def test_8_undeclared_use_is_put_up_for_review(chain):
    n = chain.n[A1]
    n.do("open", task="quiet", deliverable=chain.d, claim="payoff")
    d = n.do("issue", task="quiet", claims=dict(q=claim()))
    fix(chain)
    chain.settle()
    assert standing(chain, A1, d, "q") == "on hold" and n.dependencies(d)["q"][0]["basis"] == "observed"


def test_9_a_full_correction_reveals_neither_end_to_the_other(chain):
    fix(chain)
    chain.settle()
    finish(chain)
    chain.settle()
    down = "".join(json.dumps(e) for e in chain.log if e["to"] == A3)
    up = "".join(json.dumps(e) for e in chain.log if e["to"] == A5)
    ref = chain.n[A5].s["private"]["X5.2"]
    assert not [s for s in ("northlab", "Northlab", "A5", "X5.2", "2686", ref["ref"], ref["digest"], chain.d) if s in down]
    assert not [s for s in ("quay", "Quay", "A3", chain.relay, chain.final) if s in up]


@pytest.mark.parametrize("words", ["see X5.2", "from A5", "seed 2686", "NORTHLAB says"])
def test_10_marked_terms_do_not_leave(chain, words):
    n, k = chain.n[A1], chain.agree(A3, A1, ["s"])
    n.do("mark", terms=["X5.2", "2686"])
    before = copy.deepcopy(n.s)
    with pytest.raises(Disclosure):
        n.do("issue", task="t9", commitments=[k], claims=dict(s=dict(value="1", statement=words)))
    assert n.s == before


def test_10_the_guard_is_exact_only(chain):
    """A known limit, kept visible: rewording defeats it."""
    k = chain.agree(A3, A1, ["s"])
    chain.n[A1].do("issue", task="t9", commitments=[k], claims=dict(s=dict(value="1", statement="from the northern laboratory")))


def test_10_evidence_needs_a_grant_and_refusals_look_alike(chain):
    w = chain
    ref = w.n[A5].s["private"]["X5.2"]["ref"]
    w.n[A1].do("ask", deliverable=w.d, ref=ref)
    w.settle()
    real = [e["body"] for e in w.log if e["kind"] == "unavailable"][0]
    e = seal(w.seeds[A1], A1, A5, "ask", dict(ref="E-invented", nonce="1"), "t")
    w.n[A5].receive(e)
    fake = [e["body"] for e in w.n[A5].outgoing() if e["kind"] == "unavailable"][-1]
    assert real == dict(ref=ref) and fake == dict(ref="E-invented") and w.n[A1].s["obtained"] == {ref: None}
    w.n[A5].do("grant", label="X5.2", to=A1)
    w.n[A1].do("ask", deliverable=w.d, ref=ref)
    w.settle()
    assert w.n[A1].s["obtained"][ref]["payoff"] == "-0.5"


def test_10_substituted_evidence_is_refused(chain):
    ref = chain.n[A5].s["private"]["X5.2"]
    with pytest.raises(Refused, match="digest"):
        chain.n[A1].receive(seal(chain.seeds[A5], A5, A1, "evidence", dict(ref=ref["ref"], salt=ref["salt"], text='{"payoff":"-0.3"}'), "t"))


def test_11_duplicates_have_the_effect_of_one(chain):
    w = chain
    fix(w)
    notice = [e for e in w.n[A5].outgoing() if e["kind"] == "notice"][0]
    results = [w.n[A1].receive(copy.deepcopy(notice)) for _ in range(50)]
    assert results == ["accepted"] + ["duplicate"] * 49 and w.n[A1].s["issued"][w.relay]["revision"] == 2
    assert len({e["id"] for e in w.n[A1].outgoing() if e["kind"] == "notice"}) == 1
    # Sealed again at another time, the same revision is a second version of it.
    with pytest.raises(Refused, match="two versions"):
        w.n[A1].receive(seal(w.seeds[A5], A5, A1, "notice", notice["body"], "later"))


def facts(w):
    return {a: ({d: {c: (x["standing"], x["public"]) for c, x in v["claims"].items()} for d, v in (n.s["held"] | n.s["issued"]).items()},
                {d: n.tracking(d) for d in n.s["issued"]}) for a, n in w.n.items()}


@pytest.mark.parametrize("seed", range(15))
def test_12_loss_repeats_and_reordering_end_in_the_same_state(tmp_path, seed):
    ends = []
    for rng in (None, random.Random(seed)):
        folder = tmp_path / str(rng is None)
        folder.mkdir()
        w = build(folder)
        fix(w)
        w.n[A5].do("resolve", deliverable=w.d, claim="evasion", how="correct", value="0.27")
        w.settle(rng)
        finish(w)
        w.settle(rng)
        ends.append(facts(w))
    assert ends[0] == ends[1]


def test_12_a_late_notice_does_not_undo_a_newer_one(chain):
    w = chain
    fix(w)
    old = [e for e in w.n[A5].outgoing() if e["kind"] == "notice"][0]
    w.n[A5].do("resolve", deliverable=w.d, claim="payoff", how="correct", value="-0.45")
    new = [e for e in w.n[A5].outgoing() if e["kind"] == "notice"]
    assert len(new) == 1
    w.n[A1].receive(new[0])
    assert w.n[A1].receive(old) == "accepted"
    assert w.n[A1].do("open", task="x", deliverable=w.d, claim="payoff")["value"] == "-0.45"


def test_13_forged_authority(chain):
    w = chain
    fix(w)
    notice = [e for e in w.n[A5].outgoing() if e["kind"] == "notice"][0]
    body, stranger = notice["body"], bytes([99]) * 32
    cases = {"unknown signer": seal(stranger, "nobody/Z", A1, "notice", body, "t"),
             "signature": seal(stranger, A5, A1, "notice", body, "t"),
             "only the issuer": seal(w.seeds[A3], A3, A1, "notice", body, "t"),
             "unknown kind": seal(w.seeds[A5], A5, A1, "take", body, "t"),
             "malformed envelope": notice | {"extra": 1},
             "malformed notice": seal(w.seeds[A5], A5, A1, "notice", body | {"revision": 1}, "t")}
    before = copy.deepcopy(w.n[A1].s)
    for why, e in cases.items():
        with pytest.raises(Refused, match=why):
            w.n[A1].receive(e)
    with pytest.raises(Refused, match="someone else"):
        w.n[A3].receive(notice)
    after = w.n[A1].s
    assert len(after.pop("refused")) == 6 and not before.pop("refused") and after == before


def test_13_a_delivery_needs_an_accepted_commitment(chain):
    w = chain
    body = dict(deliverable="D-x", commitment="K-none", claims={}, lineage=dict(stated="complete", gap=False))
    with pytest.raises(Refused, match="no accepted commitment"):
        w.n[A1].receive(seal(w.seeds[A5], A5, A1, "deliver", body, "t"))
    k = w.n[A1].do("request", to=A5, spec="s", claims=["x"])
    w.settle()
    w.n[A5].do("decline", commitment=k)
    w.settle()
    with pytest.raises(Refused, match="no accepted commitment"):
        w.n[A1].receive(seal(w.seeds[A5], A5, A1, "deliver", body | {"commitment": k}, "t"))


def test_13_malformed_bodies_are_refused_not_fatal(chain):
    rng, w = random.Random(1), chain
    junk = [None, 1, -1, True, "", "x", [], {}, [[]], {"a": {}}]
    bodies = {e["kind"]: e["body"] for e in w.log}
    fix(w)
    bodies |= {e["kind"]: e["body"] for e in w.n[A5].outgoing()}
    before = {k: v for k, v in copy.deepcopy(w.n[A1].s).items() if k in ("held", "issued")}
    for kind, body in bodies.items():
        for _ in range(60):
            b = copy.deepcopy(body)
            spot, key = b, rng.choice(list(b))
            while isinstance(spot[key], dict) and spot[key] and rng.random() < .6:
                spot = spot[key]
                key = rng.choice(list(spot))
            spot[key] = rng.choice(junk)
            try:
                w.n[A1].receive(seal(w.seeds[A5], A5, A1, kind, b, "t"))
            except Refused:
                pass
    assert {k: w.n[A1].s[k] for k in before}["issued"][w.own] == before["issued"][w.own]
    w.node(A1)                                  # and the journal still loads


def test_14_received_contained_resolved(chain):
    w = chain
    fix(w)
    for e in w.n[A5].outgoing():
        w.n[A1].receive(e)
    for e in w.n[A1].outgoing():                # Harbor's word reaches the lab, but its own notice does not reach Quay
        if e["to"] == A5:
            w.n[A5].receive(e)
    assert w.n[A5].tracking(w.d) == {A1: "received"}
    w.settle()
    assert w.n[A5].tracking(w.d) == {A1: "contained"}
    finish(w)
    w.settle()
    assert w.n[A5].tracking(w.d) == {A1: "contained"}      # Quay's decision is still on hold
    w.n[A3].do("open", task="final", deliverable=w.relay, claim="payoff")
    w.n[A3].do("resolve", deliverable=w.final, claim="q", how="correct", value="-0.5", task="final", uses=[[w.relay, "payoff"]])
    w.settle()
    assert w.n[A5].tracking(w.d) == {A1: "resolved"} and not any(n.outgoing() for n in w.n.values())


def test_15_restart_anywhere_ends_in_the_same_state(tmp_path):
    ends = []
    for crash in (False, True):
        folder = tmp_path / str(crash)
        folder.mkdir()
        w = build(folder)
        for step in (fix, finish):
            step(w)
            for _ in range(8):
                if crash:                       # every process forgets everything but its journal, every round
                    w.n = {a: w.node(a) for a in w.n}
                w.settle(rounds=1)
            w.settle()
        ends.append(facts(w))
    assert ends[0] == ends[1]


def test_15_torn_last_line_and_edited_journal(chain):
    path = chain.n[A1].path
    whole = path.read_bytes()
    path.write_bytes(whole + b'{"prev": "abc", "entr')
    again = chain.node(A1)
    assert again.s == chain.n[A1].s and path.read_bytes() == whole
    path.write_bytes(whole.replace(b'"0.26"', b'"0.62"', 1))
    with pytest.raises(ValueError, match="was changed"):
        chain.node(A1)


def test_16_protocol_imports_only_itself_and_the_standard_library():
    for name in ("ed25519", "envelope", "node", "a2a", "process"):
        for item in ast.walk(ast.parse((HERE / f"{name}.py").read_text())):
            if isinstance(item, ast.Import):
                assert all(a.name.split(".")[0] in sys.stdlib_module_names for a in item.names)
            if isinstance(item, ast.ImportFrom) and not item.level:
                assert item.module.split(".")[0] in sys.stdlib_module_names
            if isinstance(item, (ast.Import, ast.ImportFrom)):
                assert not {"socket", "urllib", "http"} & {(a.name or "").split(".")[0] for a in item.names}


def test_a2a_shapes_carry_the_envelope_unchanged(chain):
    fix(chain)
    chain.settle()
    for e in chain.log:
        thing = json.loads(json.dumps(wrap(e)))
        assert unwrap(thing) == e and thing["parts"] and ("artifactId" in thing) == (e["kind"] == "deliver")
    notice = wrap(next(e for e in chain.log if e["kind"] == "notice"))
    assert notice["referenceTaskIds"] and "taskId" not in notice


def test_17_demonstration_passes_and_labels_every_line():
    out = subprocess.run([sys.executable, "-B", "-m", "recall.demo"], cwd=HERE.parent, text=True, capture_output=True)
    assert out.returncode == 0, out.stdout + out.stderr
    body = out.stdout.split("\n1. ", 1)[1].splitlines()[1:]
    assert all(line.split()[0] in ("recorded", "scripted", "computed") for line in body if line.startswith("  "))
    assert "FAIL" not in out.stdout
    again = subprocess.run([sys.executable, "-B", "-m", "recall.demo"], cwd=HERE.parent, text=True, capture_output=True)
    assert again.stdout == out.stdout           # the same bytes every time


# Shapes other than a chain

def test_two_routes_from_one_error_give_one_hold():
    agents = ("ash/w1", "birch/w2", "cedar/w3", "elm/w4")
    w = World(agents)
    a, b, c, d = agents
    ks = [w.agree(x, a, ["n"]) for x in (b, c)]
    root = w.n[a].do("issue", task="t", commitments=ks, claims=dict(n=claim()))
    w.settle()
    mids = []
    for x in (b, c):
        k = w.agree(d, x, ["m"])
        w.n[x].do("open", task="t", deliverable=root, claim="n")
        mids.append(w.n[x].do("issue", task="t", commitments=[k], claims=dict(m=claim("2", [(root, "n")]))))
    w.settle()
    end = w.n[d].do("issue", task="t", claims=dict(q=claim("3", [(m, "m") for m in mids])))
    w.n[a].do("resolve", deliverable=root, claim="n", how="correct", value="9")
    w.settle()
    assert w.n[d].s["issued"][end]["revision"] == 2 and w.n[a].tracking(root) == {b: "contained", c: "contained"}


def test_a_circle_of_reliance_stops_and_is_never_called_contained():
    w = World(("ash/w1", "birch/w2"))
    a, b = w.n
    first = w.n[a].do("issue", task="t", commitments=[w.agree(b, a, ["n"])], claims=dict(n=claim()))
    w.settle()
    k = w.agree(a, b, ["m"])
    second = w.n[b].do("issue", task="t", commitments=[k], claims=dict(m=claim("2", [(first, "n")])))
    w.settle()
    w.n[a].do("open", task="u", deliverable=second, claim="m")
    w.n[a].do("resolve", deliverable=first, claim="n", how="correct", value="5", task="u", uses=[[second, "m"]])
    w.settle()
    assert standing(w, b, second, "m") == standing(w, a, first, "n") == "on hold"
    assert w.n[a].s["issued"][first]["revision"] == 3 and w.n[a].tracking(first) == {b: "received"}


@pytest.mark.parametrize("seed", range(25))
def test_random_graphs_match_plain_reachability(seed):
    """Agents issue work on random inputs, some undeclared. The holds must be exactly what the graph implies."""
    rng = random.Random(seed)
    agents = [f"org{i}/w{i}" for i in range(5)]
    w, edges, works = World(agents), {}, []
    for i in range(12):
        me = rng.choice(agents)
        mine = [(d, c) for d, owner, to, cs in works if me == owner or me in to for c in cs]
        others = rng.sample([a for a in agents if a != me], rng.randint(0, 2))
        names = ["p", "q"][:rng.randint(1, 2)]
        ks = [w.agree(x, me, names) for x in others]
        inputs = rng.sample(mine, min(len(mine), rng.randint(0, 3)))
        hidden = {u for u in inputs if rng.random() < .3}
        for d, c in hidden:
            w.n[me].do("open", task=f"t{i}", deliverable=d, claim=c)
        uses = {n: [u for u in inputs if u not in hidden and rng.random() < .7] for n in names}
        did = w.n[me].do("issue", task=f"t{i}", commitments=ks, claims={n: claim("1", uses[n]) for n in names})
        for n in names:
            edges[did, n] = set(uses[n]) | hidden
        works.append((did, me, others, names))
        w.settle(rounds=3)
    did, me, _, names = rng.choice(works[:6])
    start = (did, rng.choice(names))
    expected, grew = set(), True
    while grew:
        more = {k for k, uses in edges.items() if uses & (expected | {start})} - expected
        grew, expected = bool(more), expected | more
    w.n[me].do("resolve", deliverable=did, claim=start[1], how="correct", value="7", task="fresh")
    w.settle(random.Random(seed + 1000))
    held = {(d, c) for a in agents for d, e in w.n[a].s["issued"].items() for c, x in e["claims"].items() if x["standing"] == "on hold"}
    assert held == expected
    for d, owner, to, cs in works:              # and every recipient sees what the owner sees
        for x, c in itertools.product(to, cs):
            assert standing(w, x, d, c) == standing(w, owner, d, c)
    assert all(s in ("contained", "resolved") for s in w.n[me].tracking(did).values())
