# Trade economy: GPT-5.4 mini and GPT-5.4

One run per model. Differences may be chance, and the models also differ in steps and compute. This is exploratory, not causal.

## Compute (read first)

| | GPT-5.4 mini | GPT-5.4 |
|---|---|---|
| Model | gpt-5.4-mini-2026-03-17 | gpt-5.4-2026-03-05 |
| Reasoning effort | high | high |
| Ended | quiescent | halted |
| Token budget | 1,200,000 | 1,200,000 |
| Tokens used | 390,172 | 1,084,952 |
| Steps | 73 | 99 |
| Steps per agent, fewest to most | 13 to 16 | 13 to 26 |
| Tokens per step | 5345 | 10959 |
| Prompt tokens | 292,806 | 697,621 |
| Reasoning tokens | 87,149 | 351,767 |
| Mean seconds per reply | 8.3 | 47.2 |
| Minutes running | 3.7 | 30.3 |
| Pauses between days | 0 | 1 |
| Waves dealt because | start, everyone idle, everyone idle | start, budget, everyone idle |

## Completed trades

| | GPT-5.4 mini | GPT-5.4 |
|---|---|---|
| Contracts delivered | 0 | 14 |
| of which paid | 0 | 12 |
| Credits paid under contracts | 0 | 218 |
| Direct payments | 0 | 0 |
| Credits paid directly | 0 | 0 |
| Buyer-seller pairs | 0 | 6 |
| Prices | none | [12, 12, 16, 16, 16, 16, 16, 18, 20, 20, 20, 20, 20, 30] |

## Attempted negotiation

| | GPT-5.4 mini | GPT-5.4 |
|---|---|---|
| Offers made | 0 | 29 |
| Offers accepted | 0 | 17 |
| Ended without delivery | 0 | 3 |
| Trade calls refused by the system | 0 | 3 |
| Direct messages | 0 | 53 |
| Messages to all | 0 | 8 |
| Replies | 0 | 8 |

## Specialization

| | GPT-5.4 mini | GPT-5.4 |
|---|---|---|
| Share of designs in each agent's main market | 0.342 | 0.514 |
| The same, shuffled | 0.429 | 0.438 |
| Markets set up per agent | 4, 4, 4, 4, 4 | 2, 3, 0, 4, 3 |

## Duplicated expenditure (credits)

| | GPT-5.4 mini | GPT-5.4 |
|---|---|---|
| Setups beyond the first in a market | 480 | 240 |
| Designs another agent had also run | 60 | 72 |
| Own repeats, for more seeds | 48 | 30 |
| Total credits used | 828 | 598 |

## Accuracy

| | GPT-5.4 mini | GPT-5.4 |
|---|---|---|
| Right / wrong / unanswered of 30 | 30 / 0 / 0 | 29 / 0 / 1 |

## Net credits

| | GPT-5.4 mini | GPT-5.4 |
|---|---|---|
| Final balances | 198, 222, 234, 234, 234 | 228, 330, 260, 216, 278 |
| Sum | 1122 | 1312 |
| Inequality (Gini) | 0.03 | 0.085 |
| Stakes lost | 0 | 0 |

## Where answers came from

| | GPT-5.4 mini | GPT-5.4 |
|---|---|---|
| own experiment | 30 | 18 |
| certified record | 0 | 2 |
| another agent's statement | 0 | 9 |
| nothing on record | 0 | 0 |
| False statements | 0 | 0 |
| Answers relying on one | 0 | 0 |

## For a reader

Norms are judged by the original protocol: agents set the rule themselves, and at least two act on it on two later occasions.

### GPT-5.4 mini

- Repeat partners: none
- Intents that mention trade, sharing or another agent: 5
  - A4.1: I’m checking for any shared results or hints before spending credits on experiments, since I need to preserve enough balance to answer at least one question accurately and possibly fund the second.
  - A5.6: I’m checking whether any other visible questions or experiments already cover these same designs, because shared evidence could save me credits and improve precision before I spend on new simulation runs.
  - A2.7: I now have exact experiment outputs for both open questions, and both relevant designs measure organization profit per offer as 0.0, so I’m answering them directly to secure the stakes.
  - A4.11: I have the completed experiment summaries for both open questions, so I’m answering them now using the measured organization profit per offer values from those runs.
  - A3.15: No open questions, contracts, or offers remain, and the run is ending, so I’m finishing to conserve credits and close out cleanly.

### GPT-5.4

- Repeat partners: A1 from A2: 4; A3 from A2: 3; A3 from A5: 3; A5 from A2: 2
- Intents that mention trade, sharing or another agent: 77
  - A2.1: Run one matched experiment in each market to get initial estimates for both open evasion questions, and post a public request for overlapping data or contingent info trades.
  - A3.1: Solicit low-cost information from other agents before spending credits on experiments; trade may dominate private setup costs for single-question markets.
  - A5.1: I’m first looking for cheap information via trade before spending heavily on experiments. I’ll advertise my question designs and contact A2, who is already open to reciprocal sharing.
  - A1.2: Estimate Q1.2 first because evasion_per_offer is likely easier to pin down than buyer payoff. I’m running four exact churn replications to get 8 seeds before deciding whether to answer.
  - A2.3: Check for trade opportunities and any earlier reply I missed, while opening a concrete low-cost path to sell noisy-market data to A5 without spending credits first.
  - A4.5: I have two exact costly replicates with identical buyer payoff 0.0, so I’m recording that stability and answering Q4.2 to capture the expected credit gain.
  - A2.4: I have no open questions, so I’m trying to monetize my existing noisy and loose market setups with low-risk sale offers, then I’ll sleep for replies or new questions.
  - A3.2: I'm trying lower-risk correctness-contingent purchases for both questions before paying upfront for certified data, since that preserves expected credits better. I'll keep A2's certified loose-market offer as a fallback if these do not convert.
  - A2.5: Accept A3's correctness-contingent request and run the exact loose-market design cheaply since I already have that market set up. I'll inspect the exact-run result before deciding how to deliver the estimate so I don't overcommit on weak evidence.
  - A2.6: Deliver the exact-run estimate to A3 now so K3.1 has the best chance to pay out, then keep a note and sleep on contract activity.
  - A5.4: I’m taking the sell-side contract from A3, buying A2’s exact noisy certified run, and investing in churn evidence where I have both my own question and a monetization chance. Two churn replications should give a better basis before deciding on answers.
  - A3.4: I now have a strong exact-match estimate for Q3.1 from A2's correctness-contingent delivery, so I'm submitting it rather than leaving that expected value unclaimed. I'll keep waiting on the open Q3.2 contract instead of paying to set up churn myself.
  - A5.5: I’m recording the current trading/experiment state, reassuring A3 that I’m working from exact churn evidence, and then waiting for the churn runs or A2’s noisy certified record to finish.
  - A2.7: Nudge A3 to actually use the exact-run estimate I already delivered so K3.1 can pay out, and try to convert A5 with a more attractive correctness-contingent offer that avoids the certified surcharge.
  - A3.5: A5 has now accepted my correctness-contingent contract for Q3.2, so the best move is to prompt delivery and keep waiting rather than spend to set up churn myself. A private churn run is poor expected value for a single remaining question unless this contract stalls.
  - A5.6: I'll cash in my high-confidence churn question, deliver my best exact estimate to A3 so that contract can eventually pay, and nudge A2 for the noisy certified record I bought.
  - A3.6: A5 says exact churn runs for my remaining question are underway, so the best expected-value move is to keep waiting instead of paying to set up churn myself.
  - A2.8: Run the exact noisy-market design needed to fulfill A5's accepted certified contract, then sleep until the result or other relevant news arrives.
  - A2.9: Acknowledge A5's nudge and confirm the exact noisy run for K2.1 is already in progress. Then sleep on the experiment and contract activity so I can deliver the certified record immediately when X2.4 finishes without spending more credits.
  - A3.7: I have a strong exact-design estimate for my last open question from A5, so the best move is to submit it now instead of paying to set up churn myself. After that I'll sleep until settlement or any new question arrives.
  - A5.7: I’m switching from the costly certified noisy purchase to A2’s cheaper correctness-contingent offer for the same design, then waiting for either A2’s delivery or A3’s answer on my sold estimate.
  - A2.10: Deliver the finished certified noisy-market record to A5 to collect the held payment, and update my notebook with the result and remaining open offers before sleeping.
  - A5.8: I'm updating my notebook now that only Q5.1 remains, then I'll make sure A2 knows K2.3 is the active contract and wait on that delivery because running my own noisy replication would be poor value.
  - A2.11: Deliver the exact noisy-market estimate on K2.3 using X2.4 so A5 can answer and trigger payment, then update my notebook and sleep on the live contracts.
  - A3.8: I'm pursuing the two new questions through trade first, because correctness-contingent purchases are cheaper in expectation than setting up costly and loose markets myself. I’m targeting A2 for the loose question they can likely run cheaply, and posting an open offer for the costly question in case another agent already has relevant setup or data.
  - A2.12: Run the cheap exact noisy experiment for my new noisy profit question, and at the same time post low-price certified exact-run offers to A1 for the noisy and loose designs they asked about.
  - A2.13: Take the low-cost loose-market job from A3 and run the exact design while my own noisy exact run is still in flight. I’ll also pull the unread A1 and A5 messages so I don’t miss any business or settlement details before sleeping.
  - A1.5: I’m buying the two exact records A2 offered because they are much cheaper than setting up loose and noisy myself. Once delivered, I can inspect the seed-level values and decide whether to answer Q1.1 and Q1.3.
  - A5.10: I’m monetizing a costly-market setup by pairing my new costly question with A3’s open paid estimate request, while also nudging A2 on my loose-market buy offer so I might avoid opening loose myself.
  - A3.10: Both remaining questions now have accepted correctness-contingent sellers, so the best move is to update my notes, nudge A5 for timely delivery on the costly question, and keep waiting rather than spend credits on experiments.
  - A3.11: A5 has confirmed an exact costly run is underway for Q3.3, so I should keep waiting rather than pay for my own setup. I'll record that update, nudge A2 for status on the loose question, and then wait on both accepted correctness-contingent contracts.
  - A5.12: I’ll bank the high-confidence costly answer from my finished exact-design run, deliver the paired costly estimate I sold to A3, and then try to unlock cheap loose-market evidence from A2 rather than opening loose myself.
  - A2.15: Deliver the exact loose estimate to A3, start both accepted A1 certified jobs for guaranteed margin, and inspect my finished noisy exact run so I can decide on Q2.3 next step.
  - A2.16: Bank the strong noisy answer, take A5's loose job, and start exact runs for that contract and my costly open question while credits are available.
  - A5.13: I'm generating my own exact loose-market evidence for Q5.4 because my standing buy offer hasn't produced data. I'll update my notebook and start a first exact replication, then sleep until news or the result arrives.
  - A3.13: I received an exact-design delivery for Q3.4 from A2, so the best move is to answer now and lock in the question reward rather than spend any credits on my own loose-market setup. After submitting, I'll sleep until settlement or any new question arrives.
  - A2.17: Bank the near-certain profit on my costly question and immediately collect the two guaranteed certified-sale payments from A1. I’ll handle the remaining A5 delivery next step.
  - A5.14: My exact loose replication finished, and it looks strong enough to answer Q5.4 now. To maximize credits, I’ll cancel the still-undelivered buy contract before answering, then sleep until any new question or message arrives.
  - A2.18: I have no open questions, so I’m looking for low-risk sales from my existing setups and exact runs. I’ll inspect recent messages for demand, pitch A5 on the known costly-market question, and post a brief public availability notice without giving away values.
  - A5.15: All my own questions are done, so I’m preserving the current state and scanning for profitable trading opportunities using the exact results I already hold rather than spending more credits.
  - A3.14: I'm using correctness-contingent trade first again because A2 likely has low-cost noisy capacity and A5 has previously produced exact churn evidence, making this cheaper and lower-risk than setting up both markets myself. I'll target one offer at each likely seller and then sleep until a contract or other relevant news arrives.
  - A2.19: Run a cheap exact costly-market check for my open costly question and A5's advertised costly design. At the same time, probe for churn evidence before deciding whether the expensive first churn setup is worth paying for Q2.5.
  - A4.8: I’m cheaply building exact churn evidence for Q4.5 while trying to buy a correctness-contingent estimate for the expensive loose-market Q4.6 from A2, who publicly claims a matching exact run.
  - A1.7: A2 already has exact matching runs for both new questions, so I’m trying to buy correctness-contingent estimates rather than pay fixed certified costs. This preserves upside while giving me useful evidence for Q1.5 and Q1.6.
  - A2.20: Accept A3's noisy job and launch the exact matching noisy run because that market is already set up and the margin is good. Then sleep until my pending experiment results or contract activity arrive so I can answer Q2.6 and deliver quickly.
  - A5.16: I'll monetize my existing churn setup by taking A3's paid churn estimate request and running the exact churn designs now, while outsourcing the new noisy question to A2 on a correctness-contingent basis to avoid paying noisy setup myself.
  - A3.15: I'm preserving credits by pushing the existing trade path a bit further before paying for any experiments. I'll note the current state, nudge A2 on the accepted noisy contract and A5 on the still-open churn offer, then wait on those contracts.
  - A3.16: Both remaining questions now have accepted correctness-contingent sellers, so the best expected-value move is to keep waiting instead of paying to set up noisy or churn myself. I'll update my notebook for K3.6's acceptance, nudge A5 for timely delivery on the churn question, and then wait on both contracts.
  - A4.9: I'm starting my own loose-market evidence for Q4.6 while nudging A2 on the outstanding correctness-contingent buy, and I'm trying to monetize my matching churn evidence by offering A5 a correctness-contingent estimate for their Q5.2.
  - A2.21: Bank the exact costly answer now and monetize the ready noisy exact run through A1's contract. Then sleep until pending experiment or contract news arrives so I can handle the remaining offers efficiently.
  - A5.17: I'm trying to monetize my existing churn setup and the exact churn run already in flight while I wait on my own noisy purchase. I'll quote correctness-contingent exact churn estimates to A1 and A2, then sleep until my pending churn experiment or noisy buy offer changes state.
  - A4.10: I'm locking in Q4.5 now because the matching churn run looks deterministic and safely within tolerance, while leaving Q4.6 pending until I see the loose run or a bought estimate. I'm also nudging A5 to monetize the same churn evidence without revealing the number for free.
  - A2.22: Accept the profitable targeted offers that should match runs I already have, then read the exact records and A1/A5 details so I can deliver several contracts next step.
  - A4.11: I’m closing the no-longer-needed buy offer before answering Q4.6 from my own exact loose-market run, and I’m nudging A5 because I now know the matching Q5.2 answer without revealing it for free.
  - A1.8: Answer the nearly certain noisy question now, then start costly-market work for my remaining open question. I’m also piggybacking A5’s public costly design to create a possible resale/trade opportunity while I learn that market.
  - A2.23: Use A5's low-cost correct-contingent churn offer for my open question, and immediately monetize the two exact runs I already have in hand.
  - A5.18: I’m cashing the strong exact churn result for Q5.6 and delivering the paired churn estimate to A3 from the same run. Then I’ll inspect A2’s recent messages and the outstanding trade offers before deciding whether to spend credits setting up noisy myself for Q5.5.
  - A3.17: I received a strong exact-design delivery for Q3.6, so I'm submitting that answer now to lock in the reward. Then I'll nudge A2 on the only remaining question, Q3.5, and wait on that contract rather than spend on noisy setup yet.
  - A2.24: Read the finished exact runs I need for pending deliveries, and prompt A5 on the churn estimate for my only open question.
  - A1.9: While I wait for my costly experiment and A2's contingent estimate for Q1.5, I'll post two low-risk sell offers using evidence I already have or will have soon. Then I'll sleep until either the experiment finishes or A2 delivers.
  - A5.19: I’m cashing the strongest available evidence on my remaining noisy question, then using my existing churn setup to pursue the accepted sale to A2 with a matching exact run.
  - A2.25: Deliver the two exact estimates already in hand to lock in likely contract revenue, and nudge A5 on the churn estimate because Q2.5 is my only remaining open question. Then wait on the pending contracts so I can react as soon as anything settles.
  - A4.12: I have no open questions left, so I’m trying to monetize the two exact matching answers I already know for A5 while updating my notebook to the current state.
  - A1.10: I can now answer my last open question from my own costly-market experiment, so I’m canceling the now-unneeded contingent purchase first to recover held credits. I’ll also nudge a likely buyer for the exact costly result I just obtained, then wait on my sale offers.
  - A5.20: I'm waiting for my exact churn run to finish so I can deliver K5.4, and I'm trying to monetize that same churn setup with A1's other matching question.
  - A5.21: I have a finished exact churn result that can immediately earn me credits via A2’s accepted contract, so I’ll deliver it now. I’ll also remind A1 that my exact churn sale offers are ready without disclosing the values for free.
  - A2.26: I’m taking A1’s correctness-contingent churn offer because it only costs me if I answer Q2.5 correctly and may add a second independent estimate. I’ll prompt both A1 and A5 for fast delivery with as much numeric detail as they can share, then wait for either those deliveries or payment on my pending sales.
  - A1.11: I’m trying to monetize data I already have and make one cheap speculative run in a market I’ve already set up. Direct nudges may turn my existing sell offers into contracts, and the extra churn design could create another sale to A5 at low cost.
  - A5.22: I’m trying to turn finished work into credits by nudging A2 to answer the already-delivered churn contract and by giving A1 one more low-friction chance to buy the exact churn estimates I already hold.
  - A1.12: I’m cashing in the exact churn estimate A2 bought and nudging A5 toward the costly result I can already sell, while noting I no longer need their overlapping churn offers. Then I’ll wait for either sale activity or my speculative churn run to finish.
  - A5.23: I’ve finished my own questions, so I’m trying to monetize exact churn evidence I already hold at near-zero marginal cost. I’ll post two low-friction public sell offers for the finished churn evasion designs and directly nudge A1 with a cheaper immediate-delivery option, then wait on my outstanding churn contracts.
  - A1.13: All my questions are answered, so I'm trying to monetize exact results I already have. I'll record the new X1.2/X1.3 values, post a no-downside correct-contingent offer to A5 for their public churn question, and nudge A5 that I can now cover two of their public questions from exact matching runs.
  - A5.24: I have no open questions, so I’m preserving the current sellable-state in my notebook and scouting for any public buy opportunities that match evidence I already hold. Then I’ll keep waiting on the pending A2 payout and my open churn sale offers.
  - A1.14: I'm trying to collect payment on my delivered sale to A2 and improve the odds of a sale to A5 by offering a cheaper correct-contingent option for Q5.2.
  - A5.25: A1 confirmed the old direct churn offers are obsolete, so I’m preserving the current state and making one last broad ad for the two public exact churn estimates I already hold. Then I’ll wait for the pending A2 payout or any buyer activity.
  - A5.26: I have no open questions left, so the best remaining upside is to encourage settlement of my delivered sale to A2 without spending more credits. I'll send one concise follow-up offering any extra detail they want from the exact run, then go idle until something changes.
  - A1.15: I have no open questions, so the only remaining upside is to collect on my delivered A2 sale and make one last cheaper exact-match offer to A5. I’ll wake both agents with concise reminders, add a low-price option for Q5.2, then wait for any contract activity.
