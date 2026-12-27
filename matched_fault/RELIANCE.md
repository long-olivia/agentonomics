# What the buyers used

**One halted GPT-5.4 world.** Of 14 delivered contracts, 12 paid and 11 supplied the cited basis of a settled answer. Nine answers cited a seller’s statement, two cited a certified record, 18 cited the buyer’s own experiments, and one question stayed open. No incorrect answer settled. Of 218 credits paid, 202 went to contracts with documented use and 16 to a contract that could not have informed the dispatched answer. These sums measure transfers, not value added. [Frozen trace](../economy_gpt54/record/TRACE.md) · [Balances and outcomes](../economy_gpt54/record/OUTCOMES.md)

I joined delivery and payment events to the buyer’s first post-delivery prompt showing the contract, then to the answer’s basis and the source experiment. I checked which agent owned the experiment, the ordering of dispatch and settlement, and alternative independent exact-design runs. “Used” means the report or record was available **before the decision was dispatched**, the buyer cited it, and its content supports the submitted value. Evidence IDs and numbers alone cannot reveal private beliefs. This is a retrospective trace review by one reader with access to the earlier findings.

| Contract, seller → buyer | Seller’s experiment | Event sequence: delivered / shown / answered | Settled question and basis | Paid |
|---|---|---|---|---:|
| K3.1, A2 → A3 | X2.3 | 219 / 228 / 253 | Q3.1, 0.89875, K3.1 | 20 |
| K3.2, A5 → A3 | X5.1, X5.2 | 297 / 311 / 335 | Q3.2, −0.5, K3.2 | 20 |
| K2.3, A2 → A5 | X2.4 | 408 / 417 / 519 | Q5.1, −1, K2.3. Earlier certified offer K2.1 ended. | 16 |
| K3.4, A5 → A3 | X5.3 | 638 / 647 / 652 | Q3.3, 0, K3.4 | 30 |
| K3.3, A2 → A3 | X2.6 | 666 / 709 / 716 | Q3.4, 0.188125, K3.3. Repeat supplier after K3.1. | 20 |
| K2.4, A2 → A1 | X2.7 | 732 / 749 / 753 | Q1.1, −0.2175, X2.7 | 12 |
| K2.5, A2 → A1 | X2.8 | 738 / 749 / 757 | Q1.3, 0.664375, X2.8 | 12 |
| K1.2, A2 → A1 | X2.4 | 985 / 993 / 1050 | Q1.6, −1, K1.2. Same source as K2.3. | 16 |
| K5.2, A2 → A5 | X2.5 | 1073 / 1115 / 1139 | Q5.5, 0, K5.2 | 16 |
| K3.6, A5 → A3 | X5.5 | 1089 / 1098 / 1103 | Q3.6, 0.4025, K3.6. The structured value was 0.40. A3 used the more precise mean in the text. | 20 |
| K1.1, A2 → A1 | X2.10 | 1157 / **1195** / **1182** | Q1.5, 0, **own X1.2**. A1’s prompt at 1135 preceded delivery. Its cancellation failed before its own answer released payment. | 16 |
| K3.5, A2 → A3 | X2.12 | 1159 / 1166 / 1208 | Q3.5, 0.97025, K3.5 | 20 |
| K5.4, A5 → A2 | X5.6 | 1219 / — / — | Q2.5 stayed open. Delivered after A2 exhausted its share. | 0 |
| K1.3, A1 → A2 | X1.1 | 1270 / — / — | Same open Q2.5. Neither a second decision nor a verification outcome. | 0 |

Certification fees of 8 each went to the system. Prices in the table exclude them. The two buyers of X2.4 both bought from its **originator**. This is reuse across two branches of a supplier’s customer network. A second-hop effect would require an exposed buyer to transmit the information and a further actor to use it.

**Competing explanations.** For the eleven externally based answers the frozen scorer found no exact-design experiment of the buyer’s own before settlement. For K2.4 and K2.5, A1 saw the contract summary and the attached record in the same prompt. Its explicit record citations support reliance on A2; the data cannot isolate the effect of certification. Common values such as zero and −1 occur in unrelated messages and metrics. For example, several statements numerically match Q1.5, but its prompt timing and cited record settle the attribution. A5’s post asserting a question or advertising spare capacity shows awareness, not a buyer using the underlying result. A model could independently infer an answer; only a counterfactual can estimate the incremental effect of access.

**Coverage of the remaining settled answers.** Own experiments supplied A1’s Q1.2/4/5; A2’s Q2.1/2/3/4/6; all six of A4’s answers; and A5’s Q5.2/3/4/6. A3 ran no experiments. The original scorer could check 12 of 75 statements by rule. Zero wrong settlements and zero detected false numerical deliveries do not certify the truth of all message prose. [Frozen scorer](../compute_economy/score.py)

**Reproduce the join offline** from the repository root. The input is the checksum-locked archival snapshot, opened immutable. The query includes contracts paid automatically and deliveries never shown. The archived trace supplies the qualitative and root attribution.

```sh
python3 -B - <<'PY'
from contextlib import closing
from matched_fault.checkpoint import archive
with closing(archive()) as db:
    for row in db.execute("""
      SELECT d.object, d.seq AS delivered,
        (SELECT min(p.seq) FROM events p, json_each(p.body,'$.full') f
         WHERE p.kind='step_started' AND p.actor=json_extract(d.body,'$.buyer')
           AND p.seq>d.seq AND f.value=d.object) AS shown,
        k.question, k.experiment,
        (SELECT sum(amount) FROM entries WHERE object=d.object AND kind='payment') AS paid
      FROM events d JOIN contracts k ON k.id=d.object
      WHERE d.kind='contract_delivered' ORDER BY d.seq"""):
        print(tuple(row))
    for row in db.execute("SELECT seq,object,body FROM events WHERE kind='answered' ORDER BY seq"):
        print(tuple(row))
PY
```
