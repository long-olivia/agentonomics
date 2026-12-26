# Accounting amendment `contagion-accounting-v1.1`: proposal for review

**Not approved, not implemented and not needed for the two hidden-profile runs.** The frozen runner does not refer to it. It narrows the earlier proposal, [ACCOUNTING_POLICY.md](../epistemic_contagion/ACCOUNTING_POLICY.md), to one change.

## The change

| | Admit a call only if |
|---|---|
| Today | `L + H + P + O + r ≤ cap` |
| Proposed | `max(L + H, P) + O + r ≤ cap` |

`L` settled local charges today; `H` open and held reservations; `P` provider usage for this project; `O` provider usage for everything else; `r` this reservation.

**Justification.** `L` and `P` describe the same tokens. Adding them wastes up to half the cap. Taking the larger never counts less than either record shows.

## When it would apply

All of these, otherwise today's rule:
1. The project is **dedicated**: every request in it goes through the shared ledger. The operator attests to it. If `P > L + H`, the study halts.
2. The rest of the organization is idle, by attestation. Any rise in `O` during the run halts it. This replaces the earlier proposal's 250,000-token lag allowance, which would not fit here.
3. The provider reading is broken down by project and fresh.
4. The previous study day reconciled to within 0.5% or 10,000 tokens, whichever is larger.

Caps, reservations, holds, the no-retry rule, cost checks and the midnight stop would not change.

## What it would buy

| Two runs on one day | Today's rule | Proposed |
|---|---|---|
| Worst case | 3,751,408 | 1,951,408 |
| Fits 2,000,000 | No | Yes, with 48,592 to spare |

## Risks

- Today's double counting also hides mistakes: usage missing from the ledger, reporting lag and use of the project elsewhere. The change removes that cushion.
- A lagging report can hide outside use for a while. Halting on `P > L + H` or a rise in `O` detects it only after it is reported.
- It needs a new gate that reads usage by project, and new tests.

## Recommendation

**Do not adopt it for this study.** It would save one calendar day. It is worth building only for a larger comparison study. In that case, first run it in shadow mode: today's rule decides, and both answers are logged.
