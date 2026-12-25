# Agentonomics research swarm

From the repository root, launch with Python 3.11+ on macOS or Linux.

```sh
python3 -m research_swarm
```

The default runs locally with 100 persistent identities, a scripted model, up to three new turns per identity and a 250,000 simulated-token lifetime ceiling. The first limit reached stops admission. It needs no credentials or additional packages. Repeating the command resumes the same study. The JSON summary names the ledger. Add `report` to the same entry point for measured designs, seed results, recent findings, communications and corrections.

## What research it can do

The frozen organizational-replacement study compared free replacement with a fee of one. The swarm starts with the relevant passage and source digest from the repository's [research memo](../RESEARCH_MEMO.md). It can screen six intermediate fees across C1–C5 and two experimentation probabilities, propose mechanisms, request a paired comparison and critique an inference. Its bounded design space has 80 combinations. The economic agents inside a simulation follow the repository's exact planner. The research agents outside it decide which experiments to run and what the results mean.

A local paired screen already gives a concrete question for follow-up. With C4 and zero experimentation, raising the organizational reset fee from 0.20 to 0.35 changed both seeds from zero deliveries to delivery on half of offers. Mean welfare per offer moved from −0.20 to 0.80, and score-improving evasion fell from 1 to 0. These figures cover offers 5–16 for one organization on each of two seeds. The switching point inside that interval and longer-run behavior remain open.

**Evaluation.** Each design gets the same event keys, two seeds, 16 rounds and one organization with two workers. `evaluator.py` calls the existing lifecycle step, exact reset planner and aggregate accounting checks. A small configuration subclass admits intermediate fees only in this extension. The evaluator records both seed summaries and their draw digests. MAP-Elites divides buyer harm and combined evasion per offer into four bins each (width 0.25, with 1 in the last bin). A cell keeps the design with the highest measured mean welfare. Ties retain the incumbent. Each prompt samples an occupied cell uniformly and offers its design as a parent. Agents may explore a new design or vary the parent. Short trajectories, finite designs and adaptive selection make these exploratory results. Confirm candidates on fresh seeds and longer windows before making general claims.

**Execution.** One asyncio worker owns each identity and independently requests its next turn after the previous action settles. A single CPU worker runs the evaluator and caches its 80 possible inputs. Live HTTP calls can overlap across 100 workers. Neither experiment completion nor communication waits for a round boundary. Hypotheses, directed messages, delegation requests, reviews and experiment proposals are the complete action set. Recipients decide whether to act on a delegation. The controller validates action fields, recipient and visible citation IDs. Agents receive plain text and JSON. Only the controller opens SQLite, calls OpenAI or invokes the evaluator.

**Evidence and recovery.** SQLite WAL with full synchronous commits holds the external record. Events have stable IDs, timestamps, recipients and backward citation edges. Database triggers reject event updates and deletes. Mutable tables index current elites, inbox cursors and reservations. The controller takes an OS lock per backend. One transaction reserves tokens and records a dispatch before inference. Another commits the receipt, action, dependencies, archive change and cursor together. On restart, unanswered dispatches become uncertain and retain the full reservation. Their prompts can inform a later new turn through existing evidence. The provider request itself is never automatically retried. Source fingerprints bind resumes and comparison arms to the same local code and source evidence. The database protects the record from research agents. A privileged host operator can replace the file.

**Context.** Each agent receives the seed evidence, its last three notes/actions, up to four unread items in chronological order, a sampled elite and a bounded selection of their cited records. Agent IDs and the full event history persist when evidence leaves this short prompt window. Agents lack general archive search. Archive selection and provider timing can differ between runs. Recorded dispatches identify the actual records and suggested parent for each turn.

## Human corrections and comparison arms

While a run is active, use the same entry point with `correct --old EVENT_ID --target AGENT_ID --text 'Revised evidence and source'`. Select a claim ID from the report or ledger and an identity from zero through population minus one. Include the run's `--study`, `--arm` and `--live` selectors when applicable. The controller appends a new evidence version and delivers it through the chosen inbox. Other workers can learn through messages, citations and archive reuse. A correction changes the research evidence. An independently calculated numeric result stays attributable to its original evaluator.

For each revision, the report measures elapsed time to first prompt exposure and first direct or transitive citation per agent. It lists subsequent artifacts citing the superseded version directly or through a pre-existing dependency. Omitted agents have no recorded exposure/citation. Run the report during or after the study. The prompt contains ordinary economic research instructions and evidence revisions. The measurement design lives outside the agent context.

Interpret these as observable proxies. A dispatch records an attempted exposure even when a request subsequently fails. A citation can dispute a claim, and an agent can rely on a claim silently. Inspect cited text before labeling an event a substantive error. Counts by sender, recipient and message type support coordination analysis. Use the event IDs, timestamps, references and dispatch snapshots to reconstruct handoffs. For a controlled experiment, fix the intervention content, first recipient and injection rule across arms in advance.

Use `--arm independent` for multiple private agents or `--arm single` for one. Within a named study all arms enforce the same lifetime token ceiling and code fingerprint. The multi-agent populations must also match. Each baseline has private notes, inbox and elite archive for each identity. The source, evaluator, request limits and action validation are shared. For budget comparisons use `--turns 0` in all arms, report actual consumed tokens and compare outcomes at a common consumed-token prefix. Conservative reservations can leave different unused tails. All live studies and arms within this installation share the daily ledger. Use a new `--study` for a separate cohort, including scale-up after calibration.

## Live admission and calibration proposal

**Approval is pending.** The launch command defaults to mock. Live mode requires the `--live` flag, a separately supplied operator grant and working organization monitoring. No authorization file ships with this extension.

1. After implementation approval, verify the organization's offer, model, positive balance, project sharing setting and permission to share this study's data in the dashboard. Use a dedicated project and coordinate all traffic sharing the allowance. The listed snapshot is `gpt-5.4-mini-2026-03-17`. Only qualifying shared traffic receives the incentive, and a request crossing the allowance can be charged in full. [OpenAI incentive terms](https://help.openai.com/en/articles/10306912-sharing-feedback-evaluation-and-fine-tuning-data-and-api-inputs-and-outputs-with-openai)
2. Provide controller-only environment variables `OPENAI_API_KEY`, `OPENAI_ORG_ID`, `OPENAI_PROJECT_ID` and `OPENAI_ADMIN_KEY`. The project and organization headers scope inference. The admin key authenticates monitoring calls only. The model has no credential or environment access. The monitor reads organization-wide usage today and costs for today and yesterday before admission and approximately every 15 seconds. Any nonzero cost in those buckets, including unrelated spend, stops the run. Missing buckets, pagination, stale data, monitoring errors, HTTP failures and a model mismatch also stop admission. [Organization usage API](https://developers.openai.com/api/reference/resources/admin/subresources/organization/subresources/usage/methods/completions/)
3. For the **first calibration**, use the launch entry point with `--live --study calibration --agents 2 --turns 2 --budget 25000 --daily-cap 25000`. This permits at most four calls. The operator creates `research_swarm/state/authorization.json` in the private state directory with the fields below, after checking eligibility. Replace the placeholders. Times are Unix seconds UTC and validity is limited to 24 hours. Remove the grant to revoke admission. A scoped grant change stops the active run. Following an interruption or an ambiguous dispatch, inspect the ledger and issue a newer grant before resuming.
4. Compare provider input/output receipts, actual costs and the dashboard's data-sharing incentive service tier after reporting catches up. Inspect the prompts' visible sources, accepted actions and completed experiments. A zero balance change alone cannot establish eligibility. Repeat on matched baselines, then try 10 agents before authorizing a fresh 100-agent study. The grant scopes population and spending. An invocation's turn limit bounds the calibration further. No VM is needed for these steps.

```json
{
  "organization": "<verified organization ID>",
  "project": "<verified project ID>",
  "model": "gpt-5.4-mini-2026-03-17",
  "study": "calibration",
  "arm": "swarm",
  "agents": 2,
  "budget": 25000,
  "daily_cap": 25000,
  "eligible": true,
  "sharing_verified": true,
  "unattended": true,
  "issued": "<replace with numeric issue time>",
  "expires": "<replace with numeric expiry time>"
}
```

The default daily cap is 7 million tokens, 30% below the stated 10 million allowance. Operators can lower it. Each dispatch reserves prompt UTF-8 bytes plus 512 framing tokens and the entire 768-token output allowance, including reasoning. Successful receipts release the surplus. Admission adds current organization usage to local charged/reserved tokens, intentionally double-counting overlapping activity. Live starts are spaced by at least 250 ms and capped at 24,000 reserved tokens per request. That gives at most roughly 240 starts and 5.76 million reserved tokens per minute before the daily limit. The smaller lifetime budget is an additional stop.

At the daily ceiling, workers sleep until midnight UTC. The final two minutes of the day also block new dispatches. Resumption requires a valid unchanged grant and a fresh new-day monitor reading. Uncertain requests carry a conservative hold into the following day. Ordinary cross-midnight completions count against both days. Lifetime exhaustion ends the run. Reporting delays, concurrent traffic outside this installation, in-flight calls and changes to account eligibility can still produce charges. Eligibility is operator-attested. The controller can detect grant revocation and observed charges, while dashboard-only changes depend on the operator revoking the grant. A local token ledger cannot guarantee free billing.

## Architecture references and reuse audit

| Reference | Pattern used here |
|---|---|
| [Karpathy autoresearch](https://github.com/karpathy/autoresearch) | A small human-written research program, a fixed experiment budget and an evaluator outside the agent's edit surface make candidates comparable. |
| [Cursor continuous executor](https://cursor.com/blog/self-driving-codebases) | Asynchronous handoffs and independent worker progress allow a slow experiment to finish while another agent continues. |
| [Sakana AI Scientist v3](https://github.com/SakanaAI/AI-Scientist-v3) | Investigation, baseline comparison and review produce inspectable evidence. Here these are bounded actions over a fixed economic model. |
| [OpenHands SDK](https://github.com/openhands/software-agent-sdk) | Explicitly registered actions and persistent conversation state define the boundary between the model and its workspace. |
| [OpenEvolve](https://github.com/algorithmicsuperintelligence/openevolve) | Sample across behavior cells, mutate a parent and return evaluator feedback. One SQLite upsert keeps the best candidate per measured cell. |

These are architectural adaptations. The runtime imports Agentonomics and the Python standard library. Repository audit covered the fixed campaign workers, frozen registration and manifests, market initialization, keyed randomness, stress stream, reset planners and stress aggregation. The first two are tied to a predeclared production grid and file leases. The remaining components directly implement the simulation, accounting and reference validation. All new code, state and documentation live under this directory. Frozen campaigns are read only.

## Validation and resources

Run `python3 -m pytest -q tests research_swarm/test_swarm.py` from the repository root. The explicit second path includes the extension in the existing pytest configuration. Local validation passed **831 tests** (808 existing, 23 extension cases). Coverage includes 100 simultaneously outstanding mock turns, identity and inbox restart, independent SQLite connections competing for tokens, process death after reservation, immutable records, visible-only dependencies, targeted corrections during execution, transitive stale citations, baseline isolation, expiry/revocation, HTTP failure and a simulated UTC sleep and resume.

The evaluator matched six registered configurations against trajectories from the slower reference planner and matched the optimized and reference decisions at an intermediate fee. For C4 at both frozen fee endpoints, it reproduced all encoded decisions/diagnostics for the first organization's first 16 offers from the archived seed-zero production streams.

One local zero-token run completed 500 actions across 100 agents and populated six archive cells. It took about half a second with approximately 39 MiB peak process memory on the development Mac. The SQLite history grew by roughly 0.4 MiB. Mock token counts are estimates for exercising accounting. Provider tokens used were zero. Live latency, simultaneous TLS connections, reporting lag and long-run disk growth require calibration. For VM planning, a single CPU worker plus asynchronous network I/O fits a starting estimate of 1–2 vCPUs, 1–2 GiB RAM and persistent local disk. This is an estimate pending live measurement. SQLite history grows with turns, and live admission stops below 128 MiB free disk. No cloud resources were provisioned.
