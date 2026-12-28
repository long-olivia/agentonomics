"""Project the archived economy and relay summaries into a browser-local fixture."""
import csv
import json
from pathlib import Path

VIEWER = Path(__file__).resolve().parent
ROOT = VIEWER.parent
EXPORT = ROOT / "exports/economy-comparison/gpt-6.3-astra"
RELAY = ROOT / "matched_fault/runs/contamination-relay1"


def rows(name):
    with (EXPORT / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def load(name):
    return json.loads((RELAY / f"{name}.json").read_text(encoding="utf-8"))


def project():
    contracts = [row for row in rows("contracts") if int(row["paid_to_seller"])]
    payments = {
        row["object"]: row for row in rows("credit_ledger") if row["kind"] == "payment"
    }
    trades = []
    for contract in contracts:
        payment = payments[contract["id"]]
        amount = int(payment["amount"])
        if (
            (payment["payer"], payment["payee"], amount)
            != (f"escrow:{contract['id']}", contract["seller"], int(contract["paid_to_seller"]))
        ):
            raise ValueError(f"Payment mismatch for {contract['id']}")
        trades.append(dict(
            id=contract["id"], seller=contract["seller"], buyer=contract["buyer"],
            credits=amount, wave=int(contract["offered_wave"]),
            deliverySeq=int(contract["delivered_seq"]), paymentSeq=int(payment["seq"]),
            delivery=contract["delivery_text_verbatim"],
        ))
    trades.sort(key=lambda trade: trade["deliverySeq"])

    experiments = [
        dict(id=row["id"], agent=row["agent"], market=row["market"], design=int(row["design_number"]),
             credits=int(row["setup_credits"]) + int(row["run_credits"]))
        for row in rows("experiments") if row["status"] == "done"
    ]
    investments = {
        row["agent"]: dict(market=row["market"], credits=int(row["setup_credits"]))
        for row in rows("capital_investments")
    }
    answers = rows("questions_and_settlements")
    messages = {
        row["id"]: dict(id=row["id"], source=row["sender"], seq=int(row["seq"]),
                        text=row["text_verbatim"])
        for row in rows("messages")
    }
    sources = messages | {
        trade["id"]: dict(id=trade["id"], source=trade["seller"], seq=trade["deliverySeq"],
                          text=trade["delivery"])
        for trade in trades
    }
    dependencies = []
    for answer in answers:
        if answer["generated_rested_on"] != "another agent's statement":
            continue
        for basis in answer["basis_listed_by_agent"].split():
            source = sources.get(basis)
            if source and source["source"] != answer["agent"] and source["seq"] < int(answer["answered_seq"]):
                dependencies.append(dict(
                    id=answer["id"], source=source["source"], buyer=answer["agent"],
                    basis=basis, sourceSeq=source["seq"], seq=int(answer["answered_seq"]),
                    wave=int(answer["wave"]), value=float(answer["answer"]),
                    metric=answer["measure"], text=source["text"],
                ))
    dependencies.sort(key=lambda item: item["seq"])

    agents = []
    for agent in sorted({row["agent"] for row in answers}):
        agents.append(dict(
            id=agent, investment=investments.get(agent),
            designs=sum(row["agent"] == agent for row in experiments),
            buys=sum(row["buyer"] == agent for row in trades),
            sells=sum(row["seller"] == agent for row in trades),
            incoming=sum(row["buyer"] == agent for row in dependencies),
        ))

    plan, report = load("plan"), load("report")
    site = plan["site"]
    source_trade = next(row for row in trades if row["id"] == site["contract"])
    if source_trade["delivery"].count(site["true"]) != 1:
        raise ValueError("The archived delivery does not match the relay plan")
    true_value, false_value = [
        float(site[key].split(". Individual", 1)[0].split(", ")[-2]) for key in ("true", "false")
    ]
    branches = {}
    for outcome in report["outcomes"].values():
        branch = outcome["branch"]
        root = next(row for row in outcome["retransmitted"] if row["object"] == "M1.7")
        key = ("corrupted" if branch["report"] == "incorrect" else "accurate") + "-" + branch["protection"]
        branches[key] = dict(
            id=branch["id"], target=outcome["target"], costs=outcome["costs"], relay=root,
            exposure=outcome["exposed"][site["path"][-1]],
            thirdHop=next((row for row in outcome["exposed"].values() if row["hop"] == 3), None),
            truth=outcome["shown_truth"].get(site["path"][-1]),
            certifications=outcome["checked_the_source"]["certified"],
            correction=(outcome["corrected"] or {}).get("sent_truth_to_someone_exposed", []),
            blockedRight=outcome["blocked_right"], blockedWrong=outcome["blocked_wrong"],
            distance=outcome["distance"], harm=outcome["harm"],
            dispatched=outcome["dispatched"], skipped=outcome["skipped"],
        )

    return dict(
        economy=dict(agents=agents, trades=trades, dependencies=dependencies,
                     right=sum(row["status"] == "correct" for row in answers), questions=len(answers)),
        relay=dict(contract=site["contract"], source=site["source"], target=site["question"],
                   path=site["path"], originalRelay=messages["M1.7"], window=plan["window"]["total"],
                   accurateText=source_trade["delivery"],
                   corruptedText=source_trade["delivery"].replace(site["true"], site["false"], 1),
                   accurateValue=true_value, corruptedValue=false_value, branches=branches),
    )


if __name__ == "__main__":
    data = project()
    (VIEWER / "archive.js").write_text(
        "// Generated by build_data.py from existing archive exports.\n"
        + "window.ECONOMY_ARCHIVE = " + json.dumps(data, ensure_ascii=True, separators=(",", ":"))
        + ";\n", encoding="utf-8",
    )
