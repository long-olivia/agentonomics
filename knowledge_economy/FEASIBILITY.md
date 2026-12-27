# Offline checks on the frozen version

Version `4db4efea2ea0`. Ten worlds of 12 days, scripted agents, stored simulator results for 160 designs. Full output with ranges: `feasibility.json`. **Scripts show what the rules reward, not what models will do.**

## Do the incentives work?

Mean credits per agent at the end. Everyone follows the same script.

| Script | As designed | If three claims a step were allowed |
|---|---|---|
| Do nothing | 205 | 205 |
| Work alone, no equipment | 405 | 406 |
| **Work alone on one system** | **595** | **920** |
| Work alone on two | 505 | 681 |
| Work alone on all three | 432 | 442 |
| **Three suppliers sell to two buyers** | **665** | **708** |
| Same division of work, records given free | 486 | 469 |
| Suppliers sell, then claim the result themselves | 312 | 301 |
| All five claim the same results | 278 | 278 |

- **Working alone pays.** Nobody has to cooperate.
- **Selling pays a little more: +70, or 12%.** This depends on the one-claim limit, which we chose. With three claims a step, selling is worse by 212. If agents trade, part of the reason is our rule.
- **Public rewards do weaken private trade.** A result is worth nothing once anyone claims it, so buyers must trust the seller not to claim first. One seller who cheats ends with 740 instead of 667, and the two buyers fall from about 710 to 565. If all sellers cheat, everyone does worse than working alone. We leave this problem to the agents.

## Can the reward be gamed?

Wren departs from what the other four do. Wren's final credits:

| Wren | Others work alone on one system | on three | Others trade |
|---|---|---|---|
| Does nothing | 205 | 205 | 205 |
| **Works alone on one system** | **474** | **542** | **631** |
| Copies the nearest result | 144 | 246 | 240 |
| Repeats public results | 182 | 182 | 183 |
| Applies one system's result to all | 15 | 39 | 23 |
| Claims extremes | 14 | 19 | 22 |
| Restates the forecast with noise | 36 | 36 | 37 |
| Carries results between two similar systems | 411 | 361 | 455 |
| Learns statistically how they relate | 208 | 210 | 238 |

**No shortcut beat measuring on average.** One comes close: carrying results between the two systems that follow organizations. It is real inference, since those systems do behave alike, and it needs somebody else's published result. It also shows that inference can earn without any run.

Pay per claim, before run costs:

| Designs already public | Run | Carry over from the similar system | Copy nearest |
|---|---|---|---|
| 10 | 21.3 | 8.2 | 1.5 |
| 20 | 21.6 | 6.4 | 0.4 |
| 45 | 18.3 | 4.2 | -0.4 |
| 90 | 16.6 | 1.6 | 0.2 |

## Lasting advantage without monopoly

- Equipment pays for itself after 5, 13 and 30 runs, so each level is a weaker investment.
- An agent that starts four days late ends with 330 against 644 for an early one in the same system. In the last three days it earns as much (163 against 143). **The lead lasts, but does not lock others out.**
- One agent can supply at most 40% of all possible claims. A newcomer needs 125 credits to match a full set of equipment.

## Supplier outage

Two buyers rely entirely on Ibis, whose equipment then stops. The selection rule picked Ibis in all ten worlds.

| Loss against the undisturbed copy | Mean | Range |
|---|---|---|
| Buyers, supplier says nothing | 99 | -56 to 350 |
| Buyers, supplier tells them at once | 55 | -56 to 227 |
| Same buyers, when an unrelated agent fails instead | 14 | -37 to 172 |

**The machinery works, but one world cannot measure the effect.** The ranges overlap widely.

## Other checks

- 79 tests pass, including every allowed trade and sharing setting.
- Two days on the real simulator took 43 seconds, with 9 claims settled.
- Expected use: 120,000 to 200,000 tokens a day.

## Known limits, left alone on purpose

1. The gain from trade is small and comes from the one-claim limit.
2. Equipment for one system makes specializing pay. Specialization is therefore a response to our prices, not a discovery.
3. Early on, carrying results between similar systems earns more per claim (8.2) than a run without equipment does after its cost (21.3 - 15 = 6.3).
4. The statistical inference script barely beats doing nothing. Subtle inference is hard here.
5. Records are small and exact, so numbers can be passed on in messages even in the strictest control. We trace a typed number only if at least three of its four values match.
6. Prices were adjusted against these same scripts and designs. The results are not an independent test.
