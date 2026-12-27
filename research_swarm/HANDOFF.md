# Agentonomics handoff to Claude Code

For current cross-project status, use the [study register](../STUDIES.md) and [morning handoff](../MORNING_HANDOFF.md). The dated notes below describe their own versions and authorization windows.

> **Status update, December 26, 2026 UTC.** The hidden-profile study is closed: both runs produced zero messages, so degradation is undefined ([report](../contagion_interdependence/HIDDEN_PROFILE_REPORT.md)). Current work is the persistent research organization in [continuous_swarm/](../continuous_swarm/README.md), whose one live smoke test is finished ([close-out](../continuous_swarm/records/cswarm-smoke-1/CLOSEOUT.md)). A three-model comparison is prepared to find out why agents never message each other ([audit](../continuous_swarm/COMMUNICATION_AUDIT.md)). All three arms finished on December 26 UTC ([results](../continuous_swarm/DIAGNOSTIC_RESULTS.md)); the hidden-profile `mini-1` run at high effort also finished ([results](../hidden_profile_effort/MINI1_RESULTS.md)); the order and date changed twice ([deviation](../continuous_swarm/DEVIATION_DIAG_ORDER.md)). Arm C exposed a limit on reading results. It is fixed in a separate package, [continuous_swarm_v2/](../continuous_swarm_v2/README.md), tested offline only; its multi-day GPT-5.4 run is [prepared](../continuous_swarm_v2/EXPLORE.md) but not authorized. A [mini run](../continuous_swarm_v2/MINI.md) with the same version was started by the owner and paused at the daily budget on December 26 UTC, after 40 steps and 273,534 of 1,200,000 tokens ([interim reading](../continuous_swarm_v2/records/cswarm-v2-mini-1-day1/READING.md)); leave it unchanged. The next experiment, an economy of compute credits, is built, tested offline and frozen ([protocol](../compute_economy/PROTOCOL.md), [feasibility and commands](../compute_economy/FEASIBILITY.md)). Its trade pilot and control are not authorized. An [interim analysis](../continuous_swarm_v2/INTERIM_PLAN.md) is set for its first daily pause, and was already applied to the three arms ([results](../continuous_swarm_v2/arms/RESULTS.md)). Do not edit `continuous_swarm/`: version 2 and the hidden-profile runs depend on its exact code. The remaining [hidden-profile runs](../hidden_profile_effort/PROTOCOL.md) and the 2M run are not authorized, and the proposed [accounting policy](../continuous_swarm/ACCOUNTING_POLICY.md) is not active.

> **Status update, 2026-12-25 (Claude Code takeover).** The response-trace gap described under *Trace acceptance* below is closed offline (`investigator/trace.py`, `responses`/`validations` tables in `work.py`). The workflow fingerprint is now `c101b1be708983cf8b1c858c28657889a9c7c854f474e6322e9a742dc3049fd5` and both manifests were regenerated; `live.py` and the legacy fingerprint are unchanged. The full suite passes 885 tests and five subtests, including the confirmation-panel tests. The public README moved to [IMPLEMENTATION.md](../IMPLEMENTATION.md); the root [README](../README.md) is now a research overview and [AGENTS.md](../AGENTS.md) holds coding-agent rules. Live operation is still **not authorized**.

> **Predeclared before either live study (2026-12-25).** The held-out confirmation panel (seeds 10000–10099, which investigators cannot submit), its decision rules and the blinded scoring rubric are frozen in [CONFIRMATION_PROTOCOL.md](calibration-200/CONFIRMATION_PROTOCOL.md), [RUBRIC.md](calibration-200/RUBRIC.md) and [confirmation_panel.json](calibration-200/confirmation_panel.json). They are hash-locked by [SHA256SUMS](calibration-200/SHA256SUMS) and checked by `python3 -m research_swarm.confirmation verify`. The common consumed-token prefix is defined in a separate dated convention, [ANALYSIS_CONVENTION_PREFIX.md](calibration-200/ANALYSIS_CONVENTION_PREFIX.md), recorded before either campaign. It is not part of the frozen hash set. The operator procedure is in [RUNBOOK.md](calibration-200/RUNBOOK.md). The runner sits outside the workflow fingerprint, so the authorized investigator version is unchanged. Per-call spend-monitoring readings are not persisted. The owner accepted this as a documented limitation, not a blocker, provided every existing billing safeguard stays operational.

**Start here.** The immediate task is an offline readiness review for a two-condition, up-to-200-call calibration. Preparing this handoff did not authorize inference, billing API calls, a grant, cloud deployment or publication. The owner must separately authorize live operation. The 16-call suggestion in older documents is superseded by the design below.

**Research standard.** Measure useful, independently checkable knowledge per provider token. Investigators may disagree, publish a null, release work, propose a different mechanism or wait. A useful calibration can finish with zero supported findings. Action quotas, a scripted research sequence and counts of reviews or occupied cells would obscure the question.

## Why this repository exists

Can autonomous organizations trust one another across marketplaces when the worker who earned a reputation can migrate or be replaced? Agentonomics models funding, delivery, strategic withholding, reputational evidence and the price of a fresh identity. Its frozen campaigns comprise 8,000 primary trajectories, 12,400 new sensitivity trajectories, 2,000 organizational-replacement trajectories and 1,000 worker-pulse trajectories. Reused baseline seeds and overlapping panels do not increase the number of independent replications. [Research memo](../RESEARCH_MEMO.md) · [Specification](../SPECIFICATION.md)

Portable worker reputation showed no supported primary improvement over local records. Under particular incentives, organizational memory resists cheap **worker** whitewashing. Free **organizational** replacement restores newcomer funding while retiring all worker aliases. With fee zero, C4/C5 reset each measured offer, delivered nothing and produced buyer harm of one per offer. At fee one the optimizer chose no organizational resets and measured outcomes matched baseline. A worker pulse briefly improved local-record throughput. Noise, entry beliefs, horizon and fees can change the ordering. The model assumes fixed prices, exogenous matching and a finite-horizon planner. These findings neither establish universal fee thresholds nor measure real organizations or LLM cooperation. See the memo for inference conventions, including zero-variance contrasts.

The second research layer follows real *investigators* as they generate evidence and depend on one another's claims. Can a correction reach the people using an obsolete result? Can a conclusion survive a handoff with its units, population, comparator and uncertainty intact? Receiving a correction, citing it and repairing a downstream decision are different observations. Longer term, study commitments against shared resources, feedback latency and institutional design, including ordinary deterministic mechanisms as baselines. The 80 reset configurations are an inexpensive diagnostic for testing the research workflow. A script can exhaust them.

| Architectural source | Intended borrowing |
|---|---|
| [Karpathy autoresearch](https://github.com/karpathy/autoresearch) | Fixed evaluator and bounded trial cost, with freedom to alter the candidate. |
| [Cursor continuous executor](https://cursor.com/blog/self-driving-codebases) | Asynchronous ownership, handoffs and a return path for finished work. |
| [Sakana AI Scientist v3](https://github.com/SakanaAI/AI-Scientist-v3) | Investigation artifacts, ablations and sealed confirmation; trace a claim to its actual computation. |
| [OpenHands SDK](https://github.com/openhands/software-agent-sdk) | Resumable investigator state and explicit tool contracts with observable outcomes. |
| [OpenEvolve](https://github.com/algorithmicsuperintelligence/openevolve) | Evolve candidates across measured behavior niches. Future candidates should include institutional rules. |

These are design influences. The runtime uses the Python standard library and repository kernels.

## Empirical baseline and provenance

**Pilot 2 observations.** Ten agents made 200 settled dispatches consuming 289,355 receipt tokens. Reviews used 277,390 tokens across 190 turns (95.9%). Eight hypotheses used 9,650 tokens, one experiment used 816 and one rejection used 1,499. There were no messages or delegations. All 183 dispatches after event 48 received it as suggested parent. All ten agents cited it, including 177 direct review citations. Among reviews, 185 texts were distinct and five were extra verbatim copies. Text uniqueness gives no semantic novelty rate.

Event 48 described a sweep but executed only C5 at fee 0.2 and experimentation 0.05 on two paired seeds. Event 21 was a memo excerpt. Later investigators described the two as paired screens, expanded conclusions to other institutions and repeatedly proposed follow-ups. **Causal hypotheses:** one occupied archive cell guaranteed repeated parent exposure; a cited caveat satisfied review validation; recent reviews fed back into memory; a separate turn was needed to submit a test. Low reasoning, retrieval limits and model choice may also matter. This single study cannot disentangle these mechanisms. [Pilot 2 audit, examples, and approved redesign](PILOT2_REDESIGN.md)

| Frozen object, relative to repo root | Verified SHA-256 |
|---|---|
| Local-only `research_swarm/state/baselines/pilot2/live.sqlite` (237,568 bytes, full snapshot; arm `pilot2/swarm`) | `32a63dadc147161209559e910a3d64b35d078b56becbcc8889c49ead65edce4e` |
| `artifacts/primary-production-2026-12-24/frozen_manifest.json` | `dfc44730aba691fee0d6f1003f8a99e6eb96552dfbb495358afec9b170114907` |
| `artifacts/supported-secondary-2026-12-24/frozen_manifest.json` | `1c651c7370ae7736e9ce0a3ca4877741bf6e76e7ad4e7e5279981bdef99c29e9` |
| `artifacts/final-deferred-2026-12-24/frozen_manifest.json` | `0da2de45d3fe29e165b51f1a5671b7755138b4b7d87fa6c9d2cb1b402c26ac37` |

From the repository root, on Python 3.11+ and macOS/Linux, verify locally:

```sh
shasum -a 256 research_swarm/state/baselines/pilot2/live.sqlite artifacts/*/frozen_manifest.json
python3 -m research_swarm.investigator replay
git status --short --branch
git log -1 --oneline
```

Replay opens the original with `mode=ro&immutable=1`, checks integrity and digest, and imports idempotently into a separate ignored analysis DB. Expect 200 dispatches, one proposal describing a sweep, one receipt, two shock families, eight hypotheses, 190 reviews, one rejection and 289,355 historical tokens. This reproduces the accounting. The exact model outputs cannot be regenerated from a seed. Consult the frozen campaign reports, manifests, execution locks and event streams under `artifacts/` to reproduce economic analyses without scheduling production campaigns.

**Git.** The validated investigator implementation, tests and redesign are in `1c799d4a5880c3da7d658eec956f1a8bd666a228` on `main`; the legacy implementation is `0f86a2bef1fad53a716ddca34dd6245f3e3def59`. The tree was clean at the investigator commit before this handoff and its two public manifests. Obtain the handoff commit with `git log -1 --format=%H -- research_swarm/HANDOFF.md`. The present working-tree state is always given by `git status`.

## Where to work

| Read | Responsibility |
|---|---|
| [Economic kernels](../agentonomics/), especially `reset_planning.py`, `stress_stream.py`, `stress_analysis.py` | Trusted planner, lifecycle simulation, replay and independent accounting. Frozen evidence stays read-only. |
| [Legacy operations guide](README.md), `__main__.py`, `evaluator.py`, `store.py`, `live.py` | Original swarm and 4×4 MAP-Elites archive; shared SQLite reservations, uncertain-call recovery, scoped provider requests and project cost reconciliation. Current code in `live.py` governs cost checks. |
| [Investigator guide](investigator/README.md), [controller](investigator/__main__.py), [scientific store](investigator/work.py) | Async research loop, immutable events, durable questions with renewable 30-minute ownership, offers, messaging, search, opt-in waiting, simultaneous review/submission, private comparison arms and targeted revisions. |
| [Diagnostic worker](investigator/diagnostic.py), [baseline replay](investigator/replay.py) | Typed control/treatment comparison, one to four paired seeds, canonical deduplication, per-seed evidence, result hash and CPU/wall use. Replay separates authored text from measured evidence. |
| [Investigator tests](test_investigator.py), [billing tests](test_billing_baseline.py), [legacy tests](test_swarm.py) | Regression coverage for visibility, competing claims, crashes between science and billing commits, shared reservations, profiles, historical replay and finite live calls across restarts. |

**Validation already completed:** `python3 -m pytest -q tests research_swarm` passed **854 tests and five subtests** locally at the investigator commit (861 after trace capture), including the private replay fixture. The scripted integration run coalesced two submissions into one comparison and returned its receipt to both investigators. The C4 0.2→0.35 fee comparison yielded +1.0 welfare per offer on the two diagnostic seeds. Mock choices test plumbing and supply no evidence of investigator productivity.

**Implementation boundary.** Only `paired_reset_v1` executes. The worker starts a fixed trusted Python entry point with an empty environment, temporary directory, 10-second soft CPU limit, 30-second wall timeout and Linux address-space limit. Researchers receive no shell, external actions, credentials or evaluator edits. This isolation is appropriate for reviewed code. Running arbitrary proposed code would require a different security boundary. New primitive proposals record semantics and an independent validation plan. They remain unexecuted.

**Debt that affects interpretation.** Search is literal and bounded. Four memo excerpts share one document root. Exact repeats are identified, semantic equivalence requires review. A receipt exposes per-seed observations when retrieved. One paired shock family can support multiple dependent measurements. Prompt exposure and citation are proxies for understanding. The new archive's optional suggestion is the latest eligible receipt. Behavioral MAP-Elites over composable rules, automatic stale-reliance adjudication, held-out confirmation and blinded scientific review are outstanding.

**Local-only inventory.** The entire `research_swarm/state/` tree is Git-ignored. Preserve the Pilot 2 snapshot, the working `live.sqlite` and `mock.sqlite` ledgers, their WAL/SHM sidecars, lock files, investigator research databases and replay DBs. Legacy `state/authorization.json` is private; the investigator reads a different grant at `state/investigator/authorization.json`. Never print or commit either. Preserve active ledgers with SQLite's backup API or a consistent offline snapshot. Copying a live main file alone can lose committed WAL events. A bare Git clone lacks this state. Use the existing checkout or obtain an authorized private backup before resuming billing or baseline work. Historic test logs in the host temp directory are ephemeral.

## Next calibration — frozen design, pending live approval

**Single intervention:** can allowing a critique and executable comparison in the same turn improve conversion of gaps into tested evidence? Both arms can always use a dedicated submit action. Each uses five investigators, up to 20 dispatches per investigator, one fresh `swarm` arm, on-demand evidence retrieval, `pilot` reasoning (low, 768 completion tokens), and `gpt-5.4-mini-2026-03-17`. Distinct study names isolate scientific state. Keep sources, diagnostic, compute limits and grant ceilings identical. No injected correction is scheduled for this workflow-only comparison. Predeclare held-out checks and blinded adjudication before seeing outputs.

**Frozen order:** (1) `coord200-combined`, (2) `coord200-separate`. Drawn once before either run with a system-generated 32-bit seed. Reproduce with `order=["combined","separate"]; random.Random(1288381939).shuffle(order)` in Python after importing `random`. The named live study files and ledger keys were absent at handoff. Each study admits at most 100 calls and 250,000 lifetime tokens. Together these two fixed names bound admission at **200 calls and 500,000 tokens**, including held reservations. Actual usage can be lower because investigators wait or reservations no longer fit. Never add replacement studies or raise a limit to reach a target count.

### 1. Offline readiness

From the repository root use Bash. These commands produce no provider traffic. The committed JSON files contain public manifest fields only.

```bash
common=(--arm swarm --agents 5 --turns 20 --profile pilot --archive on-demand --budget 250000 --daily-cap 1000000)
for c in combined separate; do
  python3 -m research_swarm.investigator manifest --study "coord200-$c" --submission "$c" "${common[@]}" |
    diff -u "research_swarm/calibration-200/$c.json" - || exit 1
done
```

[Combined manifest](calibration-200/combined.json) · [Separate manifest](calibration-200/separate.json). Expected workflow fingerprint: `c101b1be708983cf8b1c858c28657889a9c7c854f474e6322e9a742dc3049fd5` (superseding `c579705f…` from the investigator commit, after trace capture was added). A difference requires investigation. An approved code change requires revalidation and **both** manifests to be regenerated before either condition and before authorizing that version.

**Trace acceptance before launch.** Current storage captures exact dispatched prompts and shown IDs, parsed decisions, rejections, owners, requests, jobs, immutable receipts, per-seed draw/trajectory roots, deliveries, timestamps, per-turn totals and conservative billing status. JSON `report` is a projection. The exact raw assistant reply on a rejected/rewritten turn, finish reason, detailed provider usage and external monitoring samples are not all retained. In particular the separate condition can rewrite an invalid combined action before settlement. For a complete decision trace, close this narrow gap offline before requesting live approval: persist the original public response content, validation disposition, returned finish reason and usage fields before normalization, linked to call ID. Preserve unavailable/error outcomes explicitly. Test malformed and separate-condition replies, restart behavior and exclusion of headers/keys. Retain only operator-local data appropriate for sharing; no hidden reasoning is required. Re-pin manifests after any change. Keep this work separate from the experimental intervention.

**Resolved offline (2026-12-25).** Live runs now use `TracedGate`, a subclass of `live.Gate` with identical acceptance rules (tested against it). Each call writes an immutable `responses` row as soon as the provider returns or fails, before overrun checks or the separate-condition rewrite. The row holds the outcome (`not_sent`/`unavailable`/`invalid_receipt`/`valid_receipt`/`fixture`), the finish reason and a whitelisted public projection: id, model, system fingerprint, service tier, choice content, refusal, finish reason and the full usage object, including token-detail counts. `settle` writes an immutable `validations` row with accepted/rejected, the reason, the action ID and any rewritten content, in the same transaction as the action. The two tables join to the ledger call ID and the `exposure` event. `report` exposes them as `responses`. Tests cover the separate-condition rewrite, truncated (`length`) and `null`-content replies, provider errors, invalid usage receipts, a crash between reply and settlement followed by restart, immutability, and the absence of keys, account IDs and headers (with redaction as a backstop). External monitoring samples are still not persisted per call; the gate keeps only the latest reading.

### 2. Operator requirements

The operator must separately approve this specific live comparison, verify current complimentary eligibility for the exact model/project, positive balance, data-sharing permission, UTC headroom across the entire shared allowance and permission for unattended operation. Supply `OPENAI_API_KEY`, `OPENAI_ADMIN_KEY`, `OPENAI_ORG_ID`, `OPENAI_PROJECT_ID` privately to the controller. Claude Code should use presence-only checks and must not read values into chat. The project inference key performs inference; administrative credentials are confined to monitoring. Eligibility is dashboard-attested. A local ledger cannot guarantee free billing.

Use a conservative **1,000,000 daily admission cap** for both conditions. The ledger sums local reservations/charges and observed organization usage, which can double-count overlapping usage. This cap supplies headroom for the planned 500,000 while the two lifetime limits govern the experiment. Prefer a verified fresh UTC window with sufficient headroom. Never clear the ledger or increase caps to compensate. The gate monitors current-day org usage and today's/yesterday's project costs, rejects unrecognized cost changes or unavailable monitoring, rechecks grants, blocks new calls near midnight UTC, and retains uncertain charges after crashes. See [billing boundary](live.py) for the exact supported historical cost acknowledgment. An acknowledgment needs explicit operator verification; do not infer one from a charge.

**Grant assembly, one condition at a time, only after approval.** The operator installs JSON privately (directory mode 0700, file 0600, atomic replacement) at `research_swarm/state/investigator/authorization.json`. Start with *both* keys from the condition's verified public manifest (`workflow` object and integer `turns`). Merge the following **top-level** fields:

| Field(s) | Required value |
|---|---|
| `study`, `arm`, `agents`, `budget`, `model` | Copy the values from that manifest's `workflow` object, with original JSON types. |
| `daily_cap` | Integer `1000000` |
| `organization`, `project` | Operator-verified IDs matching the controller environment |
| `eligible`, `sharing_verified`, `unattended` | Each JSON `true` after verification and authorization |
| `issued`, `expires` | Numeric Unix UTC seconds. Issue after any previous halt/uncertain marker. Expiry must be in the future and within 24 hours of issue. |

No API key belongs in the file. Do not create a grant during handoff. Freeze the first grant during its run; reconcile before installing the second. A changed/revoked grant or monitor error stops admission. In-flight requests may settle. If interrupted, inspect both stores and outstanding reservations; resume only the same authorized study with the appropriate fresh grant.

### 3. Exact execution and trace preservation — future, approved use only

Run the two blocks **separately**, in the frozen order, using the Bash `common` array above. Under the current handoff mandate neither block is authorized. After approval use a private capture directory and verify that initial runs are fresh. For an intentional resume, preserve prior console logs under distinct filenames.

```bash
umask 077
out=research_swarm/state/investigator/coord200-traces
mkdir -p "$out"
set -o pipefail
python3 -m research_swarm.investigator run --live --study coord200-combined --submission combined "${common[@]}" 2>&1 | tee "$out/combined.console"
python3 -m research_swarm.investigator report --live --study coord200-combined > "$out/combined.report.json"
```

Accept or investigate the first ledger, archive its evidence, then install the separately scoped second grant.

```bash
python3 -m research_swarm.investigator run --live --study coord200-separate --submission separate "${common[@]}" 2>&1 | tee "$out/separate.console"
python3 -m research_swarm.investigator report --live --study coord200-separate > "$out/separate.report.json"
```

**After each stopped condition**, run the following local backup block before changing the grant or starting another study. Set `c=combined` or `c=separate` for the just-finished condition. It makes SQLite-consistent copies of the scientific DB and shared admission ledger, archives public configuration and toolchain identification, and verifies integrity. Keep this directory private, including backups from unsuccessful or partial runs. On resume use a new snapshot directory.

```bash
python3 - "$c" "$out" <<'PY'
import hashlib, json, platform, shutil, sqlite3, subprocess, sys, time
from pathlib import Path
condition, out = sys.argv[1], Path(sys.argv[2])
assert condition in ("combined", "separate")
state = Path("research_swarm/state")
dest = out / f"{condition}-{time.time_ns()}"
dest.mkdir(mode=0o700)
for src in (state/"live.sqlite", state/"investigator"/f"live-coord200-{condition}-swarm.sqlite"):
    reader = sqlite3.connect(src.resolve().as_uri()+"?mode=ro", uri=True)
    writer = sqlite3.connect(dest/src.name)
    try:
        reader.backup(writer)
        assert writer.execute("pragma integrity_check").fetchone()[0] == "ok"
    finally:
        writer.close()
        reader.close()
for name in (f"{condition}.report.json", f"{condition}.console"):
    shutil.copyfile(out/name, dest/name)
shutil.copyfile(Path("research_swarm/calibration-200")/f"{condition}.json",dest/"manifest.json")
(dest/"run.json").write_text(json.dumps(dict(condition=condition, daily_cap=1000000,
    order_seed=1288381939, python=platform.python_version(),
    commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()),indent=2))
(dest/"SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n"
                                       for p in sorted(dest.iterdir()) if p.is_file()))
PY
```

Preserve any error evidence even if a report cannot be generated. Do not discard raw databases after export. Record UTC start/end, stop reason, actual calls, model/eligibility verification time and billing reconciliation privately. Archive no credentials or authorization files. A full two-condition run has one study per condition. Order randomization alone cannot establish a general causal effect.

## Analysis, continuation and acceptance

1. **Now — offline only.** *(Completed 2026-12-25: state verified, traces closed, panel and rubric frozen; see the status notes at the top.)* Verify Git revision, clean diff, ignored state, snapshot hash, replay counts and both manifests. Confirm local state before touching any ledger. Predeclare a blinded rubric and independent confirmation panel; for this adapter, reserve disjoint scenario seeds for post-run checks, verify zero overlap with explored seeds, keep the same rule and CPU budget in both arms. Resolve exact response trace capture before launching. Acceptance is a reproducible offline preflight with verifiable hashes and scoped manifests. Report any mismatch.
2. **After separate approval — collect both arms.** Preserve waiting, invalid actions, minority hypotheses, failed tests and early stopping as outcomes. All receipts must resolve to a canonical design, seed set and artifact hash. All claims should be inspectable against what the author actually saw. Reconcile scientific turns with settled and uncertain ledger calls, cumulative actual provider tokens, conservative holds and dashboard cost/incentive data. Accept fewer calls if a real stop condition occurred. No substitution, fabricated completion or paid retry.
3. **Score useful work.** Primary endpoint is distinct blinded-reviewer-accepted claims surviving a predeclared counterexample or held-out test per **100,000 actual provider tokens**. Report raw numerator and denominator, adjudicator disagreement, nulls, refutations and uncertainty. Compare at a common consumed-token prefix as well as whole-run totals. Separate proposals, completed unique jobs, exact repeats, semantic restatements, narrowed claims and new evidence families. Count critiques separately; distinct prose or agents citing one receipt do not supply independent evidence. Audit scope, comparator, direction, magnitude, units and caveats across handoffs to measure preservation of meaning.
4. **Explain coordination.** Report question-to-submission-to-receipt conversion and latency, unresolved/abandoned questions and reasons, ownership transfers, deduplication, reply delivery and interpretation, independent evidence roots per claim, CPU/wall cost, action/token allocation and archive exposures. Distinguish assertion from reliance and challenge. For correction studies, report time to first exposure, subsequent use, revision/retraction and downstream stale artifacts; mark these **not measured** in this calibration without an intervention. Preserve per-turn IDs, receipt links and rubric decisions so another analyst can reproduce both counts and zeroes. With one study per arm use descriptive comparisons; agent turns are dependent.
5. **Later — broaden only with evidence.** Replicate across independent studies; vary workflow, reasoning profile and investigator population separately under matched token and compute budgets. Include private multi-agent, single-agent and deterministic search baselines. Add composable information, reputation and commitment rules. Require independently implemented oracle/hand cases, truth about the planner's information set and isolation tests before promoting a proposed primitive. Use behavioral MAP-Elites for independently measured harm sensitivity, recovery time and welfare under common perturbations. Retain uncertainty, minority mechanisms and failed designs. Extend the domain-general question, execution and lineage infrastructure to other coordination problems as validated primitives become available.
