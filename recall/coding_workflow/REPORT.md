# Does Recall help coding agents handle corrections?

**The reported problem is real. Scoped task versions matched or beat Recall on every measured outcome in this offline comparison.** Recall did trace and hold downstream work without assigning every artifact to a shared version scope. The tested workflow was small enough to assign that scope by hand.

## 1. Problem selection

I selected **#99111**. A Claude Code lead sent a stop to a busy teammate, which ran all eight tool calls and finished its reply before receiving it. The reporter measured 64 and 66 seconds to delivery on the two original versions. Headless mode delivered after the first call. A later interactive hook also stopped after one call in all eight reported trials. Those are direct alternatives for message delivery. Recall requires its own timely path to the worker's gateway. Its additional role is to hold dependent outputs and refuse publication against stale inputs. [Report and workaround](https://github.com/anthropics/claude-code/issues/99111) · [Open duplicate](https://github.com/anthropics/claude-code/issues/98998)

**#120877** concerns a supervisor that acknowledged a methodological correction and then wrote acceptance criteria that violated it. Recall can enforce a recorded change, and recognizing the contradiction in the new criteria still requires judgment. **#56930** concerns a completed worker's missing closeout notification. Completion polling or a reliable completion event directly addresses that symptom. [Supervisor report](https://github.com/anthropics/claude-code/issues/120877) · [Closeout report](https://github.com/anthropics/claude-code/issues/56930)

## 2. Reproduction

The direct replay uses the reporter's published event order. A scripted API field rename stands in for the stop instruction. A second, entirely scripted case adds an adapter, its dependent test, a queued release and an independent docs artifact. The Recall arm calls the existing gateway. The other arms replay interactive delivery or check a shared API epoch at tool boundaries and publication. No Claude Code session or provider call was made. The elapsed seconds above come from the reporter.

## 3. Comparison

Success criteria were saved before execution. Each intervention had to prevent stale publication, preserve the docs artifact and let owners finish their repairs. To show incremental value, Recall had to improve a measured outcome without worsening another. Latency below is in logical checkpoints after the correction, with one hop per checkpoint for Recall. [Protocol](PROTOCOL.md)

| Measure | Interactive replay | Scoped versions | Recall |
|---|---:|---:|---:|
| Direct stale releases / redundant calls | 1 / 7 | 0 / 0 | 0 / 0 |
| Direct correction seen / repaired | 9 / 10 | 1 / 2 | 1 / 2 |
| Direct unresolved dependencies at cutoff | 0 | 0 | 0 |
| Downstream new stale releases / obsolete artifacts still available at checkpoint 2 | 1 / 2 | 0 / 0 | 0 / 0 |
| Downstream redundant checks / unnecessary docs checks | 1 / 0 | 0 / 0 | 0 / 0 |
| Downstream contained / repaired | Neither by 4 | 1 / 4 | 2 / 4 |
| Downstream unresolved dependencies at cutoff | 2 | 0 | 0 |

Recall's source saw a `received` receipt at checkpoint 3. The holds had already reached both recorded artifacts at checkpoint 2. Scoped versions achieved their earlier hold through a shared version view and hand-assigned task scope. The exercise leaves open whether Recall pays off where shared scope assignment is hard and artifact reads can be captured reliably.

Run `python3 -B -m recall.coding_workflow.replay` from the repository root. [Runner](replay.py) · [Raw results](RESULTS.json)
