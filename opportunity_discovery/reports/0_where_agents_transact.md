# 0. Where agents of different organizations already transact

An extra report, written by the coordinator rather than by one of the five track researchers. It asks two questions that affect every direction: how much real activity between organizations is there to build for, and is testing agents itself an opening?

Evidence labels are defined in [METHOD.md](../METHOD.md). Numbers in square brackets refer to the source list.

## Bottom line

Agents of different companies do transact with each other, but the volumes that can be checked are tiny, and a person usually approves the commitment. Demand that depends on open markets of autonomous agents is therefore mostly projected. Demand inside one organization, or between a company and a vendor it already has a contract with, is much easier to find. The clearest live setting is advertising, where the companies involved are writing the missing rules in public. Generic testing and simulation of agents is already a funded, crowded market, so our harness is not an opening by itself.

## What can be measured today

| Setting | What is known | Human in the loop? | Label |
|---|---|---|---|
| Production agents in general | In a survey of 306 practitioners, 92.5% of deployed agents serve people and about 8% serve other software. 68% run at most 10 steps before a person steps in. Reliability is the main challenge [1] | Usually | Reported |
| Buying ads with the Ad Context Protocol (AdCP) | The most visible company, Apostra, managed $1.2 million over three months [2]. One brand's $1 million test seems to account for most of it [3]. The technology chief of Adform, which would have to support both competing protocols, agreed in September 2026 that very little money runs through either [4] | Yes, in the live deals described | Observed, small |
| Personal agents phoning businesses | About 3,800 of 29 million calls from September to December 2026, or 1.3 in 10,000. Growing 158% in 11 months [5] (*vendor*) | The business side is still mostly human | Observed, small |
| Agent2Agent protocol (A2A) in production | One team's first-hand account: useful, but it carries neither who is asking nor where data came from. The team worked around both because it owns both ends [6]. The Linux Foundation lists over 150 supporting organizations and gives no traffic figure [7] | Not stated | Observed for one team |
| Supplier negotiation | Walmart lets software agree replenishment terms on frequently bought, low-margin items without human approval [8]. The other side is a human supplier | No, inside limits | Reported |
| Freight calls | One vendor counts 3.49 million agent calls on 1.2 million loads in a year [9] (*vendor*). They are mostly status checks to drivers and carriers. I found no reported dispute over a rate agreed by an agent | People handle exceptions | Reported |
| Hospitals against insurers over claims | Both sides automate. Initial denials rose from 11.41% to 11.65% of claims [10]. Fighting denials cost providers over $25 billion in 2023 [10] | Varies. Not established here | Observed, large |
| Employee marketplace run by agents | 186 deals worth just over $4,000 among 69 colleagues. People with the weaker model got worse deals and did not notice [11] | No | Demonstrated |

The largest real conflict between two organizations' software, hospital claims, is not run on any agent protocol. It runs through existing claims systems and appeals, not through anything built for agents. It is a warning against assuming that a new kind of participant needs new infrastructure.

## What this does to the five directions

- **Demand that exists now** sits where one company's own agents spend its money, use its credentials or depend on a vendor it already pays.
- **Demand that is projected** sits where strangers' agents contract with each other. Reputation, open-market dispute resolution and settlement between unknown parties belong here.
- An opportunity in the second group should score low on current demand, however good the technical argument is.

## The best real setting: advertising

AdCP launched in October 2025 and reached version 3.3 on December 3, 2026 [12]. It is worth attention because it is specific. Agents of a buyer and a seller commit a budget, delivery happens over weeks, and both sides count it separately.

**What is already handled.** The published documents name who has the authoritative count, set a tolerance and a deadline for final numbers [13], and define signed approvals that bind the exact action and a maximum amount [14]. They keep the seller's statement and the buyer's measurement as separate records, can mark an action as disputed, and say that a buyer's own copy of a seller's statement is not independent evidence [14]. That is the distinction our own studies kept running into, and someone else has already written it into a specification.

**What is not handled.** When the two counts differ by more than the tolerance, both are kept, but neither side has a message for raising the dispute, proposing a correction or accepting one. The commercial outcome is explicitly outside the protocol [14]. The proposal to add those steps was cut from version 3.2 for size and sent back to the backlog in September 2026. The maintainer wrote that the gap is real, that it has no owner, implementation or adopter, and that the next step is to find one buyer and seller to define the smallest useful dispute [15].

**Why I do not count it as observed demand.** The gap was found by imagining a hostile reviewer before release, not by a real dispute [16]. I found no public case of an agent-run buy where the parties could not settle. By the rule fixed in METHOD.md, a missing feature is not an observed failure.

**A permission bug that did happen.** The protocol's reference governance agent stored a delegate's restricted authority but never read it, so a delegate limited to running existing buys could commit new money. An outside implementer reported it in November 2026 and it was fixed [17]. This is an ordinary missing check, not evidence that new infrastructure is needed.

**Other reasons for caution.** The specification changes quickly, one maintainer writes most of the issues, a rival standard from the industry body covers similar ground, and contracts and outside measurement firms already decide disputes.

## Is testing agents an opening?

Not in general form.

| Who | What they sell or publish | Date |
|---|---|---|
| Patronus AI | Simulated environments for stress-testing agents. $50 million round [18] | June 2026 |
| Plurai | Simulated companies for testing agents before launch. $13 million round. The same article puts funding for agent evaluation and monitoring at $272 million through September 2026 [19] | November 2026 |
| MAS-FIRE | Fault injection for multi-agent systems, 15 fault types [20] | February 2026 |
| AgentChaos | Open-source fault injection package, 65 faults [21] | 2026 |

**Judgment.** What our work adds is narrower: forking one recorded economy at one event and replaying both branches, so that a difference can be traced to that event. It is a method for answering a question. It becomes an advantage only where a specific buyer needs that question answered.

## Limits

- The Adweek article is behind a paywall. Its headline and summary line were readable, and [3] reports the same figure.
- The two *vendor* rows come from companies that sell to this market. Both are used for how small or routine the activity is, not for how serious a problem is.
- I found no survey that measures traffic between agents of different companies. Searches covered A2A adoption, agent-to-agent calls, freight rate disputes, insurer and provider agents, and agent-run ad buys.
- Several companies said to simulate agent markets appeared only in search summaries, so they are not listed.

## Sources

1. [Measuring Agents in Production, arXiv 2512.04123v3](https://arxiv.org/html/2512.04123v3). Primary.
2. [Adweek on Apostra](https://www.adweek.com/programmatic/apostra-wants-to-be-the-agentic-ad-layer-does-the-industry-need-one/), September 2026. Secondary, summary line only.
3. [PPC Land on Apostra](https://ppc.land/scope3-becomes-apostra-a-40-person-bet-on-ai-agents-that-trade-ads/), September 2026. Secondary.
4. [PPC Land on the Adform interview](https://ppc.land/neither-of-ad-techs-two-ai-agent-protocols-runs-at-scale-adform-cto-says/), September 2026. Secondary report of a recorded interview.
5. [Invoca call study](https://www.cmswire.com/the-wire/ai-agent-calls-to-businesses-jump-158-as-bots-shop-for-consumers-invoca-finds/), December 16, 2026. Primary, *vendor*.
6. [What we learned putting A2A into production](https://aaif.io/blog/what-we-learned-putting-a2a-into-production), August 26, 2026. Primary.
7. [Linux Foundation on A2A](https://www.linuxfoundation.org/press/a2a-protocol-surpasses-150-organizations-lands-in-major-cloud-platforms-and-sees-enterprise-production-use-in-first-year), April 9, 2026. Primary, promoter.
8. [MIT Center for Transportation and Logistics](https://ctl.mit.edu/news/how-ai-reshaping-supplier-negotiations). Secondary.
9. [Transport Topics on voice agents](https://www.ttnews.com/articles/ai-takes-call-2026), 2026. Secondary, *vendor* figure.
10. [Healthcare Financial Management Association](https://www.hfma.org/revenue-cycle/denials-management/battle-of-the-bots-intensifies-over-denials/), January 30, 2026. Secondary, citing Kodiak Solutions and Premier.
11. [Project Deal](https://www.anthropic.com/features/project-deal), April 2026. Primary.
12. [PPC Land on AdCP 3.3](https://ppc.land/adcp-3-3-lets-ai-agents-buy-tv-spots-and-print-alongside-programmatic/), December 5, 2026. Secondary.
13. [AdCP billing authority](https://docs.adcontextprotocol.org/docs/media-buy/advanced-topics/billing-authority). Primary.
14. [AdCP campaign governance](https://docs.adcontextprotocol.org/docs/governance/campaign/specification). Primary.
15. [adcontextprotocol/adcp issue 4734](https://github.com/adcontextprotocol/adcp/issues/4734), opened May 18, 2026. Primary.
16. [adcontextprotocol/adcp issue 2391](https://github.com/adcontextprotocol/adcp/issues/2391) and [issue 2405](https://github.com/adcontextprotocol/adcp/issues/2405), April 19, 2026. Primary.
17. [adcontextprotocol/adcp issue 9075](https://github.com/adcontextprotocol/adcp/issues/9075), November 17, 2026. Primary.
18. [SiliconANGLE on Patronus AI](https://siliconangle.com/2026/06/25/patronus-ai-grabs-50m-funding-stress-test-ai-agents-simulated-environments/), June 25, 2026. Secondary.
19. [Dealroom on Plurai](https://dealroom.co/news/172033-plurai-raises-13m-seed-to-stress-test-ai-agents-before-launch/), November 12, 2026. Secondary.
20. [MAS-FIRE, arXiv 2602.19843](https://arxiv.org/abs/2602.19843), February 2026. Primary.
21. [AgentChaos SDK](https://pypi.org/project/agentchaos-sdk/). Primary.
