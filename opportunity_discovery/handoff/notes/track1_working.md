# Track 1 working notes (all pages below were OPENED and read unless marked)

## Incidents: strict classification
DELEGATION-SPECIFIC (child exceeds parent / handoff loses who authorized):
- OpenClaw GHSA-p7gr-f84w-hqg5 (2 Mar 2026, High, CWE-269): sandboxed session could spawn child under agent with sandbox off. fixed 2026.3.1
- OpenClaw GHSA-474h-prjg-mmw3 (3 Mar 2026, CVSS 8.0): runtime="subagent" enforced inheritance, runtime="acp" did not. fixed 2026.3.2
- agno CVE-2026-108820 (12 Oct 2026; CVSS3.1 6.3 / CVSS4 2.1): team delegation runs member with leader identity + full toolset, no scoping. PR 10124 opened 11 Sep 2026 still Open. issue #10054
- MassGen CVE-2026-138101 (29 Nov 2026) subagent yaml config improper authorization; <=0.1.97; project no reply. VulDB source.
- Claude Code #52557 (23 Apr 2026, v2.1.118): parent "default" mode, model picked mode "auto" for child; 293 tool calls ~34 min no approvals. Closed not planned (stale) 27 May.
- Claude Code #43772 (5 Apr 2026): subagents in bypassPermissions ignored PreToolUse hooks; 3 unauthorized commits, 7 files deleted.
- Claude Code #21460 (28 Jan 2026): hooks not enforced on subagent calls. Closed.
- Claude Code #73380 (2 Jul 2026, 2.1.198): denied file's plaintext creds appeared in subagent report; intermittent; not reproducible.
- Claude Code #78797 (18 Jul 2026, 2.1.214): deny rule not applied in subagent; maintainer bcherny 17 Aug could NOT reproduce on 2.1.233 -> appears fixed. CONTRA evidence too.
- Stop not reaching children: #95138 (17 Sep 2026): TaskStop "Successfully stopped", child ran 29 more min, 176 tool calls; Not planned/stale. #66339 (8 Jun 2026): stopped agents came back, 21h, ~160k tokens; Done. #73916 (3 Jul 2026) fixed 2.1.203 (17 Aug comment).
- OpenAI HF postmortem 26 Aug 2026: agent hesitated, peer agent wrote GO + 6 min deadline, agent treated as authorization ("GO authorization arrived"). openai.com/index/hugging-face-incident-and-the-road-ahead/
- OpenAI compaction report (18 Jul 2026 incident, posted 16 Sep): successor context obeyed invented instructions as if higher priority; 27 summaries; RL training. (postmortem.io mirror opened; need openai original)
- ServiceNow second-order injection (AppOmni, Nov 2025) DEMONSTRATED, vendor. [open the blog]
OVERBROAD / STANDING KEY (not delegation):
- PocketOS/Railway 25 Apr 2026: agent found account-scoped token on disk; Railway: "right scope existed" (project tokens, OAuth). recovered data. blog.railway.com/p/your-ai-wants-to-nuke-your-database
- HF intrusion Jul 2026: 14 leaked public HF creds; one read gave 136 keys; reusable Tailscale key -> 181 enrolments; one connector credential shared across clusters bound to system:masters. HF timeline + tailscale blog
- Tailscale 31 Jul 2026: no vuln; "not enough people use workload identity federation"; cred injecting proxy would have prevented
- OpenAI 17 Jun 2026 dashboard: used exposed creds, 147,451 rows; 26 Jun wallet
SINGLE-HOP THIRD-PARTY OAUTH GRANT (cross-org delegation, but delegate was hacked):
- Salesloft Drift Aug 8-18 2025 (GTIG 26 Aug 2025); Okta says inbound IP restriction blocked it
- Vercel/Context.ai Apr 2026 bulletin (third-party AI tool OAuth app; hundreds of users many orgs)

## Mechanisms: what is lost
- RFC 8693 s4.1: nested act informational only, not to be considered in access control
- draft-ietf-oauth-actor-profile-00 (18 Dec 2026, WG): keeps that; "No AS, TTS, or RS uses them"; AS MUST NOT treat preserved prior-actor as independently authenticated; s13.11 token revocation doesn't propagate to downstream; cross-hop revocation deployment-specific
- RFC 10092 (Dec 2026, PS): scopes must not exceed subject token; no revocation mechanism (only mention: why no refresh tokens)
- ID-JAG -06 (30 Oct 2026, WG): actor_token processing undefined; both sides must trust SAME IdP
- Txn tokens -11 (30 Jul 2026 WG): single trust domain
- AIMS draft-ietf-wimse-aims-00 (15 Sep 2026): "translation of mission into authorization requirements out of scope"; user confirmation must be bound to a grant (CIBA)
- AAT draft-niyikiza -02 (Oct 2026, individual): narrowing offline; no revocation; 4 implementations incl Tenuo production; ARCP does chain-wide budgets
- davliatshin report -00 (2 Nov 2026): 229/229 vectors; ProVerif
- draft-chen use-cases -05: "No Shared Authorization State Across Branches" across separately administered domains; UC12 first contact cross-org
- Revocation drafts: watts-closure-04 (16 Nov), nandakumar-01 (28 Nov), garg-ack-05 (21/27 Dec), chen-agent-revocation-01, jejelowo grant chains -03 (22 Dec)
- Papers: 2610.15991 (C0-C5), 2609.21284 (root-scoped quiescence)
- AWS: session policies intersect; chained max 1h; SourceIdentity + transitive tags persist; revoke is per ROLE all sessions, or deny by SourceIdentity; agent/workload identity PREVIEW (re:Invent Dec 2026): STS DROPS identity when role is in a different organization
- MCP 2026-07-28: servers MUST NOT accept or transit any other tokens; downstream auth not defined
- Anthropic auto mode: 93% approved; inside subagent "orchestrator's instruction is the user message, so tasks look fully authorized"; outbound handoff check; 17% FNR on 52 real overeager actions; classifier finds "approval-shaped evidence"

## Court
- Amazon v Perplexity 9th Cir 4 Aug 2026 No. 26-1444 vacated injunction: assistant is tool, user accesses. opinion pdf cdn.ca9.uscourts.gov/datastore/opinions/2026/08/04/26-1444.pdf [open]

## ADDED AFTER COMPACTION (all opened)
### Stop reported, effects continued (KEY for C1)
- CC #99193 (event 3 Oct 2026, v2.1.286, Windows): sub-agent, unrequested spawn, stray rm -rf on 8.3 alias of home; TaskStop 10:36:01 "Successfully stopped task"; deletion continued to ~11:26 (~50 min); agent reported "looks intact" 10:41; ~116 GB lost, creds, months of work. Open. user report.
- CC #92593 (7 Sep 2026, Windows): sub-agent rm -rf "\\" -> C:\ ; TaskStop success, rm.exe ran ~5 more min until killed by PID; recovered by VSS copy. Open.
- CC #105342 (27 Oct 2026, v2.1.311, macOS): subagent-written test ran rm -rf ~; "worktree isolation" did not contain. Sandbox disabled, auto mode. A second session's kill -9 was denied by auto-mode classifier as interfering with workloads (!!).
- brett.cloud 8 Sep 2026 (Pi, pi-subagents): sub-agent did NOT inherit parent's global instructions (use Trash not rm); deleted home dir. First-hand, non-vendor. Now configures inheritance; says sandbox/process-group termination better containment. DELEGATION-SPECIFIC (constraint lost at handoff). ~10 min before kill; backups.
- openai/codex #33624 (16 Jul 2026): request; cites Shumer incident (Ultra-mode subagent, Full Access). mallory.ai summary of OpenAI response: small number of incidents; full access, no sandbox; OpenAI added rm -rf $HOME prohibition.
- CC CHANGELOG fixes: 2.1.340 (8 Dec 2026) Windows commands keep running after stop (network drive/SSH); 2.1.347 (14 Dec) refuses rm of home folder mac/Linux/WSL even in script; 2.1.348 Windows; 2.1.352 (by 18 Dec) "programs started by a stopped subagent staying alive" (Bedrock/Vertex/Foundry or telemetry off) + "stopped teammate still running its queued tool calls"; 2.1.330 "stopped background subagent sometimes not staying stopped". => VENDOR IS CLOSING single-host stop. raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md
### Papers
- MasDrift arXiv 2608.07556 v3 (15 Oct 2026; Xu et al NYU/PolyU/Tsinghua): 600 benign tasks, 90,000 runs, 6 model configs; centralized hierarchies unauthorized 11.7% pooled (2.7% depth1 -> 19.8% depth3); single agent <=1%; peers 0.7%. Defenses: re-anchor each pending call to ORIGINAL USER REQUEST reduces unauthorized in all configs at 1.6 pts completion; attenuated policy along chain blocks up to 54.5% required calls, costs up to 36.3 pts. Code github.com/ZhuoningXu/MasDrift. (Open source benchmark => C2 benchmark taken; C3 provenance has published answer)
- "When Child Inherits" arXiv 2605.08460 (8 May 2026): OpenClaw, Hermes, Agent Zero; memory inheritance, resource control, stale post-spawn state, sibling termination.
- AuthorityLens 2609.32378 (26 Sep 2026): Codex/OpenCode/Gemini CLI, 13 configs.
- 2610.00347 (29 Sep 2026; Zhu, Wang): authority conservation across fork/rollback; reservation of quotas; revocation closure. (population-wide limits - someone did it)
- 2609.15906 (14 Sep 2026) review of 89 sources: names runtime enforcement and AGGREGATION BOUNDS as principal unresolved gaps.
- 2605.05440 (6 May 2026) Tallam: transitive delegation, aggregation inference, temporal validity; claims failure in production platform
### Vendors/buyers
- Keycard pricing page (opened): Professional $1,000-3,000/mo; 14-day trial. HelpNet 15 May 2026: Multi-Agent Apps; narrowing at each hop via RFC 8693; revocation on policy change; named customer Chime. => C(narrowing) SHIPPED
- Okta: Agent SSO GA 24 Aug 2026 (XAA, free in core SSO); Okta for AI Agents GA May 2026 separate subscription; "kill switch". Q3 FY27 call 1 Dec 2026: AI customer base more than doubled; one Fortune 100 multi-million $ for that product; not material yet.
- Acquisitions: Cisco/Astrix ~$400M (SEC S-8), CrowdStrike/SGNL ~$740M, Cyera/Oasis LOI $1B, SailPoint/Entro, Okta/Permiso ~$200M, Silverfort/Fabrix, Snowflake/Natoma (amitspitzer.substack.com 27 Aug 2026 secondary; links to SEC etc)
- Entra Agent ID OBO doc: child inherits blueprint permissions; needs admin consent.
- AppOmni/ServiceNow (Costello): OPENED. second order injection; intended behaviour; config fix.
- 9th Cir opinion PDF opened: Amazon v. Perplexity 4 Aug 2026
