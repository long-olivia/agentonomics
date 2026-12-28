# A possible addition to ACDP: containment acknowledgement

December 28, 2026. **A sketch for discussion. Nothing here is implemented as an ACDP integration, and nobody outside has confirmed the need.** Background is in [ACDP.md](ACDP.md).

## The problem

North Lab sells a number to Harbor. Harbor uses it in work for Quay, and may not say where it came from. North Lab then corrects the number.

- **Quay** cannot watch North Lab for changes, because it does not know North Lab is involved.
- **North Lab** cannot tell whether anyone stopped using the number.
- **Harbor** can tell both of them, but ACDP does not define how, or what it means if Harbor says nothing.

## The addition

Two signed statements and one rule. Both statements could be ordinary ACDP records today, without changing ACDP.

**1. Lineage statement**, inside the work

| Value | Meaning |
|---|---|
| `complete` | Every input I know of is listed |
| `incomplete` | At least one input is not listed. **I will update this work if that input is corrected or withdrawn** |
| `unknown` | I do not know |

**2. Response statement**, sent to the direct supplier about one specific change

| Value | Meaning, for me and everyone I supplied |
|---|---|
| `not affected` | We looked, and nothing of ours used it |
| `on hold` | All affected work we know of is on hold or already settled |
| `resolved` | All affected work we know of has been settled |
| `cannot tell` | Something is missing: my own lineage, or an answer from someone I supplied |

It says that a `cannot tell` exists somewhere below, but not where, and does not name or count anyone.

**3. The rule.** Nobody may answer `not affected`, `on hold` or `resolved` if their own relevant lineage, or any answer they rely on, is incomplete. They must answer `cannot tell`. A missing answer is never treated as a good one.

## What Recall shows of this today

| Part | In the prototype |
|---|---|
| Lineage statement | Partly: `complete` or `partial`, plus a flag when the gateway saw an undeclared input |
| Relaying corrections for a hidden input | Yes, automatically, for recorded inputs |
| Response statement | Partly: received, contained, resolved |
| `not affected` and `cannot tell` | **No.** "Not affected" is reported as resolved. "Cannot tell" is reported as received |
| The rule | Yes, for gaps the organization admits. A supplier's gap is shown to recipients but does not limit their reports |
| Any of it over ACDP | **No** |

## Trust assumptions

| Assumed | If it fails |
|---|---|
| Each organization reports honestly | A signature shows who made a false statement. It does not prevent or detect it |
| Agents read inputs through something that keeps a record | Unrecorded use is invisible, and the report is wrong without anyone lying |
| Everyone in the chain takes part | The answer stays at "no reply" or `cannot tell` |
| Each organization can already verify its direct partners' identity | Nothing here works |
| Whoever stores the records may read them | ACDP registry operators can. Records are also permanent |

**It never proves containment.** It gives a supplier a signed statement that someone can later be held to.

## When it would add something beyond ACDP alone

| Situation | ACDP alone | With this |
|---|---|---|
| Sources can be named, and only recipients need to know | **Enough.** They watch the source directly | Nothing |
| Sources can be named, and the supplier needs to know who acted | No reply defined | The response statement |
| A source cannot be named, and the organization in the middle is diligent | **Mostly enough.** It retracts or replaces its own work | A visible sign that something is hidden, and a reply |
| A source cannot be named, and someone must later show what they did | No record of it | **Most value:** signed statements at each step |
| An organization is dishonest, or does not take part | No help | No help |

So it matters only when **all three** hold: work crosses at least two organizations, a source cannot be named, and someone upstream needs to know that a correction was acted on.

## Questions for practitioners

*Who:* people who pass on work built on others' data or analysis, such as research and data vendors, auditors, consultants, and teams that run agents across companies.

| Question | Why it matters |
|---|---|
| **1. Tell me about the last time something you relied on was corrected.** How did you find out, how long did it take, and what did it cost? | If nobody has a story, stop |
| 2. Have you ever been unable to tell a customer where an input came from? Was it contract, competition or privacy? | Without this, ACDP alone is better |
| 3. In that case, could you have named the source to a neutral registry? | If yes, a registry could pass on the notice, and this is not needed |
| 4. After you send a correction, does anyone need to know that customers acted on it? Who: a client, regulator, insurer or auditor? | Finds who would want the acknowledgement |
| 5. Would your lawyers let you sign "on hold" or "resolved"? What about "cannot tell"? | A statement nobody will sign is useless |
| 6. What would you do differently on receiving "cannot tell"? | If nothing, the rule has no value |
| 7. Who would pay for this: the supplier, the recipient or whoever carries the risk? What do they pay for now? | Finds out whether there is a buyer |
| 8. How often does work made by agents pass through two or more companies today? | May be too early |

## Questions for ACDP's authors

1. Who uses ACDP outside your company, and does any live registry offer the change feed (0018)?
2. Does Seam, or anything else you are building, already record reliance or confirm that a retraction was acted on?
3. 0022 §11 leaves out reliance records and pushing recalls. Is that because they belong elsewhere, or because nobody asked?
4. Would you want this as attestations (0009 §2.3), as a custom record type, or not at all?
5. Does `derived_from: []` mean "no inputs" or "none disclosed"? Would you accept a signed way to tell them apart?
6. Have you considered letting a producer list an input without revealing its registry?
7. Acknowledgements would be permanent and readable by registry operators. Is that acceptable to your users?
8. How do you accept proposals from outside, and would you want a second implementation first?

## When to stop

- Practitioners have no example of a correction that failed to arrive because a source was hidden.
- They have examples, but nobody upstream needs an answer.
- ACDP's authors already have it, in Seam or elsewhere.
- Replaying our recorded case with ACDP alone gives the same outcome.
