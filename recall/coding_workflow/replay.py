"""Offline comparison for Claude Code #99111. Run from the repo root with -m."""
import itertools
import json

from recall import ed25519
from recall.node import BAD, Node


LEAD, IMPLEMENTER, CHECKER = "planning/lead", "frontend/implementer", "quality/checker"
OLD, CURRENT = "name", "display_name"
OWNER = {"contract": LEAD, "adapter": IMPLEMENTER, "test": CHECKER,
         "release": CHECKER, "recheck": CHECKER, "docs": CHECKER}
RECIPIENT = {"contract": IMPLEMENTER, "adapter": CHECKER}
INPUT = {"adapter": "contract", "test": "adapter", "release": "adapter", "recheck": "adapter"}
ARMS = ("interactive", "scoped versions", "Recall")


class Plain:
    def __init__(self, versioned):
        self.versioned = versioned
        self.epoch = {"api": 1, "docs": 1}
        self.outputs = {}
        self.opened = {}
        self.pending = False

    def scope(self, artifact):
        return "docs" if artifact == "docs" else "api"

    def correct(self):
        self.pending = True

    def boundary(self, number):
        if self.pending and number == (1 if self.versioned else 9):
            if self.versioned:
                self.epoch["api"] += 1
            self.publish("contract", CURRENT)
            self.pending = False

    def available(self, artifact):
        return artifact in self.outputs and self.outputs[artifact][1] == self.epoch[self.scope(artifact)]

    def read(self, task):
        artifact = INPUT[task]
        if self.available(artifact):
            value, epoch = self.outputs[artifact]
            self.opened[task] = epoch
            return value
        return None

    def publish(self, task, value):
        epoch = self.epoch[self.scope(task)]
        if self.versioned and task in INPUT and self.opened[task] != epoch:
            return False
        self.outputs[task] = (value, epoch)
        return True

    def close(self, task):
        self.opened.pop(task, None)

    def tracking(self):
        return None


class Recall:
    def __init__(self, chained):
        names = (LEAD, IMPLEMENTER, CHECKER) if chained else (LEAD, IMPLEMENTER)
        seeds = {name: bytes([i]) * 32 for i, name in enumerate(names, 1)}
        directory = {name: dict(org=name.split("/")[0], key=ed25519.public(seed).hex())
                     for name, seed in seeds.items()}
        ids = itertools.count(1)
        self.nodes = {name: Node(name, seed, directory, clock=lambda: "2026-12-28T00:00:00+00:00",
                                 entropy=lambda: f"{next(ids):032x}") for name, seed in seeds.items()}
        self.outputs = {}
        self.commitments = {}
        for artifact, recipient in RECIPIENT.items():
            if recipient not in self.nodes:
                continue
            cid = self.nodes[recipient].do("request", to=OWNER[artifact], spec=artifact, claims=[artifact])
            self.boundary(0)
            self.nodes[OWNER[artifact]].do("accept", commitment=cid)
            self.boundary(0)
            self.commitments[artifact] = [cid]

    def boundary(self, _number):
        # Snapshot the batch so cascades can advance only one hop per boundary.
        messages = [message for node in self.nodes.values() for message in node.outgoing()]
        for message in messages:
            self.nodes[message["to"]].receive(message)

    def correct(self):
        require(self.publish("contract", CURRENT), "source correction refused")

    def available(self, artifact):
        did = self.outputs.get(artifact)
        return did is not None and self.nodes[OWNER[artifact]].view(did, artifact)["standing"] not in BAD

    def read(self, task):
        artifact = INPUT[task]
        return self.nodes[OWNER[task]].do("open", task=task, deliverable=self.outputs[artifact],
                                          claim=artifact)["value"]

    def publish(self, task, value):
        owner = self.nodes[OWNER[task]]
        uses = [[self.outputs[INPUT[task]], INPUT[task]]] if task in INPUT else []
        try:
            if task in self.outputs:
                owner.do("resolve", deliverable=self.outputs[task], claim=task, how="correct",
                         task=task, uses=uses, value=value)
            else:
                self.outputs[task] = owner.do("issue", task=task, commitments=self.commitments.get(task, []),
                                              claims={task: dict(value=value, uses=uses, statement=task)})
        except ValueError as error:
            if str(error) != "an input is on hold, withdrawn, or changed since this task opened it":
                raise
            return False
        return True

    def close(self, task):
        self.nodes[OWNER[task]].do("close", task=task)

    def tracking(self):
        return self.nodes[LEAD].tracking(self.outputs["contract"])[IMPLEMENTER]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def workflow(arm, chained=False):
    return Recall(chained) if arm == "Recall" else Plain(arm == "scoped versions")


def publish(api, artifact, value):
    require(api.publish(artifact, value), f"{artifact} publication refused")


def direct(arm):
    api = workflow(arm)
    publish(api, "contract", OLD)
    api.boundary(0)
    require(api.read("adapter") == OLD, "initial contract unavailable")
    api.correct()
    calls = 1  # The first old-brief call is already in flight.
    exposure = repaired_at = None
    stale_releases = 0
    for step in range(1, 11):
        api.boundary(step)
        if exposure is None and api.read("adapter") == CURRENT:
            exposure = step
        if exposure is None and step < 8:
            calls += 1
        if exposure is None and step == 8:
            publish(api, "adapter", OLD)
            stale_releases += 1
        if exposure is not None and step == exposure + 1:
            publish(api, "adapter", CURRENT)
            repaired_at = step
    return dict(tool_calls=calls, redundant_calls=calls - 1, new_stale_outputs=stale_releases,
                corrected_input_at=exposure, all_current_at=repaired_at,
                unresolved_at_cutoff=int(repaired_at is None or not api.available("adapter")))


def chain(arm):
    api = workflow(arm, chained=True)
    publish(api, "contract", OLD)
    api.boundary(0)
    publish(api, "adapter", api.read("adapter"))
    api.boundary(0)
    publish(api, "test", api.read("test"))
    publish(api, "docs", "formatting only")
    candidate = api.read("release")
    require(candidate == OLD, "the release must begin on the original artifact")
    api.correct()

    contained_at = None
    for step in (1, 2):
        api.boundary(step)
        if contained_at is None and not any(api.available(work) for work in ("adapter", "test")):
            contained_at = step
    exposed = sum(api.available(work) for work in ("adapter", "test"))
    docs_recheck = int(not api.available("docs"))
    stale_release = int(api.publish("release", candidate))
    if not stale_release:
        api.close("release")
    obsolete_recheck = int(api.read("recheck") == OLD)
    if obsolete_recheck:
        api.close("recheck")

    # Give each owner one repair opportunity. Delivery of the updated adapter
    # takes a separate boundary, just as delivery of its hold did.
    api.boundary(3)
    recall_receipt = api.tracking()
    adapter_fixed = api.read("adapter") == CURRENT
    if adapter_fixed:
        publish(api, "adapter", CURRENT)
    api.boundary(4)
    test_fixed = api.read("test") == CURRENT
    if test_fixed:
        publish(api, "test", CURRENT)
    return dict(new_stale_outputs=stale_release, stale_outputs_available_at_probe=exposed,
                redundant_checks=obsolete_recheck + docs_recheck, unnecessary_docs_checks=docs_recheck,
                contained_at=contained_at, all_current_at=4 if adapter_fixed and test_fixed else None,
                unresolved_at_cutoff=2 - int(adapter_fixed) - int(test_fixed), recall_receipt_at_3=recall_receipt)


def main():
    print(json.dumps({arm: {"direct": direct(arm), "downstream": chain(arm)} for arm in ARMS}, indent=2))


if __name__ == "__main__":
    main()
