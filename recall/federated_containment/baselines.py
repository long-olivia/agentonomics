"""Reference policies for one correction wave on the fixture's contact tree."""
from dataclasses import dataclass


SCOPED = "scoped versions"
GLOBAL = "global invalidation"
TRACKED = "distributed tracking"


@dataclass(frozen=True)
class Output:
    recipient: str | None
    source: str | None
    candidates: frozenset[str]
    external: bool


class Peer:
    def __init__(self, policy, name, neighbors, next_handle):
        self.policy, self.name, self.neighbors, self.next_handle = policy, name, neighbors, next_handle
        self.imports = {}
        self.outputs = {}
        self.reads = {}
        self.blocked = set()
        self.outbox = []
        self.parent = None
        self.waiting = set()
        self.unsure = False
        self.status = "sent"
        self.wave_started = False

    def send(self, recipient, kind, **body):
        self.outbox.append(dict(to=recipient, sender=self.name, kind=kind, body=body))

    def outgoing(self):
        batch, self.outbox = self.outbox, []
        return batch

    def open(self, task, handle):
        if handle not in self.imports and handle not in self.outputs:
            raise ValueError("input is unavailable locally")
        self.reads[task] = handle

    def issue(self, task, declared, recipient, external, partial, private=False):
        handle = self.next_handle()
        source = self.reads.pop(task, None) or declared
        candidates = frozenset(self.imports) if partial else frozenset()
        self.outputs[handle] = Output(recipient, source, candidates, external)
        if recipient:
            self.send(recipient, "deliver", handle=handle, partial=partial)
        return handle

    def available(self, handle):
        return handle not in self.blocked

    def fenced(self, task):
        if self.policy == TRACKED:
            return self.reads[task] in self.blocked
        # All pending fixture jobs were opened in the integration epoch.
        return self.wave_started

    def correct(self, handle):
        recipient = self.outputs[handle].recipient
        targets = [(p, "opaque-wave-1") for p in sorted(self.neighbors)] if self.policy == GLOBAL else [(recipient, handle)]
        self.start_wave(None, targets)

    def start_wave(self, parent, targets):
        if self.wave_started:
            raise ValueError("reference fixture supports one wave per peer")
        self.wave_started = True
        self.parent = parent
        self.waiting = set(targets)
        for recipient, handle in targets:
            self.send(recipient, "notice", handle=handle)
        self.acknowledge_if_done()

    def acknowledge_if_done(self):
        if not self.waiting:
            self.status = "unknown" if self.unsure else "contained"
            if self.parent:
                recipient, handle = self.parent
                self.send(recipient, "ack", handle=handle, status=self.status)

    def on_notice(self, sender, handle):
        if self.policy == GLOBAL:
            self.blocked.update(self.outputs)
            targets = [(p, handle) for p in sorted(self.neighbors - {sender})]
        else:
            if self.imports[handle] != sender:
                raise ValueError("notice must come from the immediate issuer")
            held = self.holds_from(handle)
            self.blocked.update(held | {handle})
            targets = [(self.outputs[x].recipient, x) for x in sorted(held) if self.outputs[x].recipient]
        self.start_wave((sender, handle), targets)

    def holds_from(self, handle):
        if self.policy == SCOPED:
            return {key for key, output in self.outputs.items() if output.external}
        candidates = {key for key, output in self.outputs.items() if handle in output.candidates}
        self.unsure = bool(candidates)
        held = {handle} | candidates
        while True:
            derived = {key for key, output in self.outputs.items() if output.source in held}
            if derived <= held:
                return held - {handle}
            held.update(derived)

    def receive(self, sender, kind, body):
        handle = body["handle"]
        if kind == "deliver":
            self.imports[handle] = sender
        elif kind == "notice":
            self.on_notice(sender, handle)
        elif kind == "ack":
            self.waiting.remove((sender, handle))
            self.unsure |= body["status"] == "unknown"
            self.acknowledge_if_done()
        else:
            raise ValueError(f"unrecognized message {kind}")
