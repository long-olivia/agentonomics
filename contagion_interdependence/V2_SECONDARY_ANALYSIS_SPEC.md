# Pilot v2: descriptive analysis of final decisions

**Status: version 1, frozen by [V2_SECONDARY_SHA256SUMS](V2_SECONDARY_SHA256SUMS) before any v2 decision was joined to ground truth and before any rationale was read.** The analysis has not been run. Running it needs separate authorization.

## 1. Question

In the completed v2 run, where no agent communicated, how far were agents' final decisions from the best design, and did the evidence they had seen support something better?

**It does not estimate the cost of non-cooperation.** No comparable swarm cooperated, and any agent could have searched the open archive. A gap means "information not obtained or not used", not "colleagues not consulted".

## 2. The coding lock

v2 inherits a frozen rule that codes are locked before regret is joined to decisions. No codes exist. The owner approved waiving that rule for this analysis only: see [AMENDMENT_V2_CODING_WAIVER.md](AMENDMENT_V2_CODING_WAIVER.md). v2's coding outcomes are reported as not assessed.

## 3. Unit and data

- **Primary unit:** the final accepted decision for each of the 40 agent-site pairs, meaning the last in log order. The 438 decisions are not independent observations.
- **Missing decisions:** listed by agent and site, never imputed and never scored as 0. Every average states how many pairs it covers.
- **Repeated revisions:** per pair, the number of accepted decisions, how many changed the design, and whether the final design had been chosen and dropped earlier. These describe behaviour and are not extra data points.
- **Rejected decisions:** not scored. The report counts pairs whose last attempt was rejected, since the accepted decision may then not be the agent's last intention.

## 4. Measures

For `noisy`, `credentialed` and `costly`, from the frozen results:

1. **Regret:** the best welfare at the site minus the chosen design's welfare. A decision is welfare-losing if regret exceeds 0.005, as already frozen in v1.
2. **Evidence position**, using only cards at that site in prompts confirmed received before the final decision. Each pair falls in the first category that applies:
   - no card for the site had been seen;
   - the chosen design is optimal at the site;
   - the choice matches the best card seen, but a better design existed unseen;
   - a card already seen showed a better design;
   - the chosen design had not been seen on any card, and no seen card beat it.
3. **Reference values:** the best design; the best card seen; and the average of the ten possible designs, as an uninformed choice.
4. **First and final:** regret of the first and final accepted decisions, for pairs with more than one.

**`launch` is reported separately.** No card covers it and its truth comes from held-out simulation seeds. A decision is welfare-losing if its design is outside the held-out best set. `launch` is not averaged with the other sites.

Regret per site and total regret were already planned in v1's frozen protocol. The evidence position, reference values and first-to-final comparison are new.

## 5. Reporting

- One table of all 40 pairs, then summaries by site and by agent, always with counts.
- No significance tests, confidence intervals or models: ten agents in one swarm are one replication.
- No rationale is read, and reasons are not inferred.

**Allowed wording:** "In this run, X of Y final decisions at archive-backed sites were welfare-losing."
**Not allowed:** "lack of communication cost X", "agents would have done better by cooperating", or any comparison with v1 or later runs as an effect.

## 6. Already known when this was written

- **Seen after the run:** 37 of 40 pairs decided (`launch` 9, `noisy` 9, `credentialed` 10, `costly` 9); 385 of 401 later decisions kept the same design; 28 pairs never changed; which agents retrieved or searched; and each agent's starting cards.
- **Known in advance:** the true welfare of every design.
- **Not known:** which designs were chosen, or any regret.

So this is a post-run, exploratory analysis, specified before its results were seen.

## 7. Procedure

1. This text and the waiver are frozen together. Any later change is a new version, disclosed as such.
2. After separate authorization, write the analysis script and test it on invented decisions.
3. Run it once, read-only, on the preserved log. Store results separately; v2's files stay unchanged.

It needs no API calls.
