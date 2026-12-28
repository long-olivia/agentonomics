# Recall

**When one agent's work turns out to be wrong, find the recorded work that depended on it, one organization at a time, without the gateway naming where it came from.**

This is an exploratory reference implementation: a small offline prototype for studying one problem. **It is not a protocol proposal and does not compete with [ACDP](ACDP.md),** which already specifies most of what it does. The part that may be worth adding to ACDP is described in [PROPOSAL.md](PROPOSAL.md).

The name is borrowed from product recalls. Food law asks each business to know its immediate suppliers and customers, [one step back and one step forward](https://www.legislation.gov.uk/eur/2002/178/article/18). ACDP uses "recall" too, so this name should change before anything is published.

```bash
python3 -B -m recall.demo
```

It runs in seconds, with no network, model or installation, and prints the same output every time. Three processes stand for three organizations. Every line says whether it is *recorded* (from our experiments), *scripted* (invented for the demonstration) or *computed*.

## How it works

Each agent works through a **gateway** that signs, records, holds and forwards.

1. **Agree.** One agent requests named claims. The other accepts.
2. **Deliver.** Each claim carries a value, its assumptions, references to evidence, and what the issuer says it checked.
3. **Use.** The recipient opens a claim for a task. The gateway logs that, and which revision, whatever the agent later declares.
4. **Correct.** Only the issuer can correct or withdraw a claim. Every claim recorded as depending on it goes on hold, and each gateway tells its own direct recipients. A held claim from someone else shows no value.
5. **Resolve.** Each owner corrects, reaffirms or withdraws its own work. Earlier inputs stay on record unless the owner drops them by name. Nothing is recomputed automatically.
6. **Report back.** The issuer hears "received", then "contained", then "resolved".

New work is refused while any of its inputs is on hold, withdrawn, or changed since the task read it.

## What "contained" means, and what it does not

These are statements by each gateway about **its own records**. They hold only while every organization in the chain runs an honest gateway and its agents read inputs through it.

| Report | Means | Does not mean |
|---|---|---|
| **Received** | The notice arrived. Also used when a gateway cannot say more: a recipient has not answered, or some of its work admits a missing input | That anything is wrong, or right |
| **Contained** | All work recorded as affected is on hold or already resolved, here and at every recipient that work went to. Tasks still open on the old value can issue nothing until they read the new one | That unrecorded use has stopped, or that past actions are undone |
| **Resolved** | The same work has been settled by its owners, and no recorded task still has the old value open | That the new values are right. **It is also the answer when no use was recorded** |

The issuer is not told who else was affected.

## Distinctions it keeps

| These are different | How |
|---|---|
| **Provenance and correctness** | A valid signature shows who sent something and that it was not altered. The view of a claim lists signature, the issuer's own check, my check and current standing. There is no "trusted" field |
| **Reported and observed dependencies** | *Reported*: the agent declared it. *Observed*: the gateway handed it over for that task. Neither proves influence |
| **Observed by whom** | The log is independent of the agent, **not of its organization**. Outsiders still take the organization's word |
| **Read and declared** | A declared input that the task never opened has an unknown revision. Any change to it causes a hold |

If an agent opens something and does not declare it, recipients see that the lineage has a gap, but not what is missing.

## What the gateway keeps back

- **Evidence** stays with its owner. Others get a random reference and a salted digest. The owner can release a record to one named agent, who can check it against the digest. A refusal looks the same as "no such record".
- **Identifiers.** The gateway does not pass on the names or identifiers of an agent's suppliers and customers.
- **Marked terms** are blocked before sending. In the demonstration this stops A1's recorded message, which named its source.

**This is not confidentiality in general.** Messages are not encrypted. The filter matches exact terms, so rewording passes. Values and timing can still give a source or a customer away.

## What already exists, and what this adds

| Existing work | What it provides | What it leaves open |
|---|---|---|
| [A2A 1.0](https://a2a-protocol.org/latest/specification/) | Tasks, messages, artifacts, signed Agent Cards, extensions | In the parts we read: no signed artifacts, dependencies or corrections. A finished task accepts no further messages |
| [ACDP](https://github.com/agentcontextdistributionprotocol/agentcontextdistributionprotocol) (**closest**) | Signed work, lineage, versions, retraction, a verifiable feed of changes with optional alerts, offline checking of whole chains, an A2A binding. **More complete than Recall in most respects** | No acknowledgement that a recipient acted, and no signed way to say that lineage is incomplete. A listed source is visible to every reader. [Full comparison](ACDP.md) |
| [A2A issue 1140](https://github.com/a2aproject/A2A/issues/1140) | A proposal for hashes and signatures on artifacts | Corrections |
| [Rosetta issue 1560](https://github.com/Entif-AI/Rosetta/issues/1560) | Impact of an invalid artifact, and revalidation | Signing, notices, privacy between organizations |
| [W3C PROV](https://www.w3.org/TR/prov-dm/), [Verifiable Credentials](https://www.w3.org/TR/vc-data-model-2.0/) | Vocabulary for derivation and invalidation; revocable signed claims. The latter also says verifiable does not mean true | Telling anyone downstream |
| [Revocation Is Not Complete at Receipt](https://arxiv.org/abs/2610.15991) | Evidence that a delivered revocation may not be enforced. Our three stages follow this idea | It covers permissions, not work products |
| [JPMorgan, *Trust in the Agentic Economy*](https://www.jpmorgan.com/content/dam/jpm/static_sites/kinexys/documents/kinexys-trust-in-the-agentic-economy.pdf) | **May this agent act?** Identity, mandate and controls, tested between one client and one bank | Whether a work product is right, and what happens when it is not. It names multi-party settings as a next step |
| [*One in a Trillion*](https://www.lesswrong.com/posts/RMckLtiAwdoBuAbSn/one-in-a-trillion-we-need-a-social-contract-for-agents), LessWrong | **Who pays for harm?** Bonds, a shared fund and rewards for reporting. An early proposal | How to trace harm, or correct information before it spreads |

**What this adds is an illustration, not a new idea.** It shows one recorded failure and how acknowledgement and incomplete lineage interact. Similar ideas exist in software supply chains and product recalls ([ACDP.md](ACDP.md) lists them), and I have not searched that field properly. Signing, versioning and lineage should come from ACDP.

JPMorgan's framework would sit before this one (who may act). The bonds would sit after it (who pays), and would need a record of this kind.

## Decisions

| Decision | Reason | Cost |
|---|---|---|
| Notices go one step at a time | The source never learns the chain, nor the chain the source | One silent organization breaks it. The issuer sees only "received" |
| Dependencies attach to claims, not whole deliverables | In our records one delivery held a good and a bad number | Agents must name what they use |
| Hold, never rewrite | The owner is accountable for its own work | Someone must act before work resumes |
| Undeclared inputs also cause a hold | Declarations can be incomplete | Some false alarms |
| Work on a changed input is refused, not recorded and held | No new work goes out on an input known to be stale | The agent must read the input again, even if the change does not matter to it |
| An open task on an old value delays "resolved" | Work in progress counts | An agent must close tasks it abandons |
| Admitted missing inputs keep the report at "received" | The gateway cannot rule the input out | Such work blocks "contained" until it is withdrawn |
| After a doubtful journal write, the gateway stops | Only the disk can say what was saved | It must be restarted |
| Each notice gives the full state of every changed claim | Two recipients of one revision hold the same state, whatever was lost or reordered | A hold notice repeats the old value, marked on hold |
| State is rebuilt from one journal | A restart returns to the last saved line | Restart slows as the journal grows |
| Our own signature code | The repository allows only the standard library | **Not safe for production** |
| Messages are mapped to A2A objects ([a2a.py](a2a.py)) | To see whether the two fit | Not tested against a real A2A system |

## Limits

- **It cannot detect a wrong claim.** Someone has to notice first.
- **It cannot undo.** In the recorded case A3 had already lost its stake. A hold protects only what has not yet been done.
- **A dishonest organization can defeat it** by falsely reporting "contained" or by reading inputs outside its gateway. A silent one stalls it.
- **It sees only recorded use.** An agent that reads a value in one task and uses it in another without saying so leaves no link. Neither does closing a task and using the value anyway.
- **A late notice leaves a gap.** Until the notice arrives, a recipient sees the old value as active. A gateway that knows of a change does not send the old version until the recipient has the notice, but it cannot call back one already sent.
- **Reports are not updated afterwards.** "Resolved" describes the moment it was sent, for that notice.
- **The disclosure guard matches exact terms.** Rewording gets past it, and a very short marked name can block harmless text.
- **Timing leaks.** A delay before "contained" suggests that others are downstream, and a hold suggests that a source changed.
- **The journal is not tested against power loss,** only against a killed process and a failed write.
- **If work depends on itself in a circle,** the hold is applied but never reported as contained.
- **Public posts are not covered.** Every delivery has named recipients. Our ten-agent economy spread a rule by broadcast.
- **Keys are exchanged beforehand and never change.** There are no mandates, expiry, payment or legal terms.

## Files

| File | Role |
|---|---|
| [node.py](node.py) | The gateway: commitments, dependencies, holds, notices, privacy |
| [envelope.py](envelope.py), [ed25519.py](ed25519.py) | Signed messages |
| [PROPOSAL.md](PROPOSAL.md), [ACDP.md](ACDP.md) | A possible addition to ACDP with the open questions, and the comparison |
| [REVIEW.md](REVIEW.md), [test_regressions.py](test_regressions.py) | What the independent review found, and the tests for it |
| [process.py](process.py), [demo.py](demo.py) | One agent as a process, and the demonstration |
| [recorded.json](recorded.json), [extract.py](extract.py) | Verbatim excerpts, and the check against the private logs |
| [ACCEPTANCE.md](ACCEPTANCE.md), [test_recall.py](test_recall.py) | Criteria written before the code, and their tests |
| [AUDIT.md](AUDIT.md) | The research behind it |

The gateway imports nothing from the simulator. From earlier work it takes the recorded behavior and two patterns: an append-only chained log, and checking a claim against its source record.
