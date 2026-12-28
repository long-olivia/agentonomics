"""One agent's gateway. It signs, records, holds and forwards. It never judges whether a claim is true.

Every input (a command from the agent, or a verified message) is one journal line. State and outgoing messages follow
from the journal alone, so a restart rebuilds both. Nothing here runs a model, a simulator or a network."""
import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets

from .envelope import Refused, canonical, digest, seal, verify

CHECKS = ("none", "compared with source", "reproduced")     # what an issuer may say it did
BAD = ("on hold", "withdrawn")
STAGES = ("sent", "received", "contained", "resolved")
CLAIM = {"value", "statement", "assumptions", "evidence", "issuer_check"}
CAVEAT = "A valid signature shows who sent this and that it was not altered. It does not show that it is right."


class Disclosure(Exception):
    """The agent tried to send something marked private. Nothing left."""


class Stopped(Exception):
    """A journal write may or may not have reached the disk. Only a restart, which reads the disk, can tell."""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def well_formed(claim):
    return (isinstance(claim, dict) and set(claim) == CLAIM and isinstance(claim["statement"], str)
            and (claim["value"] is None or isinstance(claim["value"], (str, int)))
            and isinstance(claim["assumptions"], list) and all(isinstance(a, str) for a in claim["assumptions"])
            and isinstance(claim["evidence"], list)
            and all(isinstance(e, dict) and set(e) == {"ref", "digest", "about"} and all(isinstance(x, str) for x in e.values())
                    for e in claim["evidence"])
            and isinstance(claim["issuer_check"], dict) and set(claim["issuer_check"]) == {"level", "how"}
            and claim["issuer_check"]["level"] in CHECKS and isinstance(claim["issuer_check"]["how"], str))


class Node:
    def __init__(self, me, seed, directory, journal=None, clock=now, entropy=lambda: secrets.token_hex(16)):
        self.me, self.seed, self.directory = me, seed, directory
        self.clock, self.entropy = clock, entropy
        self.path = Path(journal) if journal else None
        self.head, self.receipts, self.stopped = "", [], False
        self.s = dict(commitments={}, private={}, grants=set(), terms=set(), held={}, issued={}, opened={}, outbox={},
                      sent={}, acks={}, seen=set(), checks=[], disputes=[], obtained={}, refused=[],
                      reading={}, early={})
        if self.path and self.path.exists():
            raw = self.path.read_bytes()
            whole = raw[:raw.rfind(b"\n") + 1]
            if whole != raw:                # killed while writing: nothing had been sent on the strength of that line
                os.truncate(self.path, len(whole))
            for n, line in enumerate(whole.decode().splitlines(), 1):
                row = json.loads(line)
                if row["prev"] != self.head or row["digest"] != digest([row["prev"], json.dumps(row["entry"], sort_keys=True)]):
                    raise ValueError(f"journal line {n} was changed")
                self.head = row["digest"]
                self._apply(row["entry"])
            with open(self.path, "rb") as f:        # what was read back is what we now rely on
                os.fsync(f.fileno())

    def _ready(self):
        if self.stopped:
            raise Stopped("a journal write failed; restart this gateway from its journal")

    # The agent's side

    def do(self, op, **args):
        """Carry out one command, or change nothing. Commands are the ``_do_*`` methods."""
        if not hasattr(self, "_do_" + op):
            raise ValueError(f"no command {op}")
        return self._commit(dict(op=op, args=args, time=self.clock(), nonce=self.entropy()))

    def view(self, deliverable, claim):
        """Separate facts about one claim, never one verdict. The content itself comes only from ``open``, which is recorded."""
        self._ready()
        d, c = self._find(deliverable, claim)
        mine = deliverable in self.s["issued"]
        return dict(signed_by=self.me if mine else d["issuer"], signature="valid", revision=d["revision"], standing=c["standing"],
                    issuer_says_checked=c["public"]["issuer_check"], lineage=d["lineage"], caveat=CAVEAT,
                    my_checks=[x for x in self.s["checks"] if (x["deliverable"], x["claim"]) == (deliverable, claim)])

    def dependencies(self, deliverable):
        """Private. ``observed`` means the gateway handed the input over for that task. It does not show influence.
        Revision None: declared, but never opened in that task, so nobody knows which revision was used."""
        self._ready()
        return {name: [dict(deliverable=d, claim=x, basis=dep["basis"], revision=dep["revision"])
                       for (d, x), dep in sorted(c["deps"].items())]
                for name, c in self.s["issued"][deliverable]["claims"].items()}

    def tracking(self, deliverable):
        """How far each direct recipient says it has got with my latest notice. It is their word, about recorded work only."""
        self._ready()
        e = self.s["issued"][deliverable]
        return {q: self.s["acks"].get((deliverable, e["revision"], q), "sent") for q in e["to"]}

    # The wire

    def outgoing(self):
        """Everything still unconfirmed, plus receipts. Safe to call and send again at any time."""
        self._ready()
        # A delivery overtaken by a change waits until its recipient has the notice, so it is never seen as active.
        overtaken = {(self.s["sent"][i][0], self.s["sent"][i][2]) for i in self.s["outbox"]
                     if i in self.s["sent"] and self.s["sent"][i] not in self.s["acks"]}
        out = [e for e in self.s["outbox"].values()
               if e["kind"] != "deliver" or (e["body"]["deliverable"], e["to"]) not in overtaken] + self.receipts
        self.receipts = []
        return out

    def receive(self, envelope):
        """Returns "accepted" or "duplicate", or raises Refused. The sender learns of progress only by signed receipt."""
        self._ready()
        try:
            verify(envelope, self.me, self.directory)
            if envelope["id"] in self.s["seen"]:
                self._receipt(envelope)
                return "duplicate"
            self._commit(dict(op="receive", envelope=envelope, time=self.clock(), nonce=self.entropy()))
            return "accepted"
        except Refused as why:
            ident = envelope.get("id") if isinstance(envelope, dict) else None
            row = dict(id=ident if isinstance(ident, str) else None, reason=str(why))
            if row not in self.s["refused"]:
                self._commit(dict(op="refused", row=row))
            raise

    # Journal

    def _commit(self, entry):
        self._ready()
        before, queued = copy.deepcopy(self.s), list(self.receipts)
        entry = json.loads(json.dumps(entry))
        try:
            result = self._apply(entry)
            if self.path:
                row = dict(prev=self.head, entry=entry, digest=digest([self.head, json.dumps(entry, sort_keys=True)]))
                self.stopped = True                 # until the write is known to be safe
                with open(os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "a") as f:
                    f.write(json.dumps(row) + "\n")
                    f.flush()
                    os.fsync(f.fileno())
                self.head, self.stopped = row["digest"], False
            return result
        except BaseException:
            self.s, self.receipts = before, queued
            raise

    def _apply(self, entry):
        if entry["op"] == "refused":
            self.s["refused"].append(entry["row"])
            return None
        self.time, self.nonce = entry["time"], entry["nonce"]
        self.by_agent = entry["op"] != "receive"
        if self.by_agent:
            result = getattr(self, "_do_" + entry["op"])(**entry["args"])
        else:
            result = self._take(entry["envelope"])
        self._report_progress()
        return result

    def _send(self, to, kind, body):
        if self.by_agent and kind != "notice":      # a notice repeats what was already sent; _do_resolve guards what is new
            self._guard(to, body)
        envelope = seal(self.seed, self.me, to, kind, body, self.time)
        self.s["outbox"][envelope["id"]] = envelope
        return envelope["id"]

    def _guard(self, to, body):
        """Exact terms only. A paraphrase gets through."""
        terms = set(self.s["terms"]) | set(self.s["private"])
        for agent, entry in self.directory.items():
            if agent not in (self.me, to):
                terms |= {agent, agent.split("/")[-1]}
                if entry["org"] not in (self.directory[self.me]["org"], self.directory[to]["org"]):
                    terms |= {entry["org"], agent.split("/")[0]}
        for name, d in self.s["held"].items():
            if d["issuer"] != to:
                terms.add(name)
                terms |= {e["ref"] for c in d["claims"].values() for e in c["public"]["evidence"]}
        text = canonical(body).decode()
        found = sorted(t for t in terms if re.search(rf"(?<!\w){re.escape(t)}(?!\w)", text, re.I))
        if found:
            raise Disclosure(f"not sent to {to}: contains {', '.join(found)}")

    # Commands

    def _do_request(self, to, spec, claims):
        if to not in self.directory or to == self.me or not claims or not all(isinstance(c, str) for c in claims):
            raise ValueError("a request needs a known agent and named claims")
        cid = "K-" + self.nonce
        self.s["commitments"][cid] = dict(requester=self.me, supplier=to, spec=spec, claims=sorted(set(claims)), status="requested")
        self._send(to, "request", dict(commitment=cid, spec=spec, claims=sorted(set(claims))))
        return cid

    def _do_accept(self, commitment):
        self._answer(commitment, "accept", "accepted")

    def _do_decline(self, commitment):
        self._answer(commitment, "decline", "declined")

    def _answer(self, cid, kind, status):
        k = self.s["commitments"].get(cid)
        if not k or k["supplier"] != self.me or k["status"] != "requested":
            raise ValueError("no such open request to me")
        k["status"] = status
        self._send(k["requester"], kind, dict(commitment=cid))

    def _do_hold(self, label, content, terms=()):
        """Keep evidence private. Others see a random reference and a salted digest, which cannot be guessed from."""
        if label in self.s["private"]:
            raise ValueError("label in use")
        salt = digest(["salt", self.seed.hex(), self.nonce])
        text = json.dumps(content, sort_keys=True)
        self.s["private"][label] = dict(ref="E-" + self.nonce, salt=salt, text=text, digest=digest([salt, text]))
        self.s["terms"] |= set(terms)
        return "E-" + self.nonce

    def _do_mark(self, terms):
        self.s["terms"] |= set(terms)

    def _do_grant(self, label, to):
        if label not in self.s["private"] or to not in self.directory:
            raise ValueError("unknown evidence or agent")
        self.s["grants"].add((label, to))

    def _do_ask(self, deliverable, ref):
        d = self.s["held"].get(deliverable)
        if not d or not any(e["ref"] == ref for c in d["claims"].values() for e in c["public"]["evidence"]):
            raise ValueError("no such evidence reference on a deliverable I hold")
        self._send(d["issuer"], "ask", dict(ref=ref, nonce=self.nonce))

    def _do_open(self, task, deliverable, claim):
        """The way an agent reads an input. The gateway records it, whatever the agent later declares."""
        d, c = self._find(deliverable, claim)
        seen = dict(c["public"], standing=c["standing"], revision=d["revision"])
        if c["standing"] in BAD and deliverable in self.s["held"]:
            return seen | dict(value=None, statement="", assumptions=[])        # nothing usable shown, so nothing recorded
        self.s["opened"].setdefault(task, {})[deliverable, claim] = d["revision"]
        self.s["reading"].setdefault(task, set()).add((deliverable, claim))
        return seen

    def _do_close(self, task):
        """Say that nothing more will come of what this task read. Until then the task counts as work in progress."""
        if task not in self.s["reading"]:
            raise ValueError("no such task in progress")
        del self.s["reading"][task]

    def _do_check(self, deliverable, claim, outcome, how):
        """The recipient's own check. It stays local."""
        d, _ = self._find(deliverable, claim)
        self.s["checks"].append(dict(deliverable=deliverable, claim=claim, revision=d["revision"], outcome=outcome, how=how))

    def _do_dispute(self, deliverable, claim, note):
        """Tell the issuer something looks wrong. Only the issuer can then change it."""
        self._find(deliverable, claim)
        if deliverable not in self.s["held"]:
            raise ValueError("dispute what others sent; correct your own")
        self._send(self.s["held"][deliverable]["issuer"], "dispute", dict(deliverable=deliverable, claim=claim, note=note))

    def _do_issue(self, task, claims, commitments=(), lineage="complete"):
        """Deliver work under accepted commitments, or record an internal decision when there are none.
        Refused while any input is on hold, withdrawn or changed since this task read it."""
        if lineage not in ("complete", "partial") or not claims:
            raise ValueError("state lineage as complete or partial, and at least one claim")
        for cid in commitments:
            k = self.s["commitments"].get(cid)
            if not k or k["supplier"] != self.me or k["status"] != "accepted" or k["claims"] != sorted(claims):
                raise ValueError("needs an accepted commitment for exactly these claims")
        if len({self.s["commitments"][c]["requester"] for c in commitments}) < len(commitments):
            raise ValueError("one commitment for each recipient")
        reported = {name: [tuple(u) for u in c.get("uses", ())] for name, c in claims.items()}
        everything = {u for uses in reported.values() for u in uses}
        e = dict(to=sorted({self.s["commitments"][c]["requester"] for c in commitments}), revision=1, stated=lineage, claims={},
                 commitments={self.s["commitments"][c]["requester"]: c for c in commitments},
                 unsure=set(self.s["held"]) if lineage == "partial" else set())      # any of these may be the missing input
        for name, c in claims.items():
            e["claims"][name] = dict(public=self._public(c), standing="active", since=1, deps=self._deps(task, reported[name], everything))
            self._current(e["claims"][name]["deps"])
        self.s["reading"].pop(task, None)           # from here the work itself is tracked
        did = "D-" + self.nonce
        self.s["issued"][did] = e
        self._lineage(e)
        for cid in commitments:
            k = self.s["commitments"][cid]
            k["status"] = "delivered"
            self._send(k["requester"], "deliver", dict(deliverable=did, commitment=cid, lineage=e["lineage"],
                                                       claims={n: c["public"] for n, c in e["claims"].items()}))
        return did

    def _do_resolve(self, deliverable, claim, how, task=None, uses=(), drops=(), **changes):
        """Settle a claim of mine: "correct" (with new content), "reaffirm" or "withdraw".
        Earlier inputs stay, at the revision once read, unless this task read them again or ``drops`` names them."""
        e = self.s["issued"].get(deliverable)
        c = e and e["claims"].get(claim)
        if not c or how not in ("correct", "reaffirm", "withdraw"):
            raise ValueError("needs a claim I issued, and correct, reaffirm or withdraw")
        if c["standing"] == "withdrawn" or how == "reaffirm" and c["standing"] != "on hold":
            raise ValueError(f"cannot {how} a claim that is {c['standing']}")
        if how != "withdraw":
            uses = [tuple(u) for u in uses]
            deps, gone = self._deps(task, uses, set(uses)), {tuple(u) for u in drops}
            if not gone <= set(c["deps"]) - set(deps):
                raise ValueError("can drop only an earlier input that this task did not use")
            deps = {key: dep for key, dep in c["deps"].items() if key not in gone} | deps
            self._current(deps)
            c["deps"] = deps
            self.s["reading"].pop(task, None)
        if how == "correct":
            c["public"] = self._public({k: v for k, v in c["public"].items() if k not in ("evidence", "issuer_check")} | changes)
            for q in e["to"]:
                self._guard(q, c["public"])
        c["standing"] = {"correct": "corrected", "reaffirm": "reaffirmed", "withdraw": "withdrawn"}[how]
        self._lineage(e)
        self._changed(deliverable, [claim])
        self._cascade()

    def _public(self, c):
        shown = []
        for label in c.get("evidence", ()):
            if label not in self.s["private"]:
                raise ValueError(f"no private evidence {label}")
            p = self.s["private"][label]
            shown.append(dict(ref=p["ref"], digest=p["digest"], about=c.get("about", "record kept by the issuer")))
        claim = dict(value=c.get("value"), statement=c.get("statement", ""), assumptions=list(c.get("assumptions", ())), evidence=shown,
                     issuer_check=dict(c.get("issuer_check") or dict(level="none", how="")))
        canonical(claim)
        if not well_formed(claim):
            raise ValueError("malformed claim")
        return claim

    # Dependencies and cascades

    def _find(self, deliverable, claim):
        d = self.s["held"].get(deliverable) or self.s["issued"].get(deliverable)
        if not d or claim not in d["claims"]:
            raise ValueError("no such claim here")
        return d, d["claims"][claim]

    def _deps(self, task, uses, declared):
        """``declared`` is what any claim of this work reports. An opened input nobody reports counts against all of them."""
        opened, deps = self.s["opened"].get(task, {}), {}
        for key in uses:
            self._find(*key)
            deps[key] = dict(basis="both" if key in opened else "reported", revision=opened.get(key))
        for key, revision in opened.items():
            if key not in declared:
                deps[key] = dict(basis="observed", revision=revision)
        return deps

    def _lineage(self, e):
        """The only thing said outward about inputs: whether something is missing, never what."""
        gap = e["stated"] == "partial"
        for c in e["claims"].values():
            for (d, _), dep in c["deps"].items():
                source = self.s["held"].get(d) or self.s["issued"][d]
                gap |= dep["basis"] == "observed" or source["lineage"]["gap"]
        e["lineage"] = dict(stated=e["stated"], gap=gap)

    def _stale(self, key, dep):
        """An unknown revision counts as the first one, so any change at all makes it stale."""
        _, c = self._find(*key)
        return c["standing"] in BAD or c["since"] > (dep["revision"] or 1)

    def _current(self, deps):
        if any(self._stale(key, dep) for key, dep in deps.items()):
            raise ValueError("an input is on hold, withdrawn, or changed since this task opened it")

    def _cascade(self):
        """Put my claims on hold where an input changed, and follow my own chains until nothing moves."""
        moved = True
        while moved:
            moved = False
            for did, e in self.s["issued"].items():
                hit = []
                for name, c in e["claims"].items():
                    stale = [key for key, dep in c["deps"].items() if self._stale(key, dep)]
                    if c["standing"] == "withdrawn" or not stale:
                        continue
                    for d, _ in stale:
                        for root in self._roots(d):
                            self.s["held"][root]["touched"].add((did, name))
                    if c["standing"] != "on hold":
                        c["standing"] = "on hold"
                        hit.append(name)
                if hit:
                    self._changed(did, hit)
                    moved = True

    def _roots(self, d, seen=()):
        """The deliverables from others that an input of mine goes back to."""
        if d in self.s["held"]:
            return {d}
        return {r for c in self.s["issued"][d]["claims"].values() for x, _ in c["deps"] if x not in (*seen, d)
                for r in self._roots(x, (*seen, d))}

    def _changed(self, did, names):
        """New revision. A notice gives the full state of every claim ever changed, so the latest one is enough by itself,
        and every recipient of a revision holds the same state whichever earlier notices it missed."""
        e = self.s["issued"][did]
        e["revision"] += 1
        for name in names:
            e["claims"][name]["since"] = e["revision"]
        changes = {n: dict(standing=c["standing"], since=c["since"], claim=c["public"]) for n, c in e["claims"].items() if c["since"] > 1}
        for q in e["to"]:
            for old in [i for i, (d, _, to) in self.s["sent"].items() if (d, to) == (did, q)]:
                self.s["outbox"].pop(old, None)
            i = self._send(q, "notice", dict(deliverable=did, commitment=e["commitments"][q], revision=e["revision"], changes=changes,
                                             lineage=e["lineage"]))
            self.s["sent"][i] = (did, e["revision"], q)

    def _stage(self, source, d):
        """How far my side has got with the latest notice on ``source``. Recipients are not named or counted."""
        reach = 3
        for task, keys in self.s["reading"].items():        # still open on an old revision: it can issue nothing, but is not done
            for key in keys:
                if ((key[0] == source or key in d["touched"])
                        and self._stale(key, dict(revision=self.s["opened"][task][key]))):
                    reach = 2
        for e in self.s["issued"].values():                 # admits a missing input, which may be this one
            if source in e["unsure"] and any(c["standing"] != "withdrawn" for c in e["claims"].values()):
                reach = 1
        for did, name in d["touched"]:
            e = self.s["issued"][did]
            if e["claims"][name]["standing"] == "on hold":
                reach = min(reach, 2)
            for q in e["to"]:
                got = STAGES.index(self.s["acks"].get((did, e["revision"], q), "sent"))
                reach = min(reach, got if got >= 2 else 1)
        return STAGES[reach]

    def _report_progress(self):
        for source, d in self.s["held"].items():
            if d["notice"]:
                stage = self._stage(source, d)
                if STAGES.index(stage) > STAGES.index(d["reported"]):
                    d["reported"] = stage
                    self._receipt(d["notice"])

    def _receipt(self, envelope):
        """Signed progress. Receipts are never confirmed; a repeated message simply asks again."""
        if envelope["kind"] == "receipt":
            return
        stage = "received"
        if envelope["kind"] == "notice":
            d = self.s["held"].get(envelope["body"]["deliverable"])
            stage = d["reported"] if d and d["notice"]["id"] == envelope["id"] else "received"
        self.receipts.append(seal(self.seed, self.me, envelope["from"], "receipt", dict(of=envelope["id"], stage=stage), self.clock()))

    # Messages from others. Each handler checks everything before relying on it; _commit undoes a refusal.

    def _take(self, envelope):
        handler = getattr(self, "_on_" + envelope["kind"], None)
        if handler is None:
            raise Refused("unknown kind")
        try:
            handler(envelope["from"], envelope["body"], envelope)
        except (KeyError, TypeError, AttributeError, ValueError):
            raise Refused("malformed body") from None
        self.s["seen"].add(envelope["id"])
        d = self.s["held"].get(envelope["body"]["deliverable"]) if envelope["kind"] == "notice" else None
        if not d or d["notice"]["id"] != envelope["id"]:        # for a current notice, _report_progress answers
            self._receipt(envelope)

    def _on_request(self, sender, b, _):
        cid, claims = b["commitment"], b["claims"]
        if (not isinstance(cid, str) or cid in self.s["commitments"] or not isinstance(b["spec"], str) or not claims
                or not all(isinstance(c, str) for c in claims) or sorted(set(claims)) != claims):
            raise Refused("malformed request")
        self.s["commitments"][cid] = dict(requester=sender, supplier=self.me, spec=b["spec"], claims=claims, status="requested")

    def _on_accept(self, sender, b, _, status="accepted"):
        k = self.s["commitments"].get(b["commitment"])
        if not k or k["requester"] != self.me or k["supplier"] != sender or k["status"] != "requested":
            raise Refused("no such open request")
        k["status"] = status

    def _on_decline(self, sender, b, envelope):
        self._on_accept(sender, b, envelope, "declined")

    def _on_deliver(self, sender, b, _):
        k = self.s["commitments"].get(b["commitment"])
        if not k or k["requester"] != self.me or k["supplier"] != sender or k["status"] != "accepted":
            raise Refused("no accepted commitment")
        did, claims, lineage = b["deliverable"], b["claims"], self._read_lineage(b["lineage"])
        if not isinstance(did, str) or did in self.s["held"] or did in self.s["issued"]:
            raise Refused("identifier in use")
        if sorted(claims) != k["claims"] or not all(well_formed(c) for c in claims.values()):
            raise Refused("claims do not match the commitment")
        k["status"] = "delivered"
        self.s["held"][did] = dict(issuer=sender, revision=1, lineage=lineage, notice=None, notices={}, reported="sent", touched=set(),
                                   claims={n: dict(public=c, standing="active", since=1) for n, c in claims.items()})
        early = self.s["early"].pop(b["commitment"], None)
        if early and early["body"]["deliverable"] == did:
            self._on_notice(sender, early["body"], early)

    @staticmethod
    def _read_lineage(x):
        if set(x) != {"stated", "gap"} or x["stated"] not in ("complete", "partial") or not isinstance(x["gap"], bool):
            raise Refused("malformed lineage")
        return x

    def _on_notice(self, sender, b, envelope):
        d, revision, changes = self.s["held"].get(b["deliverable"]), b["revision"], b["changes"]
        if d and d["issuer"] != sender:
            raise Refused("only the issuer can change a deliverable")
        k = self.s["commitments"].get(b["commitment"])
        if not d and (not k or k["requester"] != self.me or k["supplier"] != sender or k["status"] != "accepted"
                      or not isinstance(b["deliverable"], str)):
            raise Refused("no such deliverable here")
        lineage = self._read_lineage(b["lineage"])
        if type(revision) is not int or revision < 2 or not changes or not set(changes) <= set(d["claims"] if d else k["claims"]):
            raise Refused("malformed notice")
        for c in changes.values():
            if (type(c["since"]) is not int or not 2 <= c["since"] <= revision or c["standing"] not in ("corrected", "reaffirmed", *BAD)
                    or not well_formed(c["claim"])):
                raise Refused("malformed notice")
        if not d:                                           # overtook its delivery: keep the newest until that arrives
            old = self.s["early"].get(b["commitment"])
            if old and old["body"]["revision"] == revision and old["id"] != envelope["id"]:
                raise Refused("two versions of one revision")
            if not old or old["body"]["revision"] < revision:
                self.s["early"][b["commitment"]] = envelope
            return
        if d["notices"].get(revision, envelope["id"]) != envelope["id"]:
            raise Refused("two versions of one revision")
        d["notices"][revision] = envelope["id"]
        if revision < d["revision"]:
            return                                          # overtaken by a later, complete notice
        d.update(revision=revision, lineage=lineage, notice=envelope, reported="sent")
        for name, c in changes.items():
            d["claims"][name] = dict(public=c["claim"], standing=c["standing"], since=c["since"])
        self._cascade()

    def _on_dispute(self, sender, b, _):
        e = self.s["issued"].get(b["deliverable"])
        if not e or sender not in e["to"] or b["claim"] not in e["claims"] or not isinstance(b["note"], str):
            raise Refused("no such claim sent to you")
        self.s["disputes"].append(dict(by=sender, deliverable=b["deliverable"], claim=b["claim"], note=b["note"]))

    def _on_ask(self, sender, b, _):
        for label, p in self.s["private"].items():
            if p["ref"] == b["ref"] and (label, sender) in self.s["grants"]:
                self._send(sender, "evidence", dict(ref=p["ref"], salt=p["salt"], text=p["text"]))
                return
        self._send(sender, "unavailable", dict(ref=b["ref"]))       # the same whether it is missing or not allowed

    def _on_evidence(self, sender, b, _):
        known = {e["digest"] for d in self.s["held"].values() if d["issuer"] == sender
                 for c in d["claims"].values() for e in c["public"]["evidence"] if e["ref"] == b["ref"]}
        if digest([b["salt"], b["text"]]) not in known:
            raise Refused("evidence does not match its digest")
        self.s["obtained"][b["ref"]] = json.loads(b["text"])

    def _on_unavailable(self, sender, b, _):
        self.s["obtained"].setdefault(b["ref"], None)

    def _on_receipt(self, sender, b, _):
        of, stage = b["of"], STAGES.index(b["stage"])
        if of in self.s["sent"]:
            did, revision, q = key = self.s["sent"][of]
            if q != sender:
                raise Refused("receipt from someone else")
            if stage > STAGES.index(self.s["acks"].get(key, "sent")):
                self.s["acks"][key] = b["stage"]
            if stage == 3:                                  # until then the notice is repeated, which asks for progress
                self.s["outbox"].pop(of, None)
        elif of in self.s["outbox"]:
            if self.s["outbox"][of]["to"] != sender:
                raise Refused("receipt from someone else")
            del self.s["outbox"][of]
