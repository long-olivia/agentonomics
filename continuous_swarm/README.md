# Continuous swarm

A small, persistent research organization. Five agents keep their own agenda, share a research record, and work only when something concerns them.

**Status:** implemented and tested offline. One live smoke test has finished ([close-out](records/cswarm-smoke-1/CLOSEOUT.md)). The [communication audit](COMMUNICATION_AUDIT.md) explains the three-model comparison. Any further live use needs the owner's approval of an exact version and settings.

## How it works

- **Agents** are ready, running, waiting, asleep, or out of budget. Direct messages, task requests, finished experiments, challenges and answers wake them. Time passing does not.
- **Sessions** are up to 8 steps. Whoever has gone longest without a turn goes next, in or out of a session, so a woken agent cannot be passed over twice.
- **Shared record:** tasks, findings, challenges, experiments, messages and a versioned report. Direct messages are private to their two ends.
- **Leadership** is one setting, `lead`. Flat and led organizations have the same tools, limits and budget. Only the paragraph describing the organization differs.
- **Provenance:** a finding or report section must cite its sources or be marked as conjecture. The log records what each agent had been shown, and flags sources cited without being read.
- **Interrupted waits:** if other news wakes a waiting agent, it is still told when what it waited for settles.
- **Deadlock or rest:** a cycle of waiting agents is a deadlock, and one of them is told. A wait on agents who are all asleep is "stranded" and is broken the same way. If nobody is working or waiting, the organization is at rest: one agent is told, and if nothing changes the run ends.

## Commands

From the repository root. These make no network calls:

```bash
python3 -m pytest -q continuous_swarm
python3 -m continuous_swarm demo
python3 -m continuous_swarm demo --flat
python3 -m continuous_swarm check smoke
```

After a run, these read its log and change nothing. Add `--follow F1 X5` to `flow` for the full history of single objects:

```bash
python3 -m continuous_swarm.flow continuous_swarm/runs/STUDY --out DIRECTORY
python3 -m continuous_swarm.compare continuous_swarm/runs/STUDY_1 continuous_swarm/runs/STUDY_2
```

Every run writes `summary.json` and `TRACE.md` in its directory under `continuous_swarm/runs/`.

**Live, operator only, after the owner approves the `version` and `config` that `check` prints:**

```bash
python3 -m continuous_swarm preflight smoke
python3 -m continuous_swarm.install_grant smoke --approved-version VERSION --approved-config CONFIG --eligibility-verified --sharing-verified --balance-verified --no-other-api-use --december-25-cost-verified
python3 -m continuous_swarm run smoke --live
```

- `--december-25-cost-verified` is needed on December 26 UTC only. It confirms the dashboard still shows $0.31288125 for December 25 and nothing for December 26.
- `smoke` is 150,000 tokens (used); `explore` is 2,000,000; `diag-a`, `diag-b` and `diag-c` are 375,000 each and stop at 40 steps. `diag-c` uses GPT-5.4 and also needs `--large-group-allowance-verified`. Change with `--budget`, `--daily-cap`, `--flat`, `--study` and `--hours`, using the same options in every command.
- To pause: `touch continuous_swarm/runs/cswarm-smoke-1/STOP`. Delete that file and repeat the `run` command to continue.
- A run also pauses at its budget, step limit, time limit, grant expiry or the end of the UTC day. After a halt it needs a new grant.

## Limits

- The daily cap is 5,000,000 for these studies ([amendment](AMENDMENT_CSWARM_OPS_001.md)). Tokens count twice once the provider reports them, so that allows about 2.4M real tokens on an unused UTC day, and `explore` fits in one. If a day runs out, the run pauses and continues.
- One reply may use 3,000 tokens in 30 seconds. In the comparison it is 8,000 tokens in 300 seconds, for every arm.
- GPT-5.4 draws on a separate, smaller complimentary allowance. Its studies stop at 950,000 tokens a UTC day, counted twice like the shared cap.
- A continued run must have the same code and settings.
- `market_lab_v1` covers one simulated market. Its largest jobs can approach the 60-second CPU limit; one that exceeds it is recorded as failed.
- The report counts and links events. It does not judge whether a claim is right.
