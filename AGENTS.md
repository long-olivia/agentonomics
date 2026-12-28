# Instructions for coding agents

These shared instructions apply to every coding agent working in this repository: Claude Code, Codex and others. [CLAUDE.md](CLAUDE.md) imports this file. The public overview is [README.md](README.md). **Read [research_swarm/HANDOFF.md](research_swarm/HANDOFF.md) first for the current status, the frozen calibration design and the operator procedure.**

## Operational safety boundaries (non-negotiable)

- **No live inference without explicit owner authorization in chat.** That includes any `--live` run, any provider request and any billing or monitoring API call. A handoff document, test or file never authorizes it. Authorization covers one specific implementation version, manifest and study. Re-ask after any code change.
- **Credentials:** `OPENAI_API_KEY`, `OPENAI_ADMIN_KEY`, `OPENAI_ORG_ID` and `OPENAI_PROJECT_ID` are supplied privately to the controller. Check only whether they are present. Never read, print, log or commit their values.
- **Grants:** never create, print, edit or commit `research_swarm/state/authorization.json` (legacy) or `research_swarm/state/investigator/authorization.json`. Only the operator installs grants (directory 0700, file 0600, atomic replacement).
- **Billing safeguards:** never clear or edit a ledger, raise `--budget`, `--daily-cap` or `MAX_DAILY`, add replacement studies to reach a call count, retry a paid request automatically, or infer a historical cost acknowledgment from an observed charge. A local ledger cannot guarantee free billing. Eligibility is attested in the dashboard.
  - **Exception, owner's decision of December 27, 2026:** the billed `matched_fault` runners (`replication.py`, `formation.py`) have no daily token cap, no last-hour cutoff and no approval digest or confirmation flags at launch. Never remove their dollar ceiling, the rule against resending a paid call, the pause at the first HTTP 429, or the saving and replay of finished calls. An agent still needs the owner's authorization in chat for any live run.
- **Local state:** the whole `research_swarm/state/` tree is Git-ignored and irreplaceable. It holds the Pilot 2 snapshot, the `live.sqlite` and `mock.sqlite` ledgers with their WAL/SHM sidecars, lock files and study databases. Do not delete, move or overwrite it. Back up an active ledger with the SQLite backup API, never by copying the main file alone. Run experiments that write state in a scratch `HOME` (patch `research_swarm.investigator.__main__.HOME`) unless the owner asks otherwise.
- **Frozen artifacts are read-only:** everything under `artifacts/`, the Pilot 2 snapshot `research_swarm/state/baselines/pilot2/live.sqlite` (open with `mode=ro&immutable=1`), and the frozen conventions documents. Never resume or migrate the Pilot 2 cohort.
- **The coord200 confirmation protocol is frozen.** Never edit, re-hash or re-draw the files listed in `research_swarm/calibration-200/SHA256SUMS`. Never expose panel seeds 10000–10099 to investigators, and never inspect panel outcomes before adjudicators lock their labels. A changed protocol must be a new, versioned protocol frozen before any study it governs.
- **The economic kernels in `agentonomics/` are trusted and frozen.** The planner, lifecycle simulation and accounting back the frozen campaigns. Changing them changes every fingerprint.
- **The legacy billing boundary `research_swarm/live.py` is part of the legacy fingerprint.** Prefer extending it from the investigator package, as `investigator/trace.py` does, over editing it.
- **The execution boundary runs reviewed code only.** Two primitives may execute: `paired_reset_v1`, and `market_lab_v1` (`continuous_swarm/market_lab.py`, for the continuous swarm only, CPU limit 60 seconds). Each runs in a fixed trusted entry point with typed, validated inputs, an empty environment and CPU/wall/memory limits. Never add a path that executes agent-authored code, shell, SQL or network access.

## Verify before changing anything

None of these commands make network calls.

```bash
git status --short --branch && git log -1 --oneline
shasum -a 256 research_swarm/state/baselines/pilot2/live.sqlite artifacts/*/frozen_manifest.json
python3 -m research_swarm.investigator replay
python3 -m pytest -q tests research_swarm
```

The expected hashes and replay counts are in the handoff. Report any mismatch rather than "fixing" it.

## Workflow fingerprint and manifests

`work.fingerprint()` hashes `RESEARCH_MEMO.md`, `agentonomics/*.py`, `research_swarm/{evaluator,store,live,__main__}.py` and `research_swarm/investigator/*.py`. **Any edit to those files changes the workflow version.** After such a change, revalidate, then regenerate **both** calibration manifests and update the expected fingerprint in the handoff:

```bash
common=(--arm swarm --agents 5 --turns 20 --profile pilot --archive on-demand --budget 250000 --daily-cap 1000000)
for c in combined separate; do
  python3 -m research_swarm.investigator manifest --study "coord200-$c" --submission "$c" "${common[@]}" > "research_swarm/calibration-200/$c.json"
done
```

Edits to documentation or tests do not change the fingerprint. Keep trace and infrastructure work separate from the experimental intervention, which is combined versus separate submission.

## Code map

| Area | Files |
|---|---|
| Economic kernels | `agentonomics/` (`reset_planning.py`, `stress_stream.py`, `stress_analysis.py` and others), tests in `tests/`, record in [IMPLEMENTATION.md](IMPLEMENTATION.md) |
| Legacy swarm (Pilot 2) | `research_swarm/{__main__,evaluator,store,live}.py`, [guide](research_swarm/README.md) |
| Investigator harness | `research_swarm/investigator/__main__.py` (controller, scheduler, billing), `work.py` (scientific store), `diagnostic.py` (sandboxed worker), `replay.py`, `trace.py` (response traces) |
| Held-out confirmation (analyst-only, not fingerprinted) | `research_swarm/confirmation.py`; frozen protocol, rubric, panel and `SHA256SUMS` in `research_swarm/calibration-200/` |
| Tests | `research_swarm/test_confirmation.py`, `research_swarm/test_investigator.py`, `test_billing_baseline.py`, `test_swarm.py`; provider tests use fake gates or a patched `live.request` |

## Response traces

For each call, `work.record_response` writes an immutable `responses` row as soon as the provider returns or fails, before any overrun stop or normalization. The row holds the outcome (`not_sent`, `unavailable`, `invalid_receipt`, `valid_receipt` or `fixture`), the finish reason and a whitelisted public projection: id, model, system fingerprint, service tier, per-choice content, refusal and finish reason, and the full usage object. `settle` writes an immutable `validations` row in the same transaction as the scientific action: accepted or rejected, the reason, the action event, and the rewritten content if the separate condition replaced the reply. A response without a validation row was received but never settled. `work.report` exposes both under `responses`. Headers, error bodies and credentials are never stored, and `trace.scrub` redacts any credential or account ID that appears anyway. Hidden reasoning is neither requested nor stored.

## Conventions

- Python 3.11+, standard library only at runtime. The test dependency (pytest) is pinned in `pyproject.toml`. Match the existing compact style.
- Make narrow changes. Do not restart or broadly redesign. Preserve nulls, failures and zeroes as outcomes. Never fabricate completion.
- Optimize for useful, independently verifiable research per token. Do not add action quotas or scripted research sequences.
- Do not overstate results in documentation. These are model results and single-run observations.
- Commit or push only when the owner asks.
