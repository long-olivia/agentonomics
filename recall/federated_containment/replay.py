"""Run the federated containment comparison with python3 -B -m recall.federated_containment.replay."""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from itertools import count
import json
import re

from recall import ed25519
from recall.node import BAD, Node

from .baselines import GLOBAL, SCOPED, TRACKED, Peer


SOURCE, BROKER, LEFT, LEAF, RIGHT = "atlas-lab", "bridge-works", "cedar-ops", "delta-unit", "elm-team"
CONTACTS = ((SOURCE, BROKER), (BROKER, LEFT), (LEFT, LEAF), (BROKER, RIGHT))
ORGS = (SOURCE, BROKER, LEFT, LEAF, RIGHT)
ARMS = (SCOPED, GLOBAL, TRACKED, "Recall")
CASES = ("complete", "observed_undeclared", "admitted_gap", "silent_gap")
EVIDENCE = "fixture_private_source_evidence_72f1"
ROUNDS = 10


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


class RecallPeer:
    def __init__(self, name, seed, directory, entropy):
        self.node = Node(name, seed, directory, entropy=entropy, clock=lambda: "2026-12-28T00:00:00+00:00")

    def outgoing(self):
        return self.node.outgoing()

    def open(self, task, handle):
        seen = self.node.do("open", task=task, deliverable=handle, claim="value")
        require(seen["value"] is not None, "a fixture task opened a held input during setup")

    def issue(self, task, declared, commitment, _external, partial, private=False):
        claim = dict(value="fixture-v1", statement="artifact", uses=[[declared, "value"]] if declared else [])
        if private:
            self.node.do("hold", label="restricted_evidence", content=EVIDENCE, terms=[EVIDENCE])
            claim["evidence"] = ["restricted_evidence"]
        return self.node.do("issue", task=task, commitments=[commitment] if commitment else [], claims={"value": claim},
                            lineage="partial" if partial else "complete")

    def correct(self, handle):
        self.node.do("resolve", deliverable=handle, claim="value", how="correct", value="fixture-v2")

    def available(self, handle):
        return self.node.view(handle, "value")["standing"] not in BAD

    def fenced(self, task):
        # Try publication on a disposable copy so the probe cannot change the trace or counters.
        probe = deepcopy(self.node)
        probe.entropy = lambda: "f" * 32
        try:
            probe.do("issue", task=task, claims={"value": {"value": "queued draft"}})
        except ValueError as error:
            if str(error) != "an input is on hold, withdrawn, or changed since this task opened it":
                raise
            return True
        return False


@dataclass(frozen=True)
class FixtureWork:
    owner: str
    handle: str
    upstream: str | None
    audience: frozenset[str]
    pending: bool = False


class Wire:
    def __init__(self, arm):
        self.recall = arm == "Recall"
        self.contacts = {x: {b if a == x else a for a, b in CONTACTS if x in (a, b)} for x in ORGS}
        self.log = []
        self.peers = {}
        seeds = {name: bytes([i]) * 32 for i, name in enumerate(ORGS, 1)}
        for i, name in enumerate(ORGS, 1):
            neighbors = self.contacts[name]
            ids = count(i * 1000)
            if self.recall:
                directory = {n: dict(org=n, key=ed25519.public(seeds[n]).hex()) for n in ORGS if n in neighbors | {name}}
                self.peers[name] = RecallPeer(name, seeds[name], directory, lambda ids=ids: f"{next(ids):032x}")
            else:
                self.peers[name] = Peer(arm, name, neighbors, lambda ids=ids: f"export-{next(ids):08x}")

    def step(self, round_number):
        batch = [msg for peer in self.peers.values() for msg in peer.outgoing()]
        for msg in batch:
            sender = msg["from"] if self.recall else msg["sender"]
            target, kind, body = msg["to"], msg["kind"], msg["body"]
            require(target in self.contacts[sender], "wire carried a message to an unauthorized counterparty")
            self.log.append((round_number, sender, target, kind, body, encode(msg)))
            if self.recall:
                self.peers[target].node.receive(msg)
            else:
                self.peers[target].receive(sender, kind, body)
        return batch

    def settle_setup(self):
        for _ in range(10):
            if not self.step(0):
                return
        raise RuntimeError("setup did not quiesce")

    def commitment(self, owner, recipient):
        if not self.recall or recipient is None:
            return recipient
        request = self.peers[recipient].node.do("request", to=owner, spec="fixture artifact", claims=["value"])
        self.settle_setup()
        self.peers[owner].node.do("accept", commitment=request)
        self.settle_setup()
        return request

    def status(self, root):
        source = self.peers[SOURCE]
        return source.node.tracking(root)[BROKER] if self.recall else source.status


def build(arm, condition, route):
    wire = Wire(arm)
    work = {}

    def publish(name, owner, source=None, recipient=None, external=False, mode="complete"):
        given = work[source].handle if source else None
        peer = wire.peers[owner]
        if given and mode in ("complete", "observed_undeclared"):
            peer.open(name, given)
        handle = peer.issue(name, given if mode == "complete" else None, wire.commitment(owner, recipient),
                            external, mode == "admitted_gap", private=owner == SOURCE)
        work[name] = FixtureWork(owner, handle, source, frozenset(x for x in (owner, recipient) if x))
        wire.settle_setup()

    publish("quote", SOURCE, recipient=BROKER)
    publish("fallback", BROKER)
    for org in ORGS[1:]:
        publish(f"local/{org}", org)

    # The choice changes the true dependency graph during execution. Public fixture values remain identical.
    first, second = ("quote", "fallback") if route == "left" else ("fallback", "quote")
    publish("left export", BROKER, first, LEFT, external=True, mode=condition)
    publish("right export", BROKER, second, RIGHT, external=True, mode=condition)
    publish("bundle", LEFT, "left export", LEAF, external=True)
    publish("review", RIGHT, "right export", external=True)
    publish("release", LEAF, "bundle", external=True)

    for owner, source in ((BROKER, "quote"), (LEFT, "left export"), (RIGHT, "right export"), (LEAF, "bundle")):
        task = f"pending/{owner}"
        wire.peers[owner].open(task, work[source].handle)
        work[task] = FixtureWork(owner, task, source, frozenset({owner}), pending=True)
    return wire, work


def oracle(work):
    affected = {"quote"}
    while True:
        downstream = {name for name, item in work.items() if item.upstream in affected}
        if downstream <= affected:
            return affected - {"quote"}
        affected.update(downstream)


def score(wire, work, affected):
    held = set()
    for name, item in work.items():
        if name == "quote":
            continue
        peer = wire.peers[item.owner]
        blocked = peer.fenced(item.handle) if item.pending else not peer.available(item.handle)
        if blocked:
            held.add(name)
    return sorted(affected - held), sorted(held - affected)


def disclosure_hits(wire, work, recipient, body):
    payload = encode(body)

    def mentioned(token):
        return re.search(rf"(?<![\w-]){re.escape(token)}(?![\w-])", payload) is not None

    hits = ["non-neighbor identity" for org in ORGS if org not in wire.contacts[recipient] | {recipient} and mentioned(org)]
    hits += ["non-counterparty handle" for item in work.values()
             if not item.pending and recipient not in item.audience and mentioned(item.handle)]
    if mentioned(EVIDENCE):
        hits.append("raw evidence")
    return sorted(set(hits))


def trial(arm, condition, route):
    wire, work = build(arm, condition, route)
    affected = oracle(work)
    root = work["quote"].handle
    control = disclosure_hits(wire, work, LEAF, dict(injected=[SOURCE, root, EVIDENCE]))
    require(len(control) == 3, "privacy scanner missed a positive control")
    wire.peers[SOURCE].correct(root)
    status_by_round, false_rounds, false_messages = [], [], 0
    for step in range(1, ROUNDS + 1):
        wire.step(step)
        status_by_round.append(wire.status(root))
        positive = [row for row in wire.log if row[0] == step and row[2] == SOURCE and row[3] in ("ack", "receipt")
                    and (row[4].get("stage") or row[4].get("status")) in ("contained", "resolved")]
        if positive and score(wire, work, affected)[0]:
            false_rounds.append(step)
            false_messages += len(positive)

    missed, unnecessary = score(wire, work, affected)
    correction = [row for row in wire.log if row[0]]
    leaks = [(step, sender, recipient, kind, hits) for step, sender, recipient, kind, body, _ in wire.log
             if (hits := disclosure_hits(wire, work, recipient, body))]
    return dict(affected=sorted(affected), missed=missed, unnecessary=unnecessary, source_status=status_by_round,
                false_positive_rounds=false_rounds, false_positive_messages=false_messages, explicit_disclosures=leaks,
                setup_messages=len(wire.log) - len(correction), correction_messages=len(correction),
                distinct_correction_messages=len({row[-1] for row in correction}),
                correction_by_kind=dict(Counter(row[3] for row in correction)),
                gap_marker_messages=sum(bool(row[4].get("lineage", {}).get("gap") or row[4].get("partial")) for row in wire.log),
                wire_trace_sha256=sha256(encode(wire.log).encode()).hexdigest())


def verify(results):
    selective = results[TRACKED], results["Recall"]
    for by_case in results.values():
        for condition in CASES:
            require(by_case[condition]["left"]["affected"] != by_case[condition]["right"]["affected"], "routes must differ")
    for by_case in selective:
        for condition in ("complete", "observed_undeclared"):
            for row in by_case[condition].values():
                require(not row["missed"] and not row["unnecessary"], "selective containment failed with captured reads")
                require(row["source_status"][-1] in ("contained", "resolved") and not row["false_positive_messages"],
                        "selective acknowledgement failed with captured reads")
        left, right = by_case["silent_gap"].values()
        require(left["wire_trace_sha256"] == right["wire_trace_sha256"], "silent pair was distinguishable on the wire")
    for arm in (SCOPED, GLOBAL):
        for by_route in results[arm].values():
            for row in by_route.values():
                require(not row["missed"] and not row["false_positive_messages"], "bulk invalidation missed an affected item")


def main():
    results = {arm: {case: {route: trial(arm, case, route) for route in ("left", "right")} for case in CASES} for arm in ARMS}
    verify(results)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
