# Agentonomics: experimental protocol

Status: proposal for human review, 2026-12-23. No simulation, experiments, calibration, or outcome claims are authorized by this document. Implementation begins only after protocol approval. Assumption identifiers refer to [ASSUMPTIONS.md](ASSUMPTIONS.md); that register classifies every design choice and proposed numerical setting.

## 1. Questions and scope

Does making an agent's transaction history portable across independent marketplaces improve cooperation and economic surplus? Does attaching history to a persistent organization preserve those effects when agents are replaced?

The proposed environment is a binary-service adaptation of the dynamic reputational-capital model in **Tempting the Agent** [T]. It preserves the choice between current opportunistic profit and future demand, but explicitly models buyer participation, multiple marketplaces, and replaceable workers. It is a deliberately small moral-hazard market, not a reproduction of any paper's experiment or a model of all autonomous-agent commerce. “Cooperation” means paying for and delivering the contracted service; it does not mean agreement, collusion, or an LLM's stated intentions. [A01–A08]

Primary hypotheses are two-sided: portability and organizational persistence may improve, leave unchanged, or worsen outcomes. Increased trade alone is insufficient: it can expose more buyers to non-delivery. No institutional ordering is imposed on policies or analysis. [A22]

## 2. Literature examined and consequential departures

The three full-text HTML versions below were accessible and examined on 2026-12-23. The published Friedman–Resnick paper was also verified in full text for this revision, using a facsimile of the original journal article, not merely an abstract or a later paper's account. Version pins and the identified journal edition define the evidence base. These are literature-grounded design inputs, not claims of independently reproduced results.

| Source | Mathematical formulation, setup, parameters, and limits relevant here |
| --- | --- |
| [T: Gatta, Naviglio & Tarantelli, v2](https://arxiv.org/html/2609.02992v2), §§3–4, 6.1, 8 | State is reputation and maturity, `(F,M) ∈ [0,1]²`; honest updating includes `F'=(1−λ)F+λs(q)`. Discounted Bellman optimization compares honest quality investment with deviation and re-entry. Numerical examples use `θ=.7`, `f=.06`, quadratic cost coefficient `.25`, re-entry cost `.05`, and reset state `(.01,.01)`. The study solves a deterministic mean-field model numerically; heterogeneous users, stochastic feedback, and endogenous aggregation are extensions, not established results. |
| [C: Tewolde et al., v2](https://arxiv.org/html/2604.15267v2), Table 1, §§2–5, 7 | Four finite social dilemmas are evaluated under repetition, reputation, mediation, and contracting. Reputation rematches partners; baseline visible history depth is `k=3`, continuation probability `δ=.8`. Six model configurations are cross-played, with three repetitions per combination. Theorem 1 is an equilibrium-existence statement under its conditions, not an equilibrium-selection guarantee. The reported designs use simultaneous stage games; sequential dilemmas and more specialized agents remain extensions. |
| [M: Erlei & Meub, v1](https://arxiv.org/html/2603.08853v1), §§3–6 | Four experts compete for four consumers. Severe need has probability `.5`; successful treatment yields `10`, outside option `1.6`, treatment costs `2/6`, price grid `1…11`. Profit is payment minus treatment cost; consumer payoff is treatment benefit minus payment. Institutions vary liability/verifiability, objectives, and private bilateral reputation. GPT-5.1 experiments use one-shot and known 16-round settings, respectively 50 and 15 markets per cell. Finite-horizon backward induction and model/prompt dependence limit interpretation; institutional effects are context-dependent. |
| [R: Friedman & Resnick (2001), *The Social Cost of Cheap Pseudonyms*](https://gwern.net/doc/economics/mechanism-design/2001-friedman.pdf), *Journal of Economics & Management Strategy* 10(2):173–199, §§1–4 | The original model uses repeated random matching, a prisoner's dilemma, population entry/exit, and costless identifier changes. New identities are indistinguishable from genuine newcomers. Its analysis connects reputation evasion with costly treatment of newcomers; its welfare bounds depend on the model's equilibrium, population, and error assumptions. Section 4 distinguishes entry fees redistributed as transfers from resource waste. This grounds questions about strategic replacement and newcomer access, not a prediction of Agentonomics outcomes. |

R's [author publication page](https://presnick.people.si.umich.edu/papers/identifiers/) corroborates the journal citation but explicitly labels its linked 1999 manuscript as nonfinal; the journal facsimile above is the version used here. [L04]

No source numerical setting above is a proposed Agentonomics default. Source facts are indexed separately in ASSUMPTIONS.md.

Consequential deviations:

1. **From T:** binary delivery replaces continuous quality; explicit participation replaces smooth demand; evidence counts replace normalized maturity and exponential updating; voluntary reset is a separate decision rather than a mandatory consequence of deviation. We omit staking and use a short planning horizon. Consequently, T's proofs and comparative statics do not automatically apply. In particular, restarting can improve a bad reputation here; T's low reset state must not be interpreted as evidence that resetting is beneficial. [A01, A04, A09–A16]
2. **Relative to C:** buyers move before sellers, histories are summarized by scores, and marketplaces and organizations are added. No equilibrium theorem from C is claimed for this environment. We use fixed observation windows with rolling decisions, not C's geometric stopping mechanism. [A02, A05, A15, A18]
3. **Relative to M:** there is no hidden diagnosis, treatment menu, endogenous price competition, or private buyer memory. Feedback is public and delivery is observable after payment. This is an experience-good moral-hazard model, not a credence-good replication; conclusions cannot establish reduced overcharging or diagnostic fraud. [A02–A08]
4. **Relative to R:** Agentonomics keeps fixed organizational controllers and uses sequential service exchange, score-based admission, and resource-consuming replacement rather than its random-matching equilibrium or redistributed fees. Newcomer priors and buyer experimentation are explicit new assumptions. Neither permanent exclusion nor the value of experimentation is attributed to R's theorems. [A12, A15, A27]

## 3. Units, state, and timing

An independent replication contains `O=20` organizations, each controlling `A=2` worker slots, and `M=2` marketplaces. A slot has one current agent identity. Organization identifiers are fixed in the main design. Each organization receives one offered buyer opportunity per round, routed to worker slot `j(t)=1+((t−1) mod A)`. Organizations do not compete for those opportunities; buyers cannot switch sellers. This removes market-share effects so the first test isolates information and discipline. Buyers are fresh, risk-neutral, and have no private interaction memory. [A02–A03, P01]

State contains current identities and affiliation, each worker's current marketplace, all transaction evidence, worker schedule phase, and cumulative resource/accounting totals. Persistent latent owner and slot identifiers exist only for analysis and random-number alignment. Buyers never see latent owner identifiers that would defeat the information treatments. Organizations observe their own complete state but no future random draws. [A07–A08, A17]

All workers initially have empty histories and are assigned independently and uniformly to marketplaces. Each organization's opportunity follows this order: [A05–A13]

1. The scheduled worker moves with probability `μ` to a uniformly selected different marketplace. With two marketplaces this switches markets. Movement is independent of behavior, history, and institution.
2. With probability `r`, that worker's identity is forcibly replaced. This costs zero and preserves its marketplace and organization. This represents operational turnover, not a punishment.
3. The organization chooses whether to replace the scheduled agent voluntarily, paying resource cost `k`. At most one voluntary replacement is allowed in a slot opportunity, including after forced replacement. The worker cannot choose a destination through replacement.
4. The buyer sees only the treatment-permitted evidence and decides whether to pay fixed price `p` or take outside option zero.
5. Following payment, the organization directs the worker to deliver (`d=1`) or withhold (`d=0`). Delivery costs `c`; withholding costs zero. No transaction follows buyer refusal.
6. Benefit, payments, costs, and feedback settle. Evidence becomes available before the next round. All organizations' opportunities use the round's starting public state; their updates commit at round end. There are no cross-organization externalities in this model.

There is no bankruptcy constraint, borrowing cost, bargaining, capacity expansion, buyer identity replacement, collusion, fake reviews, or simultaneous Sybil creation. The number of worker slots and offered opportunities is constant. These exclusions delimit the inference. [A03, A08]

## 4. Transaction payoffs and observability

Let `x ∈ {0,1}` indicate buyer funding and `z ∈ {0,1}` voluntary replacement. Baseline values are `p=1`, successful-service value `v=2`, `c=.4`, and `k=.1`. [A04, P02]

\[
u_B=x(vd-p),\qquad u_O=x(p-cd)-kz,\qquad W=u_B+u_O=x(v-c)d-kz.
\]

These are increments, not wealth levels. Forced replacement and migration have no resource cost. The organization receives all worker receipts and pays all costs; workers have no separate utility. A refusal gives both parties zero transaction payoff, while a reset cost is paid even if trade is refused. Payments cancel in social welfare. [A04, A06, A12]

The buyer knows price, service value, institution, experimentation probability, score formula, and permitted scores and evidence counts. It cannot observe delivery before paying, the seller's planned action, other treatments' records, replacement flags, hidden aliases, or the seller's objective/planning state. Baseline feedback reveals actual delivery perfectly after the transaction; it does not enforce performance or refund buyers. Organizations know the buyer rule, including ε, and their own evidence. The analyst logs actual delivery separately from reported feedback. [A07–A08, A11, A15]

## 5. Five institutional conditions

All conditions use the same population, transaction rules, affiliations, budgets, and exogenous opportunity process. Only which evidence enters buyer decisions changes. Organizational control of earnings exists even when organizational reputation is hidden. [A05–A07]

For record key `h`, let `S_h` and `F_h` be the numbers of positive and negative reports. Define

\[
R_h=\frac{\alpha+S_h}{\alpha+\beta+S_h+F_h},\qquad n_h=S_h+F_h,
\]

with `α=β=1`, hence empty-history score `R₀=.5`. This is a smoothed empirical success heuristic, not a calibrated posterior about a stationary strategic seller. [A09, P03]

| Condition | Visible record keys | Effective buyer score `b` |
| --- | --- | --- |
| C1: No reputation | None; current offer has no usable historical link | `R₀` |
| C2: Marketplace-specific agent reputation | Current `(agent ID, marketplace)` only | `R_(a,m)` |
| C3: Portable agent reputation | Current agent ID, pooling its transactions across markets | `R_a` |
| C4: Portable organizational reputation | Verified organization ID, pooling all its workers across markets and replacements | `R_o` |
| C5: Combined agent and organizational reputation | Both portable keys, displayed separately with counts | `w R_a + (1−w)R_o`, baseline `w=.5` |

The combination is a declared heuristic; its components share transactions and are not independent evidence. No duplication of transactions within a record is allowed. Counts are displayed for auditability; the buyer uses them only through the score formula. C4 hides worker history, and C1–C3 hide organizational history and affiliation from buyers. Labels carry no additional demographic or age signal. [A07, A09–A10]

Every funded transaction produces exactly one report `y=d` in baseline. Its immutable event has transaction ID, current agent and organization IDs, market, and round. For each applicable record key, update `S_h ← S_h+y` and `F_h ← F_h+(1−y)`, once per transaction. Records may be maintained for analyst diagnostics but cannot leak into unauthorized decisions. Refusals, migration, and replacement generate no quality observations. Histories do not decay. Portability transfers both positive and negative evidence without fee, latency, filtering, or selective disclosure. Marketplaces share no pricing, budgets, or matching process. [A09–A11]

## 6. Identity transitions and organizational accountability

An agent replacement retires its old ID permanently. A fresh ID starts with empty local and portable agent records everywhere; it does not inherit the predecessor's agent history. Historical events remain attached to their original IDs. Market migration with the same ID preserves all records, but C2 exposes only the destination-market subset. Returning to a market restores access to that same ID's local history. [A12–A13]

Voluntary replacement availability is a primary experimental factor, distinct from the involuntary turnover probability. Log the reason for every change. Within voluntary replacements, call an event **reputation evasion** when the discarded current ID has negative feedback and the candidate reset strictly increases the effective buyer score under that institution; classify other voluntary changes separately. Log pre/post scores, counts, and funding probabilities without inferring intent from an involuntary change. A voluntary decision is endogenous; causal claims use the paired availability contrast, not comparisons of organizations that happened to reset. A forced change after misconduct remains involuntary turnover. [A12, A20–A21]

Affiliation is authentic and mandatory, cannot be concealed or reassigned, and survives worker replacement. All historical organizational evidence persists. In C4/C5, a replacement therefore cannot erase the organization's record. This ideal binding is an explicit hypothesis about infrastructure, not a demonstrated property of current agent markets. “Accountability” here means exposure of future demand to organizational history; it includes neither legal liability nor financial restitution. [A06, A13]

To test dependence on that ideal, a separately labeled organizational-reset stress test adds a third pre-offer action: retire the organization label and all its agent IDs, create empty records for their replacements, and pay cost `K`. Locations, slots, controller, and scheduled opportunity remain unchanged. Old events stay archived under old keys. Only one reset action (none, agent reset, organization reset) is allowed per opportunity. New visible affiliation is internally consistent; the analyst retains the hidden controller link. This explicitly relaxes organizational persistence and is not pooled into the main experiment. [A14, P09]

## 7. Decision rules: interpretable, without learning

**Buyer:** both `ε=0` and `ε=.05` are primary conditions. After observing the permitted score, the funding probability is `qε(b)=1` if `vb−p≥0`, and `qε(b)=ε` otherwise; equality funds. The realized funding decision is a Bernoulli draw, made after any reset. With baseline values the threshold is `.5`. This rule treats the reputation score as expected delivery probability, even when strategically misspecified. It is not a rational-expectations equilibrium calculation. C1 buyers continue using the prior because they have no histories. Experimentation may enable recovery or expose additional buyers to exploitation; both consequences count. [A15, P03, P05]

Without experimentation, a below-threshold record can become permanently excluded: refused offers generate no reports, so an unchanged record never improves. For example, C3 with `r=0`, voluntary resets disabled, and one initial failure has score `1/3` and remains below `.5`. C2 migration, a new agent identity, or sibling reports in C4/C5 can instead change the effective record; exclusion is not necessarily absorbing in those cases. At `ε=.05`, opportunities to rebuild evidence exist, but recovery is not guaranteed: it depends on subsequent delivery, feedback, and the seller's planning rule. [A09, A15]

**Organization:** use rolling finite-horizon dynamic programming, baseline `H=3` organizational opportunities and discount `δ=.95`. It jointly controls its scheduled workers and maximizes organizational payoff. There is no reinforcement learning, policy evolution, or access to realized future randomness. [A16, P04]

For a state immediately after movement and forced replacement, define `V₀(s)=0` and

\[
V_h(s)=\max_{z\in\mathcal Z}\left\{-kz+
q_\varepsilon(b(s,z))\max_{d\in\{0,1\}}\left[p-cd+\delta\,\mathbb E\{V_{h-1}(s'_1)\mid s,z,d,x=1\}\right]
+(1-q_\varepsilon(b(s,z)))\delta\,\mathbb E\{V_{h-1}(s'_0)\mid s,z,x=0\}\right\}.
\]

Here `𝒵={0}` when voluntary reset is disabled and `{0,1}` when enabled. Score `b(s,z)` is evaluated after the candidate reset. The funded successor `s′₁` adds the report; the unfunded successor `s′₀` adds no report or delivery. Both then advance the schedule and integrate next-opportunity migration and forced replacement. Feedback-error sensitivity also branches over reports. The reset cost is outside the funding branches because it is paid regardless of trade. Delivery is optimized only after funding, and the organization cannot observe the funding draw before choosing a reset. Thus experimentation changes expected current demand and continuation values at every node, rather than being appended after policy selection. [A15–A18]

For `h=1`, terminal value is zero and no next shock needs evaluation. Enumerate finite branches exactly, including funding/refusal, rather than sampling them inside the policy. When `ε=0` this recursion reduces to the deterministic threshold case. Recompute with `h=H` at every opportunity, including near the recording boundary; agents do not anticipate that boundary. In the organization-reset stress test, enlarge the reset action set and substitute its specified cost. [A16–A18]

Resolve equal value first by avoiding voluntary reset, then by delivery when funded. Use absolute tolerance `10⁻¹⁰` in comparisons. The selected delivery action is contingent on the actual funding decision; the reset is paid first. The organization predicts the declared buyer rule and its own future optimal decisions within the truncated tree; it does not solve for other organizations because their records and demands are separate. [A16, P04]

Mandatory behavioral controls, analyzed separately: always deliver/no voluntary reset; always withhold/no voluntary reset; myopic optimizer (`H=1`); and always withhold with replacement iff fresh-ID expected current net payoff strictly exceeds keeping the ID, integrating `qε` before the funding draw. The latter ignores future value and uses the same tie rule. These distinguish feedback propagation from induced behavior. No mixture proportions are fitted. [A19]

## 8. Proposed experimental design

Main factorial: all five institutions × `μ∈{0,.25}` × involuntary replacement `r∈{0,.1}` × voluntary replacement availability `Z∈{0,1}` × buyer experimentation `ε∈{0,.05}`. All are primary design factors. `Z=0` removes the action `z=1` rather than setting a prohibitive cost; `Z=1` permits, but does not require, strategic replacement. This yields 80 cells per replication. Baseline population and economic parameters remain fixed. [A20, P01–P05]

Provisional production target: 100 independent paired replications, each 500 rounds, with rounds 1–100 transient and primary outcomes over 101–500. These counts and windows are not committed until the mandatory correctness/runtime/scaling pilot in §11 passes and a production manifest is reviewed and frozen. Denote the approved replication count `n`, run length `T_run`, and transient cutoff `B`; the original target is `(n,T_run,B)=(100,500,100)`. Report full-run and transient outcomes as well. All runs start empty, without cooperative seeding, and policies ignore the recording boundary. Any resource-driven change must preserve all primary factors/contrasts, be documented before production, and update every dependent window and register entry. Pilot outcomes cannot justify selecting settings for favorable effects. The target is not a power claim. [A17–A18, A28, P05-C, P11-C]

Within a replication, couple exogenous events across conditions using uniform variates keyed by replication, latent organization, worker slot, opportunity, and event type. Apply the same uniforms to the relevant probability thresholds. Never key shocks by disposable identity or the count of completed transactions. Keep mobility, involuntary replacement, funding experimentation, and feedback streams separate. Proposed production seed inputs are `0…n−1`; pilot seeds use a separate namespace and are excluded from production inference. Specify the generator, version, and seed derivation before implementation approval. No draws are required by this protocol-writing task. [A17, P05-C, P11-C]

Primary estimands use post-transient successful funded opportunities `Q=Σxd/N`. Write `Q_i(r,Z,ε)` for institution `Ci` at `μ=.25`; every contrast below is paired within replication. There are **26 primary contrasts**, all two-sided: [A20–A22, P08]

| Family | Definition | Number |
| --- | --- | --- |
| Portability | `ΔP_(Z,ε)=Q_3(0,Z,ε)−Q_2(0,Z,ε)`, at each `Z∈{0,1}`, `ε∈{0,.05}` | 4 |
| Involuntary-turnover resilience | `ΔT_(g,Z,ε)=[Q_g(.1,Z,ε)−Q_3(.1,Z,ε)]−[Q_g(0,Z,ε)−Q_3(0,Z,ε)]`, for `g∈{4,5}` and each Z, ε | 8 |
| Strategic-replacement resilience | `ΔS_(g,ε)=[Q_g(0,1,ε)−Q_3(0,1,ε)]−[Q_g(0,0,ε)−Q_3(0,0,ε)]`, for `g∈{4,5}` and each ε | 4 |
| Experimentation/recovery | `ΔE_(i,Z)=Q_i(0,Z,.05)−Q_i(0,Z,0)`, for `i∈{1,…,5}` and each Z | 10 |

The strategic contrasts hold involuntary turnover at zero; the turnover contrasts vary r while holding voluntary availability fixed. Report the direct availability differences `Q_i(0,1,ε)−Q_i(0,0,ε)`, actual voluntary evasion rates, involuntary change rates, welfare, and buyer harm alongside them. An availability effect alone does not establish that resets occurred or that reputation evasion caused it. Report both experimentation levels even if one yields lockout or no institutional differences. C4 versus C3 also changes pooling across workers; the single-worker sensitivity remains required before attributing a difference specifically to persistence. [A20–A22]

Retain `μ=0` portability scope controls, C1 comparisons, the complete 80-cell table, pulse diagnostics, and sensitivities as secondary/descriptive analyses. No secondary finding may replace a null primary contrast. For each primary contrast compute one difference per replication after averaging organizations and opportunities. Report its mean, standard deviation, and two-sided 95% Student-t interval using the frozen n independent differences, clearly labeled **pointwise**, not simultaneous. If significance tests are reported, apply Holm adjustment once across **all 26 primary two-sided tests** at familywise `.05`; do not split by family, ε, or Z, or screen cells before adjustment. Nonestimable tests stay in the family with conservative `p=1` and a disclosed reason. Secondary intervals/tests are labeled exploratory and carry no primary familywise claim. [A22, P08]

Individual transactions are not independent replicates. Intervals describe simulation randomness conditional on this model, not uncertainty about real markets. Report undefined denominators as NA with counts. No outcome-based seed removal, warm-up changes, parameter selection, or optional stopping on significance. Final production n and length are frozen after the feasibility pilot, not extended or shortened after examining production effects. [A22, A28]

## 9. Metrics and diagnostics

`N` counts all offered opportunities in the measurement window, including refusals. Reset costs in that window are included regardless of funding. [A21]

| Metric | Definition and interpretation |
| --- | --- |
| Primary cooperation throughput | `Σxd/N`; successful exchanges per offered opportunity |
| Trade participation | `Σx/N` |
| Delivery conditional on trade | `Σxd/Σx`; NA if no trades |
| Buyer harm | `Σx(1−d)/N`, plus aggregate and mean buyer payoff |
| Welfare | `Σ[x(v−c)d−kz]/N`; subtract organization-reset costs in that stress test |
| Normalized efficiency | Welfare divided by `v−c`, the always-deliver/no-reset feasible surplus per offer; may be negative |
| Distribution | Organization profit and buyer surplus per offer; organization-level spread and worst decile, without conditioning on survival |
| Strategic replacement | Voluntary resets and the reputation-evasion subset (§6), each per offer; fraction following prior worker non-delivery; pre/post score and funding-probability changes; profit net of reset costs |
| Involuntary turnover | Forced replacements per offer, never counted as strategic evasion; success and refusal on each worker's first subsequent opportunity |
| Cross-market transfer | Counts and outcomes on first offers after migration, separated by empty/nonempty destination-local history |
| Lockout | Fraction of offers refused; consecutive refusal lengths by latent worker and organization, right-censoring at end of recording |
| Recovery and newcomer access | Below-threshold experimental funding per offer; offers and funded successes until the same ID's score next reaches threshold, censored at replacement/end; report replacement and migration separately from same-record recovery; funding, success, and harm on each fresh ID's first offer, split by initial/forced/voluntary origin |
| Signal quality | Mean squared `(b−d)²` on funded trades only; explicitly selection-biased, not full-population calibration |
| Sibling spillover | Offers to an unchanged worker after its sibling's non-delivery; descriptive association, not a causal estimate |

Retain per-event scores/counts visible to buyers, identity changes with reasons and costs, chosen actions and value gaps, actual/report delivery, shocks, payoffs, and market. Log funding probability and the keyed experimentation uniform, identifying below-threshold funded offers explicitly. Report event-conditioned diagnostics with denominators; endogenous reset/migration-exposure samples must not replace paired cell estimands. [A17, A21]

## 10. Sensitivities and identification limits

Predeclare these as separate one-factor sweeps around the baseline economic settings, using all five institutions at `μ=.25,r=.1`, voluntary resets enabled, **both primary ε levels**, and the production replication/recording scheme frozen after the pilot. No full interaction search is claimed. Experimentation is a main factor, not a sensitivity-only check. [A23, P06–P09]

| Change | Values | What it challenges |
| --- | --- | --- |
| Agent reset cost `k` | `0,.1,.5` | Cheap replacement and earnings sensitivity |
| Delivery cost `c` | `.1,.4,.8` | Strength of immediate temptation |
| Planning horizon `H` | `1,3,5` | Dependence on foresight truncation |
| Discount `δ` | `0,.8,.95` | Value of future access |
| Prior `(α,β)` | `(1,3),(1,1),(3,1)` | Cold-start optimism, exclusion, and default trust |
| Combined weight `w` | `0,.5,1` | Double use of shared evidence; endpoints match C4/C3 |
| Workers per organization `A` | `1,2` | Separate pooling from identity persistence; opportunity budget stays one per organization-round |
| Report error `e` | `0,.1` | Flip each funded report independently with probability `e`; update with reported `y`, pay with actual `d`; planner integrates error |
| Organizational reset | Disabled; enabled with `K=0` or `1` | Whether a persistent organizational layer merely moves whitewashing to another level |

Endpoint sweeps need only rerun affected institutions where all other paths are provably identical; document reuse. Joint failures of binding, feedback, and decision rules remain untested interaction risks. Binary quality, fixed prices, homogeneous risk neutrality, independent demand, truthful baseline reports, fresh buyers, and costless portability constrain external validity. Long-term lockout and inherited penalties can make portability harmful. A result robust only under perfect organizational persistence must be stated conditionally. [A23–A24]

An additional **replacement pulse diagnostic** uses `r=0`, voluntary resets disabled, `μ=.25`, at each primary ε level: after round B, forcibly replace every worker once, preserving organizational evidence and location; compare to a no-pulse paired run. Report Q and refusal differences over `B+1…B+10` and `B+1…B+50` (target windows 101–110 and 101–150). Require `T_run≥B+50`. This measures immediate inherited-history effects; it is secondary and must not replace the main factorial. [A25, P10]

## 11. Proposed validation gates and staged implementation

No stages below have been executed. Passing a gate means correctness, not a positive treatment effect. [A26]

| Stage | Authorized future work after review | Explicit gate before proceeding |
| --- | --- | --- |
| 0: Human protocol review | Approve provenance, economic defaults, all 80 cells/26 primary contrasts, pilot scope, runtime/RNG choices, and resource ceilings | Written approval of both documents before code; production counts/windows remain provisional until gate 5; amendments versioned |
| 1: Economic kernel | Implement transaction settlement and deterministic event ordering only | Hand-worked delivery, withholding, refusal, reset-plus-refusal cases match equations; payments conserve transfers; total payoff equals welfare including every reset cost |
| 2: Evidence and identity | Implement ledgers and five visibility filters | No duplicate evidence; score bounds; empty prior; reset clears only proper agent keys; organization record survives turnover; local history returns on re-entry; hidden records cannot alter C1 behavior |
| 3: Decision rules | Implement probabilistic buyer funding and exact short-horizon recursion | Tiny-state exhaustive trees agree at both ε values, including reset cost on refusal; `ε=0` reduces to threshold policy; hand-check below-threshold `H=1` value `−kz+εp` with withholding; `δ=0` withholds when funded; no future funding/shock draws visible to policy |
| 4: Institutional controls | Implement paired shocks and control policies | At both ε levels: under `μ=0`, C2=C3 pathwise; with `A=1` and no replacements, C3=C4=C5 pathwise; `w=0/1` endpoints agree; C1 is history-invariant; voluntary/forced changes have separate reason codes; one report per transaction per key |
| 5: Mandatory feasibility pilot and production freeze | Run only after gates 1–4; validate correctness, runtime, memory, and scaling using the small design below | All analytical/replay checks pass; measured scaling and production projections fit stage-0 resource ceilings; reviewer approves fixed n, T_run, B and seed list before production; no treatment-effect-based selection |
| 6: Frozen experimental run | Execute all primary cells and predeclared secondary analyses at approved sizes | All cells/seeds accounted for, no pilot replications pooled, correct paired units and 26-test Holm family, failures/deviations disclosed; no optional stopping; null/negative results retained |
| 7: Interpretation review | Assess mechanism and limitations | Separate behavior changes from information transfer, persistence from pooling, and ideal binding from organizational-reset stress outcomes; no real-world efficacy claim from this simulation alone |

**Mandatory small pilot:** use three paired pilot replications, `O=2`, 20 rounds, `H=3`, across all 80 primary cells. There is no inferential transient cutoff in this diagnostic sample. Use disjoint seed namespace `pilot`, inputs `0,1,2`, never pooled with namespace `production`. Add scaling probes for C2 and C5 at `μ=.25,r=.1,Z=1,ε=.05`, crossing `O∈{2,20}`, recording lengths `{20,50}`, and `H∈{1,3,5}` with those same three pilot replications; reuse identical pilot configurations rather than duplicating them. Other model settings stay fixed. This is a computational diagnostic, not a miniature test of efficacy. [A28, P11-C]

Record hardware/software, wall time, peak memory, policy-node expansions, distinct states, and cache hit rates per decision/run. Check scaling in organization count, recording length, and horizon; inspect evidence-rich states because history growth can change cost. Project the full 80-cell workload and secondary sweeps at candidate production sizes, explicitly stating extrapolation uncertainty. Exact memoization or pruning is permitted only if decisions/value comparisons match the validated exhaustive fixtures. If projections are unreliable or exceed the preapproved resource ceiling, gate 5 fails: optimize and rerun the pilot, or obtain a documented resource-based amendment before production. Pilot success is not assumed. [A17, A26, A28]

Gate 5 also requires deterministic replay; independent replication streams; correct paired event keys despite divergent funding/reset paths; welfare no greater than `v−c` per offer; and control-policy agreement with hand calculations. Inspect `H=3` versus `H=5` policy/value differences as declared truncation diagnostics, never as a basis for selecting the horizon that favors the mechanism. Zero effects or universal exclusion do not fail this gate when they follow the specified rules. [A17, A19, A26, A28]

The pilot may expose correctness defects and resource limits. It may not select institutions, ε values, reset settings, economic parameters, horizon, warm-up, or seeds because they make organizational reputation look better. Preserve the two ε levels, reset availability factor, and 26 primary contrasts in any feasibility amendment. Choose production n and length using resource feasibility and predeclared precision goals independent of effect direction/significance, then freeze them with B and dependent windows. Pilot effects are diagnostic and excluded from primary inference; disclose all pilot-driven amendments. If the full target is infeasible, do not silently describe a reduced run as the originally targeted design. [A22, A28, P05-C]

Additional mandatory fixtures: one initial failure causes score `1/3` while one success causes `2/3`; a migrated existing ID retains global evidence but has an empty destination record if never seen there; replacement does not erase organizational negatives; permanent refusal under a pessimistic prior with no experimentation is a permitted model outcome, not a reason to reseed. In all-delivery/no-reset controls, all baseline buyers fund and welfare is `v−c` per offer. In all-withhold/no-reset C1, buyers fund and welfare is zero while buyer payoff is negative. These are analytical fixtures, not observed experiment results. [A09, A15, A19, A26]

For recovery, construct a C3 fixture with one failure, no replacements, truthful reports, and an always-deliver policy. At `ε=0` the record remains excluded; at `ε=.05` each below-threshold offer funds with probability `.05`, and the first funded success restores score `.5`. Conditional on that fixture, the probability of no funding over L offers is `(1−ε)^L`, and the expected wait is `1/ε=20` offers at `.05`. Validate those analytic branch probabilities and report updating without requiring any particular random finite run to recover. Verify that a voluntary score-improving reset with prior negative evidence is labeled evasion, while forced replacement of that same record is labeled turnover. [A09, A12, A15, A26]

Reproducibility deliverables at implementation time: frozen protocol revision, provenance register, configuration manifest, code revision, environment and dependency lock, generator/seed specification, event schema, raw logs, aggregation definitions, validation report, and all deviations/failures. No optional LLM or reinforcement-learning extension is part of the initial implementation. [A17, A26]

## 12. Review boundary

This proposal stops at the protocol and assumption register. The key human decisions are whether the stripped-down service model answers the intended question, whether the organizational controller and ideal affiliation assumptions are acceptable, and whether bounded planning plus score-based trust is an appropriate first behavioral specification. No proposed parameter is empirically calibrated and no positive effect is presumed.
