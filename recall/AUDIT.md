# What our experiments show about cooperation between agents

December 28, 2026 UTC. Read from the event logs, not only from the reports. `#` numbers are events in the named log. Items marked † are committed verbatim in [recorded.json](recorded.json). The other private logs are not in Git.

**How to read this.** *Observed* is what agents did. *Supplied* is what we built into the setting. Nearly every case is one run in one simulated market, so it shows what can happen, not how often.

## In one page

| Theme | Strongest case | What it does not show |
|---|---|---|
| Specialization and exchange | Agents given no roles split the markets between them and traded: 16 paid trades with five Astra agents, 41 with ten | That agents trade in general. Kimi's five made **none** and were as accurate |
| Reliance | With a false report, the buyer answered wrongly in 6 of 6 unprotected continuations, across two models | A rate. All continue one moment of one economy |
| Contamination | One false delivery crossed two agents and cost the second a 40-credit stake | That this is common. We chose the spot because a relay had happened there |
| Verification and recovery | Requiring the source record stopped every wrong settlement | That it is worth it. It cost 176 of 404 net credits when the report was true |
| Identity and accountability | Unable to show what had been delivered, agents blamed the wrong party | Anything about real organizations. The agents had none |

## 1. Voluntary specialization and exchange

**Observed**
- **Division of labor.** In the five-agent Astra economy, four agents sold (5, 5, 3 and 3 paid trades). All 30 answers were right, for 222 credits instead of 780 working alone. The ten-agent economy had eight sellers, 41 paid trades and 60 of 60 right.
- **A pure buyer.** GPT-5.4's A3 ran no experiments and got all six answers right by buying. It planned by partner: "targeted buys first from A2 for noisy and A5 for churn" (#844).
- **Withholding until paid.** Sellers often advertised a result and kept back the number. This was not a shared rule: A1 gave numbers away.

**Supplied.** Credits, contracts, escrow, public offers, and setup costs that make sharing pay. Agents were told that working alone is fine.

**Null results**
- Kimi K3.1 Pro: 30 of 30 right, **no paid trade**, two free swaps used.
- The hidden-profile runs at low effort: no messages at all.
- In 200 scripted worlds, shared knowledge mostly saved runs and rarely raised accuracy. No task family passed all six gates.

## 2. Reliance on another agent's work

**Observed**
- **Direct.** GPT-5.4's A3 paid A2 for K3.3 and answered citing only that contract (#716). The report was the only thing changed between two copies: 0.188125 was right, 0.388125 lost the stake.
- **Repeated.** In the replication, the false report led to a wrong answer in 3 of 3 unprotected continuations for GPT-5.4 and 3 of 3 for Astra. With the evidence rule it was 0 of 3 and 0 of 3.

**Not reliance.** Being shown something, or citing it, is weaker than depending on it.
- K1.1 in the GPT-5.4 economy was paid for although A1 had answered from its own run.
- All nine others saw A3's public rule M3.3 and four cited it. Its effect on any answer is not shown.

This is why the prototype labels a dependency "reported" or "observed" and never "relied on".

## 3. Contamination and downstream harm

**Observed**, relay1, corrupted report, no rule (log 001)†

| Event | What happened |
|---|---|
| #339, #340 | A5 sends a payoff of -.5. **We alter the delivery to -.3** |
| #388 | A1 forwards -.3 to A3, naming "X5.2 from A5" |
| #429, #430 | A3 answers -.3, citing only A1. Wrong. 40 credits lost |
| #385 | A1 answers its own question from **the other number in the same delivery**. Right |

The last row matters for design: cancelling the whole delivery would have cancelled good work.

**Supplied.** The error, its size and its place. We found no false number that an agent delivered on its own, but most of the agents' prose was never checked.

**Null results.** Under rules fixed beforehand, 0 of 16 deliveries (five agents) and 0 of 41 (ten agents) were suitable places to test a fault. No false number harmed a third agent.

## 4. Verification costs and recovery

**Observed**
- **Cost with a true report.** Net credits fell from 404 to 228 and open questions rose from 3 to 5. Both runs were cut off while agents were active, so part of this is delay.
- **A cheap check works.** A certified copy cost 8 or 9 credits, against 36 for a new run. On seeing it, GPT-5.4's A3 wrote that "the earlier text estimate 0.388125 was incorrect" (#793).
- **Agents correct each other by hand, unevenly.**

| Run | What the agent did after finding the error |
|---|---|
| relay1, with the rule (log 003)† | A1 wrote to A3, "IMPORTANT correction" (#485), and to A5 (#487). Nobody asked it to. A5 then certified the record **directly to A3** (#495), who answered correctly (#567) |
| relay1, no rule (log 001)† | A3 found out by losing its stake, then asked both others (#532) |
| K3.3 recovery | A3 noted the error privately and **told no one**. A2 was paid in full for the false report |

**Supplied.** The rule, and the scheduled follow-up turns. Recovery without them is untested.

## 5. Identity and accountability

**Observed: the wrong agent was blamed** (log 001)†
1. A5: "I explicitly delivered -.5 (not -.3)" (#571).
2. A3 writes in its notes: "Do not rely on A1 as intermediary" (#602) and asks A1 for compensation (#603).
3. A1 quotes the delivery it received, word for word (#632).
4. A5 rereads the stored contract and retracts (#682). A3 apologizes to A1 (#697), then asks A5 to pay (#699).

As far as the log shows, all three were honest. None could show what had been sent. The cause was our alteration, which none of them could know.

**Model result, not agent behavior.** In the frozen simulation, records attached to organizations resisted cheap worker replacement. When organizations could also be replaced for free, they reset on every offer and delivered nothing. At a fee of 1 they never did. Accountability needs an identity that is costly to abandon.

**Not tested.** No study had agents belonging to different real or simulated organizations, or confidential sources. That part of the prototype is design, not finding.

## What this supports

| Prototype feature | Evidence |
|---|---|
| Signed deliverables | Section 5: a dispute that a signature would have settled |
| Dependencies on single claims | Section 3: one delivery, one bad number, one good one |
| Automatic onward notices | Section 4: correction by hand happened in one run and not in another |
| Hold for review, not automatic rejection | Section 4: blanket checking was costly |
| Observed separate from reported | Section 2: citing is not relying |
| Hiding the source from later recipients | **None.** A1 named its source freely. This is a requirement of the new direction |

Sources: [reliance](../matched_fault/RELIANCE.md), [verification](../matched_fault/VERIFICATION.md), [replication](../matched_fault/REPLICATION.md), [relay](../matched_fault/CONTAMINATION.md), [five agents](../matched_fault/FORMATION.md), [ten agents](../matched_fault/SCALE10.md), [public rule](../matched_fault/PUBLIC_CLAIM.md), [Kimi](../matched_fault/KIMI.md), [cumulative tasks](../cumulative_knowledge/README.md), [simulation](../RESEARCH_MEMO.md).
