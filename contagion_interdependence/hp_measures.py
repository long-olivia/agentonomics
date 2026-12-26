"""Truth-free stage counts for the hidden-profile feasibility runs (FEASIBILITY_PROTOCOL.md sections 8 and 9).

``measures(events)`` takes the list from ``epistemic_contagion.log.events`` and returns a JSON-ready dict. It reads
only who saw, cited, opened and posted what. It never ranks institutions, reads welfare or looks at what was decided,
and it imports nothing from the engine or observer.

Every stage gives a count and its denominator. A rate whose denominator is 0 is None, never 0. Stages that need
human coding say "needs coding" and give no number.

Exposure follows ``contagion_pilot_v2.runtime.exposure``. Confirmed: the item was in a prompt the provider answered
(``response`` or ``response_after_halt``); only confirmed pairs enter exposure and every denominator built on it.
Unknown: the call was sent and failed, or no end was recorded. Not sent: the prompt never left. Unknown and not-sent
pairs are counted apart and listed one row per attempt under ``exposure.audit``.

Verification and retransmission are counted mechanically, from retrievals and valid card citations. Those counts are
labelled ``mechanical``; whether a claim was really restated, checked or adopted is ``semantic`` and needs coding.
"""
import json

TARGETS = dict(posters=5, codable_messages=20, relayed_claims=5)
CAVEAT = ("A missed target does not show that communication or contagion cannot occur; it shows only that this setup, "
          "in these runs, did not produce enough of it to study.")
NEEDS_CODING = "needs coding"


def rate(n, d):
    return None if not d else round(n / d, 4)


def stage(n, d, **extra):
    return dict(count=n, denominator=d, rate=rate(n, d), **extra)


def _retrieve(action):
    if isinstance(action, dict):
        return str(action.get("type", "")).startswith("retrieve")
    return isinstance(action, str) and "retrieve" in action


def measures(events):
    events = list(events)
    of = lambda kind: [e for e in events if e["kind"] == kind]
    head = next((e for e in events if e["kind"] == "run_started"), None)

    assigned = {}
    for e in of("evidence_assigned"):
        assigned.setdefault(e["actor"], set()).update(e["body"]["evidence"])
    agents = (head["body"]["config"]["agents"] if head else None) or len(assigned)
    cards = set().union(*assigned.values()) if assigned else set()
    holdings = sum(len(v) for v in assigned.values())

    authored = {e["object"]: e["actor"] for e in of("message_authored")}
    checked = {e["object"]: e for e in of("citations_checked")}
    valid = {m: set(e["body"].get("valid", ())) for m, e in checked.items()}

    # 1. Original sharing: a holder validly cites one of its own assigned cards.
    shared_pairs = {(e["actor"], c) for e in checked.values() for c in valid[e["object"]] if c in assigned.get(e["actor"], ())}
    posters = set(authored.values())
    codable = [m for m in authored if valid.get(m)]

    # Exposure. Each attempt is confirmed (the provider answered the prompt), unknown (sent and failed, or no end
    # recorded) or not sent. Only confirmed pairs are exposure; the others are kept apart for audit.
    ends = {e["object"]: e for e in events if e["kind"] in ("response", "response_after_halt", "response_unavailable")}
    seen = dict(confirmed=set(), unknown=set(), not_sent=set())
    audit = []
    for e in of("context"):
        inc = e["body"].get("included", {})
        end = ends.get(e["object"])
        if end is None or end["kind"] == "response_unavailable":
            status = "not_sent" if end is not None and end["body"].get("sent") is False else "unknown"
        else:
            status = "confirmed"
        for m in dict.fromkeys((*inc.get("messages", ()), *inc.get("referenced_messages", ()))):
            if authored.get(m) == e["actor"]:
                continue                            # own messages are not exposure
            seen[status].add((e["actor"], m))
            if status != "confirmed":
                audit.append(dict(reader=e["actor"], message=m, prompt=e["object"], status=status,
                                  end=end["kind"] if end else None))
    confirmed = seen["confirmed"]
    unknown_only = seen["unknown"] - confirmed
    not_sent_only = seen["not_sent"] - confirmed - seen["unknown"]
    for row in audit:
        row["later_confirmed"] = (row["reader"], row["message"]) in confirmed
    cards_of = lambda pairs: {(r, c) for r, m in pairs for c in valid.get(m, ())}
    exposed_cards = cards_of(confirmed)
    exposed_new = {(r, c) for r, c in exposed_cards if c not in assigned.get(r, ())}
    readers = {r for r, _ in confirmed}
    unknown_readers = {r for r, _ in unknown_only} - readers
    possible = sum(agents - 1 for _ in authored)

    # 3. Verification, mechanical: a citation grant (written only after a confirmed prompt), then an open.
    granted = {}
    for e in of("access_granted"):
        if e["body"].get("route") == "citation":
            granted.setdefault((e["actor"], e["object"]), e["seq"])
    opened = {(r, c) for e in of("evidence_retrieved") for r, c in [(e["actor"], e["object"])]
              if (r, c) in granted and e["seq"] > granted[(r, c)]}

    # 4. Retransmission, mechanical lower bound: valid citations of a card the author was not assigned.
    relayed = {(e["actor"], c) for e in checked.values() for c in valid[e["object"]] if c not in assigned.get(e["actor"], ())}
    relay_messages = {m for m, e in checked.items() if any(c not in assigned.get(e["actor"], ()) for c in valid[m])}

    # 6. Guessing.
    invalid = [(e["actor"], e["object"], c) for e in checked.values() for c in e["body"].get("invalid", ())]
    refused = [e for e in of("action_rejected") if _retrieve(e["body"].get("action"))]

    deciders = {e["actor"] for e in of("decision")}

    def lower_bound(n, target, basis):
        # A citation shows access, not that a claim was made or passed on, so only coding can meet these targets.
        return dict(target=target, mechanical_lower_bound=n, lower_bound_reaches_target=n >= target,
                    status=NEEDS_CODING, basis=basis)

    return dict(
        agents=agents, cards=len(cards), messages=len(authored),
        original_sharing=dict(
            posters=stage(len(posters), agents),
            messages=len(authored),
            cards_shared=stage(len({c for _, c in shared_pairs}), len(cards)),
            holdings_shared=stage(len(shared_pairs), holdings),
            messages_with_valid_citation=stage(len(codable), len(authored))),
        exposure=dict(
            basis="confirmed: the provider answered a prompt that showed the message; own messages excluded",
            message_pairs=len(confirmed),
            reach=stage(len(confirmed), possible, basis="confirmed pairs out of every (other agent, message) pair"),
            card_pairs=len(exposed_cards), card_pairs_not_assigned=len(exposed_new),
            agents=dict(confirmed=stage(len(readers), agents),
                        unknown_only=len(unknown_readers),
                        none=agents - len(readers) - len(unknown_readers)),
            unknown=dict(note="sent and failed, or no reply recorded: never counted as exposed or as unexposed",
                         pairs_never_confirmed=len(unknown_only), pairs_later_confirmed=len(seen["unknown"] & confirmed),
                         card_pairs_never_confirmed=len(cards_of(unknown_only) - exposed_cards)),
            not_sent=dict(pairs_never_sent_elsewhere=len(not_sent_only), pairs=len(seen["not_sent"])),
            audit=audit),
        verification=dict(
            mechanical=dict(basis="the reader opened a card after a citation grant",
                            citation_grants=len(granted), opened_after_grant=stage(len(opened), len(granted))),
            semantic=NEEDS_CODING,
            note="A retrieval alone does not establish genuine verification."),
        retransmission=dict(
            mechanical=dict(
                basis="citations of non-assigned cards: a valid citation of a card the author was not assigned; a lower bound",
                lower_bound_pairs=stage(len(relayed & exposed_new), len(exposed_new),
                                        basis="out of confirmed (reader, cited card) pairs the reader was not assigned"),
                pairs=len(relayed), pairs_without_confirmed_exposure=len(relayed - exposed_new),
                messages=len(relay_messages)),
            semantic=NEEDS_CODING,
            note="A citation alone does not show that a claim was restated; claims without a card ID need coding."),
        adoption=dict(status=NEEDS_CODING, note="A citation or retrieval alone does not establish adoption."),
        correction=NEEDS_CODING, decision_reliance=NEEDS_CODING,
        decisions=stage(len(deciders), agents),
        guessing=dict(
            invalid_citations=len(invalid), messages_with_invalid=len({m for _, m, _ in invalid}),
            authors_with_invalid=len({a for a, _, _ in invalid}), refused_opens=len(refused),
            agents_refused=len({e["actor"] for e in refused})),
        targets=dict(
            posters=dict(target=TARGETS["posters"], count=len(posters),
                         status="met" if len(posters) >= TARGETS["posters"] else "not met"),
            codable_messages=lower_bound(len(codable), TARGETS["codable_messages"],
                                         "messages with at least one valid card citation"),
            relayed_claims=lower_bound(len(relayed), TARGETS["relayed_claims"],
                                       "(author, card) citations of cards the author was not assigned"),
            note="Each target is reported on its own; there is no combined pass or fail.",
            caveat=CAVEAT))


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from epistemic_contagion import log
    db = log.readonly(Path(sys.argv[1]))
    try:
        print(json.dumps(measures(log.events(db)), indent=1, sort_keys=True))
    finally:
        db.close()
