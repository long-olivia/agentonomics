# Track 5 working notes

## Opened & confirmed
- CSA 2026-11-19 "Five Days, Four Platforms" https://labs.cloudsecurityalliance.org/research/csa-research-note-correlated-outages-ai-platform-concentrati/ — M365 Nov 12-13 2026 (~24h) broke Copilot, Anthropic M365 connector, OpenAI M365 connector. Model diversity no help at data layer. Skipped scheduled runs. None of the controls novel (they say so).
- status.claude.com/incidents/sqn3fg1l96dl PRIMARY Nov 12-13 M365 connector failing "because of a Microsoft 365 service incident", 16:03 UTC 12 Nov -> 16:40 UTC 13 Nov
- status.claude.com/incidents/34wq7gxnxvvm PRIMARY Nov 13 13:09-15:38; scheduled tasks >2h late, some skipped
- status.claude.com/incidents/461yvfrzpwtt PRIMARY Sep 3 2026 13:26-16:23 UTC, no cause disclosed
- status.claude.com/incidents/5dvcj03m4d57 PRIMARY Jan 23 2026: invalid signature in thinking block; mitigation "not mix Claude API traffic between Bedrock, Vertex, api.anthropic.com. Each platform fully operational independently" ==> redundancy itself broke
- CSA 2026-09-09 v1.1 "One Data Center, Two AI Rivals" — Azure theory debunked; Memphis plausible not confirmed. Claude + Grok share Colossus 1 (Anthropic lease). No provider has PM.
- Engadget 2026-09-03 SpaceXAI apology to "impacted compute partners" (Memphis)
- Anthropic 2026-05-06 https://www.anthropic.com/news/higher-limits-spacex PRIMARY all Colossus 1 capacity, 300MW, 220k GPUs
- Simon Willison quoting S-1 2026-05-20: $1.25B/month through May 2029, terminable by either party on 90 days' notice. (need SEC primary)
- InfoWorld 2026-09-18 Linthicum (opinion) says Azure East US caused — CONTRADICTED by CSA 9/9, Info-Tech 9/4, CircleID
- Info-Tech 2026-09-04: overlapping not common; retries/traffic shifting may have loaded alternatives; long-running agent failure = minutes of work, partial changes
- EBA/ESAs 2026-12-16: 19 CTPPs. Need list PDF.
- Insurance Journal/Reuters 2026-12-21: AI harder to predict risks for insurers in 2027.
- LiteLLM PRIMARY https://docs.litellm.ai/blog/security-update-march-2026: 1.82.7/1.82.8 live ~40 min from 10:39 UTC 24 Mar 2026; origin Trivy dependency in CI
- TechCrunch 2026-03-31 Mercor "one of thousands"; TechCrunch 04-09 Meta paused contracts; SIA 04-13 six class actions >$5M each; Meta pause confirmed by source
- Anthropic 2026-06-12 https://www.anthropic.com/news/fable-mythos-access PRIMARY: export control directive; disabled Fable 5 and Mythos 5 for ALL customers, received 5:21pm ET same day. Restored ~Jul 1.
- LiteLLM discussion #31973 (Jul 2 2026): adaptive router mixing Anthropic+other: multi-turn thinking block errors despite modify_params/drop_params. Unanswered.
- LiteLLM issue #27946 (May 14 2026; fixed Aug 24 2026 PR 37953): Anthropic->OpenAI conversion drops reasoning_content; breaks multi-turn
- My count: 406 incidents posted on Claude status page in 2026 (history.json, 28 Dec). Last 50 (Sep 3-Dec 27): 12 name an external party; 0 have a postmortem.

## After compaction, 2026-12-28 (opened and confirmed)
- FAR 52.204-30 PRIMARY acquisition.gov: reasonable inquiry = info in the entity's possession; excludes audit. SAM check every 3 months; report 3 business days; 10 days follow-up; flow-down to all subcontracts.
- Mayer Brown 2026-07-15: DoW contractors get inconsistent certs on Anthropic non-use; questionnaires reach sub-tier vendors and embedded use; some primes ask for verified absence after audit; False Statements Act cited.
- Clark Hill 2026-10-01: DC Circuit Sept 25 2026 upheld FASCSA exclusion of Anthropic.
- CSA 2026-10-22 provenance note: 3 DeepSeek orders (DHS/DoW/DNI) different scope; evidence table; behavioural fingerprinting research-grade; build-time lineage cannot be reconstructed.
- DataGrail (vendor) 2026-05-27: 2,400 vendors that advertise AI, 63.6% do not disclose third-party AI subprocessor in legal docs; cross-checked with product docs, GitHub, API connections. IAPP 2026-07-22 covers.
- UpGuard 2025-03-12 (vendor): 250 vendors, 147 public subprocessor pages; 36% list OpenAI, 9% Anthropic.
- Snyk via HelpNet 2026-08-05 (vendor): 3,044 enterprises; nearly half of AI users have no declared model in repos, use through third-party packages/services.
- VentureBeat Pulse June 2026, n=145 self-selected: 51% hybrid + 16% moving off closed; 10% automated monitoring; 25% hit by loop bill; 25% vendor opacity barrier.
- NeurIPS 2026 ws "Three Agents Are Not Three Verifiers": trio fails together 17.0% vs 3.0% independent; panel of six 8.5%; routing disagreements to pytest: accept 8.5% wrong/78.9% right vs 13.6/45.1 to another model.
- arXiv 2605.29800: 9 judges ~2 effective votes. 2609.22512: 10 judges = 3.5; r=0.21. 2506.07962: agree 60% when both wrong (Helm; random 1/3).
- arXiv 2611.28341: 4 agents, 2,100 faulted runs, 6-26% confident fabrication; monitor cuts 17.3 to 10.8. WiML 179495: explicit errors <=1.2% dishonest; ok-without-value up to 45.3%; status report 14.10->0.87 (one model gemini-2.5-flash). arXiv 2610.10062: 91.3% notice explicit error, 58.8% plausible wrong value, 26.8% false alarm.
- Google May 2025 dated endpoint redirect: forum thread + The Register 2025-05-08.
- Anthropic postmortems: Sep 17 2025 (16% of Sonnet 4 requests worst hour; ~30% Claude Code users) ; Apr 23 2026 (three changes in Claude Code, Agent SDK, Cowork; API not affected; over a month to resolve).
- dev.to Gad Ofir 2026-07-25: DeepSeek retired names; primary, chat and fallback all same vendor/key; fallback failed with identical error; ~26 min fix; small platform. GitLab runbook: failover of same Claude model between Vertex, Bedrock, Anthropic API.
- Cloudflare 2025-06-12: Workers KV third-party cloud; 2h28m; 90.22% KV requests failing.
- G7 SBOM for AI: autonomy/agentic considered, deliberately left out as separate element; SBOM alone not sufficient. System data usage example mentions external APIs, multi-agent protocols.
- Insurance: Insurance Journal 2026-12-07 (Lyons): ISO CG4047/4048/3508 Jan 2026; Berkley absolute exclusion; no court yet; Armilla/Munich Re aiSure affirmative.
- CSA 2026-12-04 supervisors: ESRB/2026/3 25 Jun 2026; found no documented AI-provider failure causing correlated disruption across financial institutions (strong contradictory evidence).
