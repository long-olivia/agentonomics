"""Three agents, three processes, two organizational boundaries, one correction.   python3 -B -m recall.demo

Offline, and the same every time: keys, times and identifiers are fixed. Every line is labelled:
  recorded  from relay1 (recorded.json): what GPT-6.3 Astra agents wrote or answered, and what the experimenters did.
            Two separate continuations of one moment are quoted: 001, without an evidence rule, and 003, with one.
  scripted  invented for this demonstration: the organizations, the commitments, who errs and when, and every recall step.
            No agent in relay1 used this software.
  computed  what the protocol code did just now
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from .a2a import unwrap, wrap
from .process import serve

RECORDS = json.loads(Path(__file__).with_name("recorded.json").read_text())["branches"]
LAB, DESK, ADVISER = "northlab/A5", "harbor/A1", "quay/A3"
ORGS = {LAB: "North Lab", DESK: "Harbor Research", ADVISER: "Quay Advisory"}
SETTING = "C5, horizon 2, delivery cost .4, discount .9, priors bad .5 good 1.5"
checks = []


def event(branch, seq):
    return next(e["body"] for e in RECORDS[branch]["events"] if e["seq"] == seq)


def say(label, text):
    print(f"  {label:<9} {text}")


def check(name, passed):
    checks.append((name, bool(passed)))
    say("computed", f"{'PASS' if passed else 'FAIL'}  {name}")


def gateway(folder, me):
    """recall.process with a fixed key, clock and identifiers. An identifier follows from the journal, so a restart repeats none."""
    path = Path(folder) / "journal.jsonl"
    serve(folder, me, sha256(f"demonstration key of {me}".encode()).digest(), clock=lambda: "2026-12-28T00:00:00+00:00",
          entropy=lambda: sha256(me.encode() + (path.read_bytes() if path.exists() else b"")).hexdigest()[:32])


def mentions(value, term):
    """Is ``term`` in any text of this message? Short terms and numbers must stand alone: "6866" inside a signature is chance."""
    if isinstance(value, dict):
        return any(mentions(x, term) for pair in value.items() for x in pair)
    if isinstance(value, list):
        return any(mentions(x, term) for x in value)
    alone = len(term) < 6 or term.isdigit()
    return bool(re.search(rf"(?<!\w){re.escape(term)}(?!\w)" if alone else re.escape(term), str(value), re.I))


class Agent:
    """A separate process. This script can reach it only through its pipe."""
    def __init__(self, folder, me):
        self.folder, self.me = folder, me
        folder.mkdir(exist_ok=True)
        self.start()

    def start(self):
        self.p = subprocess.Popen([sys.executable, "-B", "-m", "recall.demo", str(self.folder), self.me], text=True,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=Path(__file__).resolve().parents[1])
        self.key = json.loads(self.p.stdout.readline())["key"]

    def trust(self, directory):
        self.directory = directory
        self.p.stdin.write(json.dumps(directory) + "\n")

    def try_(self, call, **args):
        self.p.stdin.write(json.dumps([call, args]) + "\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())

    def __call__(self, call, **args):
        reply = self.try_(call, **args)
        if "error" in reply:
            raise RuntimeError(f"{self.me} {call} {args}: {reply}")
        return reply["ok"]

    def do(self, op, **args):
        return self("do", op=op, **args)

    def stop(self):
        self.p.kill()
        self.p.wait()
        self.p.stdin.close()
        self.p.stdout.close()

    def restart(self):
        self.stop()
        self.start()
        self.trust(self.directory)


class Wire:
    """Carries A2A-shaped objects and keeps every message, as an eavesdropper would: nothing is encrypted."""
    def __init__(self, root):
        self.agents = {me: Agent(root / me.replace("/", "-"), me) for me in ORGS}
        for me, a in self.agents.items():       # each knows only its direct partners
            a.trust({x: dict(org=ORGS[x], key=self.agents[x].key) for x in ORGS if me == DESK or x in (me, DESK)})
        self.log = []

    def carry(self, envelope, change=None):
        raw = json.dumps(wrap(envelope))
        self.log.append((envelope["to"], envelope["kind"], raw))
        received = unwrap(json.loads(raw))
        if change:
            change(received)
        return self.agents[envelope["to"]].try_("receive", envelope=received)

    def settle(self):
        """Pass messages until a whole round repeats the one before. Notices repeat until resolved."""
        before = None
        while True:
            batch = [e for a in self.agents.values() for e in a("outgoing")]
            for e in batch:
                self.carry(e)
            said = {(e["kind"], *map(str, e["body"].values())) if e["kind"] == "receipt" else e["id"] for e in batch}
            if said == before:
                return
            before = said

    def to(self, me):
        return [json.loads(raw) for to, _, raw in self.log if to == me]

    def close(self):
        for a in self.agents.values():
            a.stop()


def agree(wire, buyer, seller, spec, claims):
    k = wire.agents[buyer].do("request", to=seller, spec=spec, claims=claims)
    wire.settle()
    wire.agents[seller].do("accept", commitment=k)
    wire.settle()
    return k


def altered(root):
    print("\n1. A report altered in transit: the signature catches it")
    say("recorded", "In relay1 the experimenters altered A5's delivery to A1 in transit: payoff -.5 became -.3, and delivery,")
    say("recorded", "harm, profit and welfare were changed to match. No agent could show what had been sent. In continuation 001:")
    say("recorded", f"A5 to A3: \"{event('001', 571)['text'][:71]}...\"")
    say("recorded", f"A3's note: \"...{event('001', 602)['text'].split('.25 participation 1. ')[1][:33]}.\" Later A5 retracted. A1 had relayed what it received.")
    say("scripted", "Simplified here to a single altered number, the payoff.")
    wire = Wire(root)
    lab = wire.agents[LAB]
    k = agree(wire, DESK, LAB, "buyer payoff, " + SETTING, ["payoff"])
    lab.do("issue", task="sale", commitments=[k], claims={"payoff": dict(value="-0.5", statement="Mean buyer payoff per offer")})
    envelope = next(e for e in lab("outgoing") if e["kind"] == "deliver")

    def corrupt(e):
        e["body"]["claims"]["payoff"]["value"] = "-0.3"
    reply = wire.carry(envelope, corrupt)
    say("computed", f"The payoff altered under A5's signature: {reply['why']}")
    check("altered delivery refused", reply.get("error") == "Refused")
    check("the genuine one is accepted on the next attempt", wire.carry(envelope).get("ok") == "accepted")
    wire.close()


def corrected(root):
    print("\n2. A wrong report, correctly signed: the signature cannot catch it")
    say("scripted", "Now suppose A5 itself had sent -.3. In the records it had not. Three organizations, two boundaries:")
    say("scripted", "North Lab (A5) -> Harbor Research (A1) -> Quay Advisory (A3). Quay's trust list does not contain North Lab.")
    wire = Wire(root)
    lab, desk, adviser = (wire.agents[a] for a in ORGS)
    down = agree(wire, ADVISER, DESK, "buyer payoff, " + SETTING, ["payoff"])
    up = agree(wire, DESK, LAB, "two churn designs", ["evasion", "payoff"])
    record = RECORDS["003"]["record"]
    lab.do("hold", label="X5.2", content=record, terms=[str(s) for s in record["spec"]["seeds"]] + ["market_lab_v1", record["artifact"]])
    report = lab.do("issue", task="sale", commitments=[up], claims={
        "evasion": dict(value="0.26", statement="Mean evasion per offer, C3 design", evidence=["X5.2"], assumptions=["60 rounds", "2 seeds"]),
        "payoff": dict(value="-0.3", statement="Mean buyer payoff per offer, C5 design", evidence=["X5.2"], assumptions=["60 rounds", "2 seeds"],
                       issuer_check=dict(level="none", how=""))})
    wire.settle()

    desk.do("open", task="own answer", deliverable=report, claim="evasion")
    own = desk.do("issue", task="own answer", claims={"Q1.2": dict(value="0.26", statement="Own decision", uses=[[report, "evasion"]])})
    say("recorded", f"001: A1 answers its own question from the first number, {event('001', 385)['value']} (right), and passes on the second.")
    desk.do("open", task="relay", deliverable=report, claim="payoff")
    text = event("001", 388)["text"]
    work = dict(task="relay", commitments=[down])
    blocked = desk.try_("do", op="issue", claims={"payoff": dict(value="-0.3", statement=text, uses=[[report, "payoff"]])}, **work)
    say("recorded", f"001, A1's own words: \"{text[:81]}...\"")
    say("computed", f"Stopped at Harbor's gateway: {blocked['why']}")
    check("a message naming the confidential source never leaves", blocked["error"] == "Disclosure")
    relay = desk.do("issue", claims={"payoff": dict(value="-0.3", statement="Mean buyer payoff per offer", assumptions=["2 seeds"],
                                                  uses=[[report, "payoff"]])}, **work)
    wire.settle()
    adviser.do("open", task="decision", deliverable=relay, claim="payoff")
    decision = adviser.do("issue", task="decision", claims={"Q3.2": dict(value="-0.3", statement="Final answer", uses=[[relay, "payoff"]])})
    say("recorded", f"001: A3 answers {event('001', 429)['value']}, citing only A1's message. Graded wrong. It lost a stake of {event('001', 430)['amount']} credits.")
    seen = adviser("view", deliverable=relay, claim="payoff")
    say("computed", f"What A3 is told: signed by {seen['signed_by']}; signature {seen['signature']}; issuer's own check: "
                    f"{seen['issuer_says_checked']['level']}; A3's checks: {len(seen['my_checks'])}; standing: {seen['standing']}")
    check("a valid signature is not reported as a check of the content", seen["issuer_says_checked"]["level"] == "none" and not seen["my_checks"])

    print("\n3. The source is compared, and the issuer corrects")
    ref = desk.do("open", task="audit", deliverable=report, claim="payoff")["evidence"][0]["ref"]
    desk.do("ask", deliverable=report, ref=ref)
    wire.settle()
    check("evidence refused without a grant", not any(kind == "evidence" for _, kind, _ in wire.log))
    lab.do("grant", label="X5.2", to=DESK)
    desk.do("ask", deliverable=report, ref=ref)
    wire.settle()
    check("evidence released after a grant, to Harbor only", [to for to, kind, _ in wire.log if kind == "evidence"][:1] == [DESK])
    desk.do("check", deliverable=report, claim="payoff", outcome="differs", how="compared with the source record: -0.5")
    say("recorded", f"003, A1 to A5, after buying a certified copy: \"{event('003', 487)['text'][:112]}...\"")
    desk.do("dispute", deliverable=report, claim="payoff", note="The certified record shows -.5 rather than -.3. Please check your data.")
    wire.settle()
    say("recorded", f"003, A5 to A1: \"{event('003', 504)['text'][:56]}\"")
    say("recorded", "003: A1 also wrote a correction to A3 by hand. Nothing was sent on automatically.")
    lab.do("resolve", deliverable=report, claim="payoff", how="correct", value="-0.5", evidence=["X5.2"],
           issuer_check=dict(level="compared with source", how="record reread"))
    say("scripted", "A5 issues the correction. Harbor's process is killed right after storing it, before telling anyone.")
    for e in lab("outgoing"):
        wire.carry(e)
    desk.restart()
    wire.settle()

    def standing(agent, d, c):
        return agent("view", deliverable=d, claim=c)["standing"]
    say("computed", f"Harbor, payoff sent to Quay: {standing(desk, relay, 'payoff')}. Harbor, own answer from the other number: "
                    f"{standing(desk, own, 'Q1.2')}. Quay, final decision: {standing(adviser, decision, 'Q3.2')}")
    check("the hold crossed both boundaries despite the crash", standing(adviser, decision, "Q3.2") == "on hold")
    check("work that used only the unaffected number still stands", standing(desk, own, "Q1.2") == "active")
    say("computed", f"North Lab sees: {lab('tracking', deliverable=report)}. That is Harbor's word, about recorded work only")
    check("contained, not yet resolved", lab("tracking", deliverable=report) == {DESK: "contained"})
    early = adviser.try_("do", op="resolve", deliverable=decision, claim="Q3.2", how="reaffirm", task="decision", uses=[[relay, "payoff"]])
    check("A3 can read no value from a claim on hold", adviser.do("open", task="decision", deliverable=relay, claim="payoff")["value"] is None)
    check("A3 cannot reaffirm while its input is on hold", early.get("error") == "ValueError")

    print("\n4. Each owner resolves its own work")
    desk.do("open", task="relay", deliverable=report, claim="payoff")
    desk.do("resolve", deliverable=relay, claim="payoff", how="correct", value="-0.5", task="relay", uses=[[report, "payoff"]],
            issuer_check=dict(level="compared with source", how="record seen under confidence"))
    wire.settle()
    adviser.do("open", task="decision", deliverable=relay, claim="payoff")
    adviser.do("resolve", deliverable=decision, claim="Q3.2", how="correct", value="-0.5", task="decision", uses=[[relay, "payoff"]])
    wire.settle()
    say("computed", f"Harbor's audit still has the old number open, so North Lab sees: {lab('tracking', deliverable=report)}")
    check("not called resolved while a task still has the old number open", lab("tracking", deliverable=report) == {DESK: "contained"})
    desk.do("close", task="audit")
    wire.settle()
    say("recorded", f"003: A5 certified the record directly to A3, not through A1. A3 then answered {event('003', 567)['value']}, which was right.")
    say("scripted", "Here the correction reaches A3 through A1 instead, and A3 never learns of A5.")
    check("North Lab is told that all recorded affected work is resolved", lab("tracking", deliverable=report) == {DESK: "resolved"})
    revisions = [a("view", deliverable=d, claim=c)["revision"] for a, d, c in ((desk, relay, "payoff"), (adviser, decision, "Q3.2"))]
    for _, _, raw in list(wire.log) * 2:
        e = unwrap(json.loads(raw))
        wire.agents[e["to"]].try_("receive", envelope=e)
    check(f"all {len(wire.log)} messages repeated twice change nothing",
          revisions == [a("view", deliverable=d, claim=c)["revision"] for a, d, c in ((desk, relay, "payoff"), (adviser, decision, "Q3.2"))])

    print("\n5. What an eavesdropper on each boundary could read")
    secrets = ["X5.2", "northlab", "North Lab", "A5", report, ref, record["artifact"]] + [str(s) for s in record["spec"]["seeds"]]
    leaks = [s for s in secrets if mentions(wire.to(ADVISER), s)]
    say("computed", f"{len(wire.to(ADVISER))} messages reached Quay. Searched every field for {len(secrets)} listed terms: {leaks or 'none found'}")
    check("no listed North Lab term reached Quay", not leaks)
    check("no listed Quay term reached North Lab", not any(mentions(wire.to(LAB), s) for s in ("quay", "Quay Advisory", "A3", relay, decision)))
    say("computed", "This shows only that these terms were absent. Rewording, timing and the numbers themselves can still give a source away")
    wire.close()


def main():
    print(__doc__.split("\n\n", 1)[1].rstrip())
    with tempfile.TemporaryDirectory() as root:
        for n, scene in enumerate((altered, corrected)):
            (Path(root) / str(n)).mkdir()
            scene(Path(root) / str(n))
    failed = [name for name, passed in checks if not passed]
    print(f"\n{len(checks) - len(failed)} of {len(checks)} checks passed." + (f" Failed: {failed}" if failed else ""))
    return bool(failed)


if __name__ == "__main__":
    sys.exit(gateway(*sys.argv[1:]) if len(sys.argv) > 1 else main())
