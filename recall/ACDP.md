# Should Recall extend ACDP?

December 28, 2026. Compared with the [ACDP specification](https://github.com/agentcontextdistributionprotocol/agentcontextdistributionprotocol) at commit `1cee166`. Numbers such as 0018 §6 mean RFC-ACDP-0018, section 6. Written before Recall was changed that day; the notes in *italics* say what has changed since.

## Answer

**Yes. Recall should not be its own protocol.** ACDP already specifies most of it, and in more depth: signed work, lineage, versions, retraction, a feed of changes and optional alerts.

What remains is narrow. It matters only when organizations **cannot reveal their sources to each other**:

> When a hidden input is corrected, a recipient learns that its input is affected, and the supplier learns whether its customers have dealt with it. Neither learns who else is in the chain, and nobody reports "all clear" when they cannot know.

ACDP has no format for the acknowledgement, or for saying that lineage is incomplete. [PROPOSAL.md](PROPOSAL.md) describes both.

**The need is unconfirmed.** I would confirm it with a real organization before building anything.

## Correction to what I said before

I wrote that ACDP leaves holders to check for changes themselves, and that it lacks four things Recall has. That was wrong. I had missed 0018, which is titled "Retraction Recall".

| Recall's claimed difference | After reading ACDP |
|---|---|
| Corrections are pushed | **Mostly gone.** ACDP has a verifiable feed and optional webhook alerts |
| Observed use is separate from reported use | **Weak.** ACDP's agent hooks already record inputs automatically. They do not label which were observed |
| Sources are hidden | **Partly stands.** ACDP can hide content, but a listed dependency still shows |
| Confirmation that work is on hold | **Stands.** ACDP has nothing equivalent |

The name also collides: ACDP has a consumer profile called `acdp-consumer-recall`.

*Recall's README and handoff now say this.*

## Mechanisms compared

### Exact or near overlap: use ACDP's

| Mechanism | ACDP | Recall |
|---|---|---|
| Signed, unchangeable work | Canonical JSON, SHA-256, Ed25519, decentralized identifiers (0001 §5) | Same idea, with demonstration-only signature code |
| Correction | New version that supersedes the old (0003 §3) | `corrected` |
| Withdrawal and reinstatement | Signed `retracted` and `republished` events (0013) | `withdrawn`, `reaffirmed` |
| Notice of change | Ordered feed, 30-day minimum retention, recovery rules (0018 §5, §7) | Repeated, cumulative notices |
| Alert | Optional webhook that carries no content (0018 §8) | The notice itself |
| Private evidence | Salted hashes (0019, 0022) | Salted digests |
| Refusals that reveal nothing | The same "not found" for missing and forbidden (0002 §7) | The same "unavailable" for both |
| Following a chain | Offline verification of a whole chain, now or as of a past date (0017) | None. **ACDP is stronger** |
| Dishonest record keeper | Receipts, public log, outside witnesses (0010, 0012, 0015) | None. **ACDP is stronger** |
| A2A | Published binding (0022) | Untested mapping |

### Genuine gaps in ACDP

| Gap | Evidence | Can it be done today with ordinary ACDP records? |
|---|---|---|
| **No acknowledgement from the recipient** that it received, held or resolved a change | None in 0018. A webhook's success shows delivery only. 0022 §11 rules out reliance records and pushing recalls through A2A. None in the seven code repositories searched | Yes, as a custom record type. No agreed meaning exists |
| **No signed statement that lineage is incomplete** | `derived_from: []` is the same for "no inputs" and "not saying" (0002 §3.5) | Yes, in the open `metadata` field. Same caveat |
| **No duty to pass on a hidden source's correction** | Consumers are told to watch what they depend on (0018 §6), which needs the source's identifier | Yes, voluntarily (see below) |
| **No status for one claim** | Retraction covers the whole record (0013 §12) | Yes: publish one record per claim |
| **No dispute from a customer** | Reserved, not specified (0009 §2.3) | Partly, by publishing a record that describes the issue (0003 §3.3) |

**Every gap can be filled without changing ACDP.** So Recall would be a convention on top, not a protocol.

### Unverified assumptions

| Assumption | Status |
|---|---|
| Organizations need to hide sources from each other **and** still pass on corrections | **No evidence.** In our own runs, A1 named its source freely |
| Suppliers would value, and customers would send, acknowledgements | Untested |
| ACDP's owners do not already have this elsewhere | **Cannot check.** They mention a related product, Seam, whose repository is not public |
| ACDP will last and be adopted | Uncertain. One main author, 0–1 stars per repository, one registry implementation. I found no outside users, but did not search thoroughly |
| ACDP's code does what its documents say | Partly read, not run |

## The four areas in detail

### 1. Confidential dependencies

ACDP hides a record's **content** well. It does not hide a **dependency**. `derived_from` is signed into the work and holds full identifiers of the form `acdp://<registry host>/<id>`. Any reader sees that a source exists and where it is registered, even if opening it returns "not found". If a company runs its own registry, that names the company.

The only way to hide the source is to leave it out. That causes the other three problems:

- **Lineage** now looks complete when it is not.
- **Corrections:** a recipient outside the source's audience never sees its retraction (0018 §5.5).
- **Search:** private derived work does not appear even to the source's own producer (0005 §2.5.5).

Two further limits: automatic lookup across registries covers public records only (0006 §4.4), and the registry operator can read everything.

Recall never sends the source's name. But its messages are not encrypted, its word filter catches exact terms only, and timing can still give a link away.

### 2. Correction propagation

| Situation | Better today |
|---|---|
| Sources are visible | **ACDP.** Recipients watch the original source directly, so no one in between can block a correction |
| Sources are hidden | **Neither clearly.** Both depend on the organization in the middle |

**The strongest argument against Recall:** ACDP can already handle the hidden case. The middle organization watches its private source, then retracts or replaces its own work. Its customer watches only the middle organization. A temporary hold can be approximated by retracting and later republishing.

What that lacks is a promise to do it, a sign that something is hidden, and any word back.

### 3. Containment acknowledgement

This is the clearest gap. In ACDP, a supplier can know that an alert was delivered, never that anyone stopped using the work.

Limits that apply to any design, including ours:

- It is a **self-report**. A signature proves who said it, not that it is true.
- One silent organization stalls the report for everyone above it.
- As an ACDP record it would be **permanent** and readable by the registry operator.
- The supplier needs access to a registry its customer uses.

### 4. Incomplete lineage

ACDP deals carefully with *known* missing pieces. A verifier must say when it stopped early (0006 §4), and an exported bundle can mark a record as withheld (0017 §4). Both cover only inputs **already named** in `derived_from`.

If an input was never named, nothing shows. ACDP's own tools can cause this: the A2A steps drop inputs they cannot verify (0022 §7), publishing does not check that listed inputs exist, and the agent hooks ignore inputs that have no ACDP identifier.

Recall does send a gap marker, but only for gaps it knows about.

## A flaw this exposed in Recall

I ran four cases, offline. A5 corrects a number that A1 has already passed on to A3.

| What A1 did with A5's number | A1's work | What A5 was told | *Now* |
|---|---|---|---|
| Declared it | On hold | Contained | *Contained* |
| Opened it, did not declare it | On hold | Contained | *Contained* |
| Never opened it here, but admits its lineage is partial | Still active | **Resolved** | ***Received*** |
| Used it with no record at all | Still active | **Resolved** | ***Still resolved*** |

No message format can detect the last case. The third was a mistake: Recall knew that A1's lineage was incomplete and still gave the all-clear. An acknowledgement and a lineage gap are only useful **together**.

*The third case is fixed. Recall still has one word for "fixed" and "nothing recorded as affected", and no separate word for "cannot tell".*

## Smallest defensible contribution

A short optional profile on top of ACDP: two signed statements and one rule. No new signatures, transport, registry or identity. [PROPOSAL.md](PROPOSAL.md) has the details.

**Leave out:** claim-level status, observed versus reported use, the word filter, the journal and Recall's message formats. They may be useful software, but they are not a contribution to a standard.

## Why this might not be different enough

1. **It is small.** ACDP's authors could add it in one document. They have already reserved a place for third-party statements (0009 §2.3).
2. **The ideas are old.** Software supply chains already declare [incomplete dependency lists](https://cyclonedx.org/use-cases/compositions-dependencies) and use statuses such as ["not affected" and "under investigation"](https://github.com/openvex/spec). US product recalls already include [checks that customers were notified and acted](https://www.ecfr.gov/current/title-21/chapter-I/subchapter-A/part-7/subpart-C/section-7.42). I did not search that field properly, so I make no claim that the combination is new.
3. **It may not be needed.** If sources can be named, ACDP alone is better.
4. **It rests on honesty.** Contracts or audits may do more than a message format.
5. **`Cannot tell` may be the usual answer,** which would be truthful but of little use.
6. **Our experiments do not support it.** They show errors spreading and blame misplaced. They do not test confidentiality or separate organizations.

## Recommendation

1. **Treat Recall as a demonstration of a gap,** not a protocol, and rename it.
2. **Do not build the profile yet.** First ask the questions in [PROPOSAL.md](PROPOSAL.md).
3. **If the need is real,** replay the recorded case with ACDP alone, using the workaround in area 2. If the statements and the rule add nothing, stop.
4. **If they do add something,** take them to ACDP's authors rather than publishing a rival.
5. **If the need is not real,** keep Recall as an illustration of the research and do not develop it further.

Depending on ACDP is itself a risk, because it is young and has one main author. The two statements and the rule should be written so that they could also be carried by A2A or something else.

## What was read

- **Specification:** all 22 RFCs, most of them in full. Appendices, some of the core RFC's profile text and the test fixtures were read only in part. Supporting documents and registries: the relevant ones.
- **Code:** the parts that handle inputs, changes, alerts, lineage and publishing, plus keyword searches across seven code repositories. The playground and web console were only searched. **Not a line-by-line read, and none of it was run.** Two repositories (`acdp-ci`, `.github`) were not opened.
- "None found" for acknowledgements and incomplete lineage rests on that reading and those searches.
