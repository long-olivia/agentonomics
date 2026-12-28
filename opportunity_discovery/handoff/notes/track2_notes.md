# Track 2 working notes (economic commitments)

## Volume
- TRM Labs 2026-09-09 (primary) https://www.trmlabs.com/trm-tech-blog/whos-actually-paying-measuring-ai-agent-payments-onchain
  - $52.7M / 198.9M settlements since May 2025 on Base/Solana/Polygon via known facilitators; after 3 screens $25.62M; agentic share 0.6%–7.5% of it; agents move ~USD 5,000–11,000/month; 99.6% USDC. Caveat: assumption that price variation = agent; may understate.
- Visa+Artemis 2026-07-14 (primary page) https://www.visa.com/en-us/thought-leadership/innovation/agentic-payments-from-the-ground-up
  - x402 $15.0M adjusted /109.6M txns through 2026-04-21; MPP ~$25,000 / 115,000 txns in first weeks. Commissioned by Visa.
- American Banker 2026-09-18 (paywalled; only key points seen) "volume has declined in 2026 following a spike in late 2025"

## Budgets
- LiteLLM budget reservation since v1.84.0, on by default; NOT held: proxy-wide max_budget, per-model budgets, customer max_budget, **agent session budgets**, router budgets. "does not make a budget a hard ceiling". https://docs.litellm.ai/docs/proxy/budget_reservation
- LiteLLM fail-closed since v1.90.0, off by default. strict reservation v1.101.0 https://docs.litellm.ai/docs/proxy/fail_closed_budgets
- LiteLLM agent iteration budgets: check accumulated spend before call, add after success; counters expire after 1h by default; session id supplied by caller header. https://docs.litellm.ai/docs/a2a_iteration_budgets

## LiteLLM issues (opened 2026-12-28)
- #26672 OPEN (Apr 28 2026, 24 comments). Fresh v1.82.3 key max_budget 0.05 reached 0.54. SimonDelecourt Jul 17 2026: production, v1.86.2, 4 replicas GKE + Redis; $10-cap key reached $217 (2174%), days; cause = stale key object cached on pods, NOT concurrency. Deterministic repro ~79% bypass. https://github.com/BerriAI/litellm/issues/26672
- #40095 closed Dec 17 2026 (fixed #40278): 8 concurrent first requests by unknown end user all bypass default budget; test w/ $1e-9 budget. v1.95.0. https://github.com/BerriAI/litellm/issues/40095
- #43491 closed Oct 20 2026: cached spend loses concurrent increments; author narrowed: authoritative counters + reservations protect other admission paths. 
- #12977 (Jul 2025) $764.78 vs $50: via AzureOpenAI client path, closed stale; Jan 2026 commenter could not reproduce. NOT a race.
- #12905 user budget not enforced for team keys: was "feature", default changed Jul 2026.
## DN42
- Lan Tian blog 2026-05-13 (primary; third party to operator) $6531.30; HN 48500012 1467 points/536 comments. InfoQ 2026-07-16 says AWS negotiated down to $1,894. Bill is operator's claim; no invoice published.
- InfoQ: 2nd incident $14,000 one day Bedrock leaked keys (theft, not agent)
## x402
- #1062 opened Jan 31 2026; paid ~$0.002 but no data, Base confirm 10–28 s vs facilitator 5–10 s. Closed Sep 21 2026: settlement_pending state + auto recovery, TS core 2.24.0/Go 2.24.0/Py 2.21.0.
- #4198 OPEN Nov 8 2026: identical concurrent offers -> two signed payments for one purchase; two processes/agents sharing a wallet; caller-supplied idempotency key proposed. Several independent labs/pilots on it (CoreGuard, Boundra...). => being worked on.

## x402 schemes (specs in repo main, read 2026-12-28)
- docs overview lists 5: exact, upto, batch-settlement, auth-capture, clearing. README names only exact/upto/batch as the schemes.
- auth-capture v1.0 2026-05-13 "Initial draft", v1.1 2026-08-18; EVM only. authorize/charge/capture(repeatable)/void/refund(repeatable)/reclaim. capture, void, refund are NOT client-authorized; seller-initiated; client only has `reclaim` after captureDeadline. "delegated": facilitator is operator, trust bounded. "custom" operator contract may add arbitration/freeze windows, out of band. refunds in delegated need out-of-band funding agreement.  https://raw.githubusercontent.com/x402-foundation/x402/main/specs/schemes/auth-capture/scheme_auth_capture.md
- clearing v1.0 2026-12-11 initial draft; Base; offchain operator nets; one deposit funds payments to any recipient; single-use digest; handler failure after success doesn't reverse payment. => serial operator = conventional central ledger with balance (solves shared balance among concurrent payers w/ same payer key).
## AP2 v0.2.0 (2026-04-28, latest release; donated to FIDO)
- payment.budget + payment.agent_recurrence constraints exist; spec: "amount MUST be added to the accumulated total" but no holder named.
- Rule vs double-use lies on Shopping Agent ("MUST NOT present any subsequent open ... without rejection receipt").
- Agent-to-agent delegation of mandates: out of scope. Dispute resolution, retention: out of scope.
- Issue #207 (2026-03-31, open) cross-merchant budget. orgtom78: race even with honest agent; needs atomic authorize. Vendors in thread: Delegare (reference impl claims production), AlgoVoi (session JWT cap; admits check-then-record race), Ectsang Budget Authority Protocol v0.1 draft.
- Issue #346 (2026-09-02, open) same closed mandate presented twice -> 2 credentials, 2 receipts; Google security team: "intended behavior for program purposes". Tamarin model. PR #347.
- Issue #398 (2026-11-14, open) sample keeps budget counter in JSON file on shopping agent; CP/MPP verify without mandate_context; agent can report 0.
- Others: #339 withheld disclosure disables check; #386 no revocation path; #308; #424 receipts carry no amount; #389 budget unit dollars vs cents; #376 frequency not evaluated.

## Harness-level runaway / cancellation
- anthropics/claude-code #82104 (2026-07-28; closed "not planned"/stale 2026-11-11): TaskStop on parent reported success; 5 children ran on, 750,460 tokens after kill = 43% of 1,735,218 session. Deeper descendants un-addressable. Anthropic Support (quoted by reporter, Jul 30): "child agents may not stop when a parent process is stopped", no billing exceptions. 2nd user corroborates 2026-08-20.
- #68619 (2026-06-15, open) 50+ levels recursion ignoring env flag; 1.2M tokens/30min; 4M tokens in <5 min.
- #69578 (2026-06-19) 800k tokens, $27.60 unexpected charge.
- #91220 one resumed subagent = 50.7% of weekly model allowance overnight.
- #85422 feature request for runtime spend cap (lists 7 other issues), closed not planned.
- FIX STATE: docs CLI ref: --max-budget-usd (print mode only) counts subagents; at cap refuses spawn and stops running background subagents from v2.1.217; "Spend can pass the cap". Pooled group budgets in Claude apps gateway. maxTurns per subagent frontmatter.
- Codex: rollout_budget (alpha?) cross-thread cap - third-party blog only.
## Enterprise
- Uber: 2026 AI coding budget gone in 4 months (The Information; Fortune 2026-05-26), $1,500/employee/month/tool cap (Bloomberg via Willison 2026-06-03). "spending on one tool doesn't have a bearing on the budget for another" => silo'd caps.
- "$500M in one month" = single unnamed consultant to Axios. Unverifiable. DO NOT rely.
- "$47K loop" origin Medium/Teja Kusireddy; secondary only; conflicting. DO NOT rely.
## Consumer
- OpenAI Instant Checkout: pulled back Mar 2026 (TechCrunch 2026-03-24; Forrester 2026-03-07: about 30 Shopify merchants live).
- Amex Agent Purchase Protection announced 2026-04-14; not yet available in Oct 2026 (DC360) - need to open.
- Amazon v. Perplexity: 9th Cir vacated PI (Aug 2026) 
- 72 eggs (Matt Smith, Rebellionaire) Futurism - need to open.

## Non-payment commitments (reservations)
- CNN via KRDO 2026-09-23: Instinct agent (raised $350M) pinged Resy hundreds of times/hr -> ban; Jason Yeh (LA VC): Instinct booked an unrequested Tokyo restaurant with 100% cancellation charge, $200 fee. Meta Muse >2M downloads.
- Restaurant Business 2026-09-10: Resy bans, reinstated; OpenTable partners w/ Muse etc.
- SFist 2026-11-10 (quoting Grub Street): Golden Steer co-owner: "AI bookings have highest likelihood of cancellation and most prone to errors"
- Digital Trends 2026-11-28 quoting Guardian: UK restaurants back to phone; Resy data: bots+brokers no-show 4x regular users.
- Conventional fix: deposits / card holds / no-show fees; platform approval of agents.
## Cancellation across orgs
- OpenRouter docs: cancel works only for streaming with supported providers; otherwise model continues and "billed for the complete response". https://openrouter.ai/docs/api_reference/streaming
- A2A spec CancelTask: attempt; success not guaranteed; no cost/liability field. https://a2a-protocol.org/latest/specification/
- Amex Intent Intelligence: no live integrations as of 2026-10-16 (DC360). Agent Purchase Protection not yet available.
- Nous 1,393 subagents ~ $19,300 ($25k incl follow-ups) — deliberate, reported as success, NOT a loss.

## Budget holders
- Mastercard Verifiable Intent constraints.md v0.1-draft 2026-02-18: "Payment networks MUST maintain stateful tracking of cumulative spend per L2 mandate pair" for budget. => solved on paper within ONE network. repo last pushed 2026-04-20.
- Stripe Projects: `stripe projects billing update --limit` monthly cap global or per provider (docs.stripe.com/cli/projects/billing.md).
- Ramp Agent Cards: single use, scoped merchant+amount. Token spend = visibility+alerts; need primary check on enforcement.
## Free riding
- arXiv 2605.30998v2 (2026-06-22): 5 flaw classes in x402; "resource-leakage ratios up to 100%" vs official SDKs and Thirdweb production; monthly txn volume "peaked in late 2025 and has since contracted"; x402scan 1,853 resource servers, agentic.market 767 (May 2026). Demonstrated not observed loss.
## KEY IDEA: pre-partitioning budget across rails is safe w/o coordination (cost = stranded money) -> kills "cross-rail atomic budget" as a safety gap.
## IDEA: exposure (contingent liabilities) vs spend: batch jobs (LiteLLM releases hold after submission), bookings w/ cancellation fees, cloud resources w/ delayed billing, orphans after stop.

## Genuine volume (best)
- arXiv 2607.12575 (2026-07-14): Base 280 days: 136.7M settlements, $44.12M; 21.2% fictitious, 63.78% internal to cluster; genuine between $187,861 (reaches a nameable service) and $20.26M (45.92% not provably manufactured). 25,163 catalogued resources -> 811 recipients, 624 ever settle, 249 ever earn >= $10; 52.09% of hosts return live challenge. Count reproducible for ~$355k gas.
## Paid & wrong
- teppi dev.to 2026-10-28 (vendor: sells delivery checks): paid 422 x402 endpoints /355 hosts 3,618 times (Aug 31–Oct 28). 69 wrong of 2,695 checked (2.6%); all 69 billed. 144 calls paid for nothing usable. research 10.1% wrong; market data .2%. Notes Amazon Bedrock AgentCore Payments (Coinbase+Stripe), Cloudflare capped wallets for agents.
- probe402 MCRI #001 Aug 2026 (vendor): 16,197 routes/1,768 hosts; "Paid delivery is the open question".
## ERC-8183 Draft (created 2026-02-25), still Draft: states Open/Funded/Submitted/Completed/Rejected/Expired. All-or-nothing: complete = full budget to provider; reject = full refund. Client may reject only in Open; once Funded only evaluator. No partial payment, no buyer cancel after funding.

## Consumer agent orders, Cyber Week 2026 (REAL volume, much larger than on-chain)
- Forter (vendor, fraud) 2026-12-01 blog: agentic orders 202x vs Cyber Week 2025; avg $224 vs $99; Muse 41%, ChatGPT 26%, Grok 19%, Instinct 8.9%; network GMV $11.7B. Live page (updated Dec 27): 205x; 84% of agentic orders went through store's own pages, 16% via protocol (week of Dec 21). Base not published by Forter on that page.
- ReFiBuy roundup 2026-12-04 (secondary; vendor): Forter 1.3% of orders on Black Friday; Stripe Link wallet for agents ~ $20M Black Friday-Cyber Monday (NYT reporters; Stripe chief economist says 3-month-old tech); Accertify: agent orders at 55% of retailers sampled but "well under 1%"; Salesforce $77.5B "influenced" not agent-placed; Kiri Masters: no shared definition. Amazon blocks Muse.
- => IMPORTANT: 84% bypass payment protocols => ACP/AP2/x402 controls don't see most real agent spending.
## AWS AgentCore payments (PREVIEW): session maxSpendAmount + TTL; checks before signing, deducts, rolls back on signing failure; enforced outside model. Only x402 payments in that session.

## Shared budget enforcers (against candidate A)
- Ramp AI Token Spend Mgmt launched 2026-07-16 (vendor): soft/hard limits by user, key, dept, company; "Router enforces them in real time on routed traffic"; paid annual platform fee based on AI spend; 1,300+ businesses, 100T+ tokens/mo. => BUYER EVIDENCE + kills "nobody enforces across providers". ramp.com/ai-cost-monitoring, ramp.com/blog/ai-token-spend-launch
- Verifiable Intent security-model §4.2: enforcement of count+budget cannot be done cryptographically; needs stateful tracking by payment network. Lookup by sd_hash. Explicit "VI does not define disputes".

## Stripe (opened 2026-12-28)
- Issuing for agents: request access/preview; cards w/ per-card + per-cardholder limits; real-time auth webhook (2 s) lets customer decide synchronously. docs.stripe.com/issuing/agents.md
- Spending controls doc: "Spending aggregation is done on a best-effort basis... delay up to 30 seconds"; over-capture (tips/fees) can exceed limit; cardholder limit applies across all their cards. docs.stripe.com/issuing/controls/spending-controls.md  => shared limit can be overrun by parallel agents within the lag; the fix = own atomic ledger behind the auth webhook (conventional).
- Link wallet for agents blog 2026-09-29: used by Muse, Grok Bot, Instinct; agentic purchases on Link +38x in a month; incremental authorization; purchase protection via Muse first (accidental damage, lost items, price drops, no-fee returns, return guarantees) — NOT "agent bought wrong thing" as such though intro says recourse if agent makes mistake; budgets w/o per-transaction approval still "plan to introduce".
- MPP: co-authored Stripe/Tempo; core scheme submitted to IETF; sessions = deposit in escrow + vouchers, unused returned at close; card min $0.50. docs mention no cancel/refund semantics that I saw.
- Stripe agreed to acquire OpenRouter Aug 19 2026 (reported >$7B). Stripe menu lists OpenRouter as product => closed? check. Also Metronome Jan 2026. => one company w/ cards + usage billing + LLM gateway + Projects cloud caps. STRONG competitor for cross-rail budget.
- ACP: latest 2026-04-17 (beta, deprecates 2026-01-30); delegate payment RFC draft: allowance reason one_time, max_amount, merchant-bound, expiry; Idempotency-Key required; "refund semantics" out of scope of delegate payment.

## Shared cap under simultaneous spending: what docs say (opened 2026-12-28)
- Cloudflare AI Gateway spend limits (now DEPRECATED in favour of Policies): "eventually consistent", cost recorded after completion; burst of concurrent requests can briefly exceed. developers.cloudflare.com/ai-gateway/features/spend-limits/
- Portkey now branded "Prisma AIRS AI Gateway" (Palo Alto) ; budget limits Enterprise only. (acquisition to verify)
- OpenAI spend limits: hard limit optional; enforcement not instantaneous (open page to verify).
- INSIGHT: overshoot by race is bounded by in-flight calls x cost; the big documented overruns (LiteLLM $217 vs $10; $764 vs $50) were uncovered path / stale cache, not races. No documented loss from a budget race found.
## THESIS IDEA (candidate C1): costliest observed cases came from COMMITMENTS, not payments: Tokyo booking w/ 100% cancel fee ($200); DN42 instances (hourly, billed later); orphan sub-agents (43% tokens after stop). Payment-layer caps see money only when it moves. Conventional analog = encumbrance accounting / open-to-buy / pre-trade exposure limits. Agent-specific residue: recognising from free text that an action creates a liability + its size.

## Cost prediction (opened)
- arXiv 2604.22750 v4 (2026-12-10): same task, most expensive run typically 2x cheapest (NOT 30x; that was an earlier version quoted in summaries); pre-execution prediction lets budget alerts avoid ~31% of cost; harness changes consumption several-fold.
- TokenCast arXiv 2609.35760 v3 (2026-12-22): >order of magnitude across runs on same task; forecasting during run; 21.3% fewer tokens than fixed budget in replay. => hold sizing is active research, competing.
- arXiv 2608.25399 (2026-08-26): one probe prices task within 36%.
## Liability rules
- hospitality.today 2026-11-18 (trade press): Visa Core Rules ed. 2026-10-24, rule 4.1.23.10 cardholder responsible for agent provider's actions; Citi says agent company; Amex Agent Purchase Protection announced Apr 14 still "coming soon"; no hotel dispute over agent booking documented yet; UK Treasury consultation closed Oct 6 2026; CFPB no guidance; Mastercard rules silent.
- FBT Gibbons 2026-05-05: Visa rules have express agentic provisions; Mastercard TPR silent.
## Anonymous Credit Tokens draft-schlesinger-cfrg-act-01: EXPIRED 2026-08-17 (individual draft): private spend from a balance w/ change; double-spend prevention. Single issuer.
## Project Deal (Anthropic, Dec 2025 run; 186 deals ~$4,000; 69 employees; humans exchanged goods). Project Swap (2026-09-24): 201 employees; asks "what happens when deal falls through" as open design question.

## Visa Core Rules, edition 24 Oct 2026 (PRIMARY, PDF opened) https://usa.visa.com/dam/VCOM/download/about-visa/visa-rules-public.pdf
- 4.1.23.10 (last updated Apr 2026): cardholder is responsible for agent provider's actions in an Agentic Transaction as if cardholder initiated it.
- 4.1.23.6: before completing, provider must get cardholder consent/ack for limited cancellation/refund policy, delayed charge or amended amount, and estimated authorization where final amount unknown. => card rules already address contingent liability (against C1).
- 4.1.23.2: provider must not aggregate multiple Agentic Transactions.
- 4.1.23.8: confirmation kept 120 days incl. date to cancel for guaranteed reservation.
- 4.1.23.4 provider must use only cardholder-defined criteria. No agent-specific budget counter found in grep.
## Portkey acquired by Palo Alto Networks: closed 2026-05-29 (PANW press).
## Ledger vendors w/ reservation: Formance, Blnk (vendor blogs, to verify) => off-the-shelf reserve/settle primitive.
## STOP DOESN'T STOP: cross vendor (search results; verify): Codex #70420 (13,000 credits after Goal Stop, Dec 2026), Cursor forum 170055, 171720, 172081, 171439; Claude Code #82104, #75314.

## STOP FAILURES (all opened 2026-12-28) — candidate "stop that reaches everything and closes the bill"
- Codex #70420 (filed 2026-12-23, incident Dec 13): Stop + Goal Stop repeatedly failed; ~13,000 purchased credits + weekly Pro 20x allowance in ~24h, no output. Follow-up Dec 24: OpenAI Support acknowledged some deductions posted after Stop; cause not established. Cost: at rate in #69617 (166 credits = $6.65 => $0.04) ≈ $520 [my arithmetic].
- Codex #69617 (filed 2026-12-20, incident Oct 26 with screen recordings): Stop at 60% allowance; fell to 34%; "stopped" task finished with a PRODUCTION DEPLOY + SERVICE RESTART. Balance went to -166 credits (-$6.65) w/ auto reload off.
- Codex #66065 (Dec 6): goal continuations after stop; commenter counted 321 turns w/o user messages in ~55 min (Dec 16).
- Claude Code #75314 (Jul 7): 10 background tasks 34+ h, ~1.08M tokens, no working cancel; closed not planned. #45250 (Apr 8): bg agents run after stop, ~US$70 (100,000 KRW); dup.
- Cursor forum 171720 (Sep 15), 170055 (Aug 31), 171439 (Sep 10-14): staff confirm Stop ends current turn but not background work, which wakes the agent; known issue; "Stop All" workaround; $3.66 charge for auto-resume, refund first refused then handled by ticket.

## KILL-SWITCH landscape (against stop candidate) — securitypointbreak.com 2026-11-06 (trade press, opened in full) https://securitypointbreak.com/2026/11/06/ai-agent-kill-switch-delegated-work/
- 7 vendors compared (AWS AgentCore, CrowdStrike Falcon Guardian, Google Gemini Ent. Agent Platform, Microsoft Entra Agent ID/Defender, Okta, ServiceNow AI Control Tower, Zscaler). None says it can reliably recall handed-off work; Zscaler claims containment for sub-agents. ServiceNow: delegated work keeps running because separate object/governance. Google: remote agents get an A2A cancel request and decide. No mention of COST after stop / what is owed.
- EU AI Act Art 14(4)(e) stop button -> high-risk Annex III obligations from 2 Dec 2027 (Omnibus Reg 2026/1744). Service Desk page opened (long); date via article + law firms (W&C 403).
- MCP spec 2026-07-28 cancellation: optional; server MAY ignore if request can't be cancelled; "fire and forget"; no cost terms. https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/cancellation
- Claude Code changelog: >=8 stop-related fixes in 2.1.330–2.1.354 => vendors fix it as bugs.
- Forbes CrowdStrike article 403.
- WebSearch quota exhausted (resets 5pm ET). Continue w/ fetch.py on direct URLs. DISCLOSE in report.
