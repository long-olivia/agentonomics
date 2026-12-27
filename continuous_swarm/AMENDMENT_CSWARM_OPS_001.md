# Operational amendment CSWARM-OPS-001

Approved by the owner on December 26, 2026 UTC, before any live continuous-swarm run.

1. **Daily accounting cap.** For continuous-swarm studies only, it rises from 2,000,000 to 5,000,000. The code refuses a higher value. The global ceiling `live.MAX_DAILY` stays at 7,000,000.
2. **Accounting rule.** Unchanged. A call is admitted only if local charges today, plus all provider-reported tokens today, plus this call's reservation are within the cap. Reported tokens still count twice. `count-once-v1` stays inactive.
3. **Smoke test.** Its lifetime budget stays at 150,000 tokens.
4. **December 25 cost.** On December 26 UTC the billing check accepts exactly $0.31288125 for December 25, the amount the owner verified earlier. Any other amount, or any cost on December 26, halts. The operator confirms it with `--december-25-cost-verified`.

All other billing safeguards are unchanged. This amendment does not authorize a live run.

## Worst case for the smoke test on December 26 UTC

| | Tokens |
|---|---|
| Ledger today: 937,002 settled and 6,910 in one unresolved reservation | 943,912 |
| The same tokens, if the provider has reported them all | 943,912 |
| Whole smoke budget, counted twice | 300,000 |
| Four open calls at the largest possible reservation, 36,264 each | 145,056 |
| **Total** | **2,332,880** |
| Daily cap | 5,000,000 |
| Left over | 2,667,120 |

Provider usage is assumed, not read. The preflight reads it, and refuses if it is higher than the ledger explains.
