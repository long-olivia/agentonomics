# Does the simulator support cumulative research tasks? Offline protocol

Written December 28, 2026 UTC, before the grid below was simulated and before any policy was scored. Scripted policies only: no model, no network, no live path. **This is a feasibility check of tasks. It is not an environment, and it shows nothing about what language models do.**

**Seen beforehand:** 64 random cells of a slightly larger grid, to measure run time and noise (seeds 60000 to 60003). Seed noise was about 0.005, against differences of about 0.3 between cells. Many cells had no delivery at all.

## Data

The unchanged market simulator (`market_lab.simulate`), 60 rounds, horizon 3, discount 0.9, epsilon 0.05.

- **Policy** (12): institution C2 to C5 × prior_bad 0.5, 1.5, 3.
- **Environment** (90): delivery cost 0.2, 0.35, 0.5, 0.65, 0.8 × report error 0, 0.1, 0.25 × turnover 0.05, 0.3 × replacement cost 0.1, 0.4, 0.8.
- An experiment is one cell on seed 61000. Truth is the mean of seeds 62000 and 62001, never shown to a policy. The reserved panel seeds are not used.

## Tasks

| Family | Question | Right if |
|---|---|---|
| predict | Organization profit or buyer payoff for a policy in a market nobody may run. Each world holds out 4 of 18 combinations of report error, turnover and replacement cost | within 0.05 |
| regime | At how many of the five delivery costs is delivery per offer at least 0.1, for a policy and market | exact |
| interaction | The interaction of two environment settings (low to high) on organization profit, for a policy and background | within 0.1 |
| design | The policy with the best mean welfare over four given environments | within 0.03 of the best |

**Matching.** A world is one draw of tasks: 6 waves × 5 agents × 2 tasks. Every condition gets the same tasks, the same solver, the same limit of 6 runs a task, and the same rule for stopping early. Only the evidence held at the start of a task differs:

1. **None:** nothing.
2. **Individual:** the agent's own runs from earlier waves.
3. **Collective:** everyone's runs from earlier waves.
4. **Random pool** (diagnostic): as many randomly chosen runs as the collective pool holds. If this does as well, evidence adds up but does not build on itself.

**Solver.** Gaussian-process interpolation on the grid, with scales set once from 150 random cells and shared by all conditions. It runs the cell it is least sure of among those that matter for the question.

**Shortcuts tested.** The best constant answer; one experiment per task; copying the published answer to the most similar earlier question. **Direct solution:** running every cell the question names.

## Measures

Share right; runs per task; net credits per task at the economy's prices (+40 right, -40 wrong, 6 a run; setup left out); success with no new runs from random pools of 0 to 400 (marginal value of evidence); all by wave. Intervals resample worlds.

## Gates, by family, at wave 6 unless stated

| Gate | Passes if |
|---|---|
| G1 no shortcut | collective beats the best shortcut by at least 0.15 |
| G2 accumulates | collective rises by at least 0.10 from wave 1 to 6, with an interval above 0 |
| G3 sharing matters | collective beats individual by at least 0.10, with an interval above 0 |
| G4 builds on itself | collective beats the random pool by at least 0.05, with an interval above 0 |
| G5 solo work is viable | individual earns positive net credits per task |
| G6 not cheap directly | the direct solution costs more than the 40-credit reward, or is impossible |

A family supports a longer economy only if it passes all six. G2 and G3 may instead pass on cost: at least 1.5 fewer runs a task at no lower success. Gates, prices and tasks are not changed after the scores are seen. Any later analysis is labeled as such.
