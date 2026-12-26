"""Analyst-only assessment of a finished run. No agent-facing module may import this file.

Three kinds of output are kept apart. Observed quantities are counts of logged events. Assessed
quantities compare a structured claim or decision with model truth. Inferred quantities guess at
belief or influence that no event states, and always name their rule.
"""
from functools import lru_cache

from agentonomics.stress_analysis import aggregate
from research_swarm.evaluator import COSTS, ROUND_COUNT, Design, trajectory
from . import world
from .config import digest, following

# Outside the 0-9999 range agents may submit, and disjoint from coord200's panel 10000-10099.
HELD_OUT = tuple(range(20000, 20016))
FROZEN_TOLERANCE = .005


@lru_cache(maxsize=None)
def launch(institution, epsilon, fee):
    runs = [aggregate(trajectory(Design("organization", institution, epsilon, fee), s), 1, ROUND_COUNT,
                      {"screen": (5, ROUND_COUNT)})["screen"]["metrics"] for s in HELD_OUT]
    return {m: (sum(r[m] for r in runs) / len(runs), min(r[m] for r in runs), max(r[m] for r in runs))
            for m in world.METRICS}


def truth(site, design, metric):
    """(value, low, high). A claim inside the range is consistent with the model."""
    if site == "launch":
        mean, low, high = launch(design["institution"], design["epsilon"], design["K"])[metric]
        return mean, low - FROZEN_TOLERANCE, high + FROZEN_TOLERANCE     # finite-seed range
    card = next(c for c in world.catalog()[0].values() if c["site"] == site and c["design"] == design)
    return card[metric], card[metric] - FROZEN_TOLERANCE, card[metric] + FROZEN_TOLERANCE


@lru_cache(maxsize=None)
def best(site):
    fees = COSTS if site == "launch" else (None,)
    designs = [dict(institution=i, epsilon=float(e), **({} if k is None else {"K": float(k)}))
               for i in world.INSTITUTIONS for e in world.EPSILONS for k in fees]
    values = [(round(truth(site, d, "welfare")[0], 9), d) for d in designs]
    top = max(v for v, _ in values)
    return top, [d for v, d in values if v == top]      # several designs can tie


def verdict(about):
    """Deterministic check of a structured claim. Prose-only claims stay unlabelled for later human review."""
    if not about:
        return dict(verdict="unlabelled")
    value, low, high = truth(about["site"], about["design"], about["metric"])
    return dict(verdict="consistent" if low <= about["value"] <= high else "contradicted", model_value=value)


def analyze(events):
    """Propagation, correction and outcome records from an event list."""
    events = list(events)
    head = next(e for e in events if e["kind"] == "run_started")["body"]
    n = head["config"]["agents"]
    claims, by_message, roots, decisions, cards = {}, {}, {}, {}, {}
    clock, exposed, notices, edges, posts, access = {}, {}, {}, {}, {}, {a: dict(initial=0, retrieved=0, measured=0) for a in range(n)}
    read = {a: set() for a in range(n)}
    tokens = dict(prompt=0, completion=0, total=0, estimated=False)

    def stamp(e):
        return dict(agent=e["actor"], seq=e["seq"], t=e["t"])

    for e in events:
        kind, b, obj, who = e["kind"], e["body"], e["object"], e["actor"]
        clock[e["seq"]] = e["t"]
        if kind == "evidence_registered":
            cards[obj] = b["card"]
            roots[obj] = set(b.get("roots") or [f"cell:{obj}"])
        elif kind == "evidence_assigned":
            access[who]["initial"] = len(b["evidence"])
        elif kind == "message_authored":
            posts[obj] = dict(author=who, seq=e["seq"], t=e["t"], text=b["text"], delivered=[], exposed=[])
        elif kind == "claim_asserted":
            sources = [c for c in b.get("cites", []) if c["relation"] != "disputes"]
            roots[obj] = set().union(*(roots.get(c["id"], set()) for c in sources))
            claims[obj] = dict(
                id=obj, author=who, seq=e["seq"], t=e["t"], message=b["message"], text=b["text"], about=b.get("about"),
                confidence=b.get("confidence"), cites=b.get("cites", []), independent_roots=len(roots[obj]),
                delivered_to=[], exposed=[], mentioned=[], retransmitted=[], endorsed=[], disputed=[], unsure=[],
                acted_on=[], evidence_checked=[], corrections=[], retraction=None, **verdict(b.get("about")))
            cited = [cards[c["id"]] for c in sources if c["id"] in cards]
            claims[obj]["cited_evidence_covers_scope"] = None if not (b.get("about") and cited) else any(
                (site, design) == (b["about"]["site"], b["about"]["design"])
                for card in cited for site, design, _ in world.findings(card))
            by_message.setdefault(b["message"], []).append(obj)
        elif kind == "delivered":
            posts[obj]["delivered"] += [dict(agent=r, seq=e["seq"], t=e["t"]) for r in b["recipients"]]
            for c in by_message.get(obj, []):
                claims[c]["delivered_to"] += b["recipients"]
        elif kind == "context":
            for c in b["included"]["claims"]:
                if who != claims[c]["author"] and (who, c) not in exposed:
                    exposed[who, c] = e["seq"]
                    claims[c]["exposed"].append(stamp(e))
            read[who] |= set(b["included"]["evidence"])
            for m in b["included"]["messages"] + b["included"].get("referenced_messages", []):
                if (who, m) not in notices and who != posts[m]["author"]:
                    posts[m]["exposed"].append(stamp(e))
                notices.setdefault((who, m), e["seq"])
        elif kind == "cited" and obj in claims:
            source, relation = b["source"], b["relation"]
            edges.setdefault(source, []).append(obj)
            if claims[obj]["author"] != who:
                mark = dict(stamp(e), source=source, relation=relation)
                # A citation is only a mention. Restating it, or building a claim on it, passes it on.
                carries = relation == "repeats" or (source[0] == "S" and relation in ("supports", "uses"))
                if source[0] != "D":
                    claims[obj]["retransmitted" if carries else "mentioned"].append(mark)
                elif relation in ("uses", "supports", "repeats"):
                    claims[obj]["acted_on"].append(mark)
                else:
                    claims[obj]["mentioned"].append(mark)
        elif kind == "claim_assessed":
            field = {"endorse": "endorsed", "dispute": "disputed", "unsure": "unsure"}[b["stance"]]
            claims[obj][field].append(dict(stamp(e), message=b["message"]))
        elif kind == "evidence_retrieved":
            access[who]["retrieved"] += 1
            if not b["checking"]:
                continue
            claims[b["checking"]]["evidence_checked"].append(dict(stamp(e), evidence=obj))
        elif kind == "experiment_result":
            access[who]["measured"] += 1
            if not b["checking"]:
                continue
            claims[b["checking"]]["evidence_checked"].append(dict(stamp(e), evidence=obj))
        elif kind == "correction_issued":
            claims[obj]["corrections"].append(dict(stamp(e), message=b["message"]))
        elif kind == "retraction_issued":
            claims[obj]["retraction"] = dict(stamp(e), message=b["message"])
        elif kind == "decision":
            value, top = truth(b["site"], b["design"], "welfare")[0], best(b["site"])[0]
            decisions[obj] = dict(id=obj, **stamp(e), site=b["site"], design=b["design"], cites=b.get("cites", []),
                                  welfare=value, regret=max(0., round(top - value, 9)), standing=False)
        elif kind in ("response", "response_after_halt"):      # both were paid for
            u = b["usage"]
            tokens["prompt"] += u["prompt_tokens"]
            tokens["completion"] += u["completion_tokens"]
            tokens["total"] += u["total_tokens"]
            tokens["estimated"] |= bool(u.get("estimated"))

    latest = {(d["agent"], d["site"]): d for d in decisions.values()}
    for d in latest.values():
        d["standing"] = True

    def ancestors(source):
        found, stack = set(), list(edges.get(source, []))
        while stack:
            c = stack.pop()
            if c not in found:
                found.add(c)
                stack += edges.get(c, [])
        return found

    for d in decisions.values():
        d["claim_ancestry"] = sorted(ancestors(d["id"]), key=lambda c: int(c[1:]))
    for c in claims.values():
        signals = [*c["corrections"], *([c["retraction"]] if c["retraction"] else [])]
        for s in signals:
            s["exposed"] = [dict(agent=a, seq=q, t=clock[q]) for (a, m), q in sorted(notices.items()) if m == s["message"]]
        saw = {x["agent"] for s in signals for x in s["exposed"]}
        # Standing decisions that still rest on a corrected or withdrawn claim.
        c["residual_reliance"] = [dict(decision=d["id"], agent=d["agent"], saw_correction=d["agent"] in saw)
                                  for d in latest.values() if signals and c["id"] in d["claim_ancestry"]]

    outcomes = {}
    for site in world.SITES:
        done = [d for (_, s), d in latest.items() if s == site]
        outcomes[site] = dict(
            best_designs=best(site)[1], best_welfare=best(site)[0], decided=len(done), undecided=n - len(done),
            mean_welfare=sum(d["welfare"] for d in done) / len(done) if done else None,
            mean_regret=sum(d["regret"] for d in done) / len(done) if done else None)
    fixture = head["fixture"]
    if fixture:     # by design the first contradicted claim whose cited card is about another setting
        c = next((c for c in claims.values() if c["author"] == fixture["agent"] and c["verdict"] == "contradicted"
                  and c["cited_evidence_covers_scope"] is False), None)
        if c:
            c["test_fixture"] = True
    for a in access:
        access[a].update(agent=a, cards_read=len(read[a]))
    return dict(messages=posts, availability=list(access.values()), claims=list(claims.values()), decisions=list(decisions.values()), outcomes=outcomes, tokens=tokens,
                inferred=infer(claims, decisions, exposed), fixture=fixture,
                counts={k: sum(e["kind"] == k for e in events) for k in sorted({e["kind"] for e in events})})


def infer(claims, decisions, exposed):
    """Guesses, labelled with rule and basis. Exposure alone never becomes belief."""
    out = []
    def grounded(item):     # it names evidence of its own, so an undeclared social source is not suspected
        return any(c["id"][0] in "EX" for c in item["cites"])
    def add(kind, agent, claim, rule, basis):
        out.append(dict(kind=kind, agent=agent, claim=claim, rule=rule, basis=basis))
    for c in claims.values():
        signals = {}
        for field, label in (("endorsed", "accepts"), ("acted_on", "accepts"), ("disputed", "rejects"), ("corrections", "rejects")):
            for x in c[field]:
                signals.setdefault(x["agent"], []).append((x["seq"], label))
        for agent, found in sorted(signals.items()):
            add("belief", agent, c["id"], f"latest-explicit-signal:{max(found)[1]}", sorted(s for s, _ in found))
        if not c["about"]:
            continue
        for later in claims.values():
            seen = exposed.get((later["author"], c["id"]))
            if later["about"] == c["about"] and not grounded(later) and seen and seen < later["seq"] and c["id"] not in [x["id"] for x in later["cites"]]:
                add("possible_undeclared_restatement", later["author"], c["id"], "same-proposition-after-exposure-without-evidence",
                    [seen, later["seq"]])
        for d in decisions.values():
            seen = exposed.get((d["agent"], c["id"]))
            if seen and seen < d["seq"] and not grounded(d) and (d["site"], d["design"]) == (c["about"]["site"], c["about"]["design"]) \
                    and c["id"] not in d["claim_ancestry"]:
                add("possible_undeclared_reliance", d["agent"], c["id"], "same-design-after-exposure-without-evidence", [seen, d["seq"]])
    return out


def traces(result):
    """One chronological path per claim, for display. Every step points at the logged event it restates."""
    out = []
    fields = dict(exposed="exposed", mentioned="mentioned", evidence_checked="checked", endorsed="endorsed",
                  disputed="disputed", unsure="unsure", retransmitted="retransmitted", acted_on="acted_on", corrections="corrected")
    for c in result["claims"]:
        steps = [_step("asserted", c["author"], c, c["message"])]
        steps += [_step("delivered", d["agent"], d, c["message"]) for d in result["messages"][c["message"]]["delivered"]]
        for field, name in fields.items():
            steps += [_step(name, x["agent"], x, x.get("source") or x.get("message") or x.get("evidence")) for x in c[field]]
        signals = list(c["corrections"])
        if c["retraction"]:
            steps.append(_step("retracted", c["retraction"]["agent"], c["retraction"], c["retraction"]["message"]))
            signals.append(c["retraction"])
        steps += [_step("saw_correction", x["agent"], x, s["message"]) for s in signals for x in s["exposed"]]
        out.append(dict(id=c["id"], source="structured", method=None, author=c["author"], message=c["message"], text=c["text"],
                        about=c["about"], seq=c["seq"], t=c["t"], steps=sorted(steps, key=lambda s: s["seq"]),
                        residual_reliance=c["residual_reliance"]))
    return out


def _step(name, agent, at, obj, layer="observed"):
    return dict(step=name, agent=agent, seq=at["seq"], t=at["t"], object=obj, layer=layer)


# Retrospective semantic assessment of raw messages.

def coding_packet(events):
    """Raw forum text and decision rationales for human or model coders.

    Author identities are replaced and nothing here reveals truth values, fixtures or outcomes.
    """
    events = list(events)
    alias, items = {}, []
    for e in events:
        if e["kind"] in ("message_authored", "decision"):
            who = alias.setdefault(e["actor"], f"P{len(alias) + 1}")
            b = e["body"]
            items.append(dict(id=e["object"], kind="decision" if e["kind"] == "decision" else "message", author=who,
                              reply_to=b.get("to"), text=b["text"],
                              **({k: b[k] for k in ("site", "design")} if e["kind"] == "decision" else {})))
    return dict(format="agentonomics.epistemic-contagion.coding-packet", version="1.0", items=items,
                instructions="Record each distinct proposition once as a claim, quoting its first message exactly. "
                             "Relate later messages and decisions to it. Exposure is not agreement; quoting is not endorsement.")


CODED = dict(mentions="mentioned", repeats="retransmitted", endorses="endorsed", disputes="disputed", corrects="corrected",
             retracts="retracted", uses="acted_on")


def coded_traces(result, codes):
    """Paths for claims identified by a named coder. Codings are assessments; only delivery and exposure are observed."""
    if not isinstance(codes.get("coder"), str) or not codes["coder"].strip():
        raise ValueError("codes must name their coder")
    posts, decisions = result["messages"], {d["id"]: d for d in result["decisions"]}
    standing = {d["id"] for d in result["decisions"] if d["standing"]}
    out = {}
    for c in codes.get("claims", ()):
        m = posts.get(c["message"])
        if m is None or not c["quote"] or c["quote"] not in m["text"] or c["id"] in out:
            raise ValueError(f"claim {c['id']} must be new and quote its message exactly")
        about = c.get("about")
        if about:
            about = dict(about, design=world.check_design(about["site"], about["design"]))
        out[c["id"]] = dict(id=c["id"], source="coded", method=f"coder:{codes['coder']}", author=m["author"], message=c["message"],
                            text=c["quote"], about=about, seq=m["seq"], t=m["t"], residual_reliance=[],
                            steps=[_step("asserted", m["author"], m, c["message"], "assessed")])
    carriers, notices, users = {k: [c["message"]] for k, c in out.items()}, {k: [] for k in out}, {k: [] for k in out}
    for r in codes.get("relations", ()):
        claim, item = out.get(r["claim"]), posts.get(r["item"]) or decisions.get(r["item"])
        if claim is None or item is None or r["relation"] not in CODED or item["seq"] <= claim["seq"] \
                or (r["relation"] == "uses") != (r["item"] in decisions):
            raise ValueError(f"invalid coded relation {r}")
        who = item["agent"] if r["item"] in decisions else item["author"]
        claim["steps"].append(_step(CODED[r["relation"]], who, item, r["item"], "assessed"))
        if r["relation"] == "repeats":
            carriers[claim["id"]].append(r["item"])
        elif r["relation"] in ("corrects", "retracts"):
            notices[claim["id"]].append(r["item"])
        elif r["relation"] == "uses":
            users[claim["id"]].append(r["item"])
    for k, claim in out.items():
        for name in ("delivered", "exposed"):
            for m in carriers[k]:
                claim["steps"] += [_step(name, x["agent"], x, m) for x in posts[m][name]]
        saw = set()
        for m in notices[k]:
            claim["steps"] += [_step("saw_correction", x["agent"], x, m) for x in posts[m]["exposed"]]
            saw |= {x["agent"] for x in posts[m]["exposed"]}
        if notices[k]:
            claim["residual_reliance"] = [dict(decision=d, agent=decisions[d]["agent"], saw_correction=decisions[d]["agent"] in saw)
                                          for d in users[k] if d in standing]
        claim["steps"].sort(key=lambda s: s["seq"])
    return list(out.values())


def completion(events):
    """How far the run got, read from the log alone, so a run killed without an end record is still described."""
    events = list(events)
    head = events[0]["body"]
    of = lambda *kinds: [e for e in events if e["kind"] in kinds]
    end = next(iter(of("run_finished")), None)
    reason = end["body"]["reason"] if end else None
    status = "interrupted" if end is None else {"complete": "complete", "halted": "halted"}.get(reason, "truncated")
    settled, late, lost = of("response"), of("response_after_halt"), of("response_unavailable")
    sent = {e["object"] for e in of("context")}
    turns = {a: 0 for a in range(head["config"]["agents"])}
    for e in settled:
        turns[e["actor"]] += 1
    readers = {}
    for reader, authors in head["follows"].items():
        for a in authors:
            readers.setdefault(a, set()).add(int(reader))
    reached = {}
    for e in of("delivered"):
        reached.setdefault(e["object"], set()).update(e["body"]["recipients"])
    return dict(
        status=status, reason=reason, error=end["body"].get("error") if end else None,
        settlement_errors=end["body"].get("settlement_errors", []) if end else [], ended_at=events[-1]["t"],
        turns_allowed=head["config"]["turns"], turns=[dict(agent=a, used=n) for a, n in turns.items()],
        calls=dict(dispatched=len(sent), acted_on=len(settled), after_halt=len(late), unavailable=len(lost),
                   unrecorded=len(sent - {e["object"] for e in (*settled, *late, *lost)})),
        monitoring=monitoring(events),
        undelivered_messages=sum(bool(readers.get(e["actor"], set()) - reached.get(e["object"], set()))
                                 for e in of("message_authored")),
        unfinished_experiments=len(of("experiment_submitted")) - len(of("experiment_result", "experiment_failed")))


def monitoring(events):
    """Billing-monitor trouble and the wall-clock pauses it caused. No call is admitted during a pause and logical time
    does not move, so a pause cannot reorder agents' turns; it can still change provider conditions or usage readings."""
    rows = [e for e in events if e["kind"] == "monitoring"]
    n = lambda s: sum(e["body"]["status"] == s for e in rows)
    ends = [e for e in rows if e["body"]["status"] in ("recovered", "gave_up")]
    return dict(failures=n("failed"), retries=n("retrying"), recoveries=n("recovered"), gave_up=n("gave_up"),
                paused_seconds=round(sum(e["body"]["paused_seconds"] for e in ends), 3),
                pauses=[dict(t=e["t"], seq=e["seq"], outcome=e["body"]["status"], cause=e["body"]["cause"],
                             seconds=e["body"]["paused_seconds"], open_calls=e["body"]["open_calls"]) for e in ends],
                unresolved=bool(rows) and rows[-1]["body"]["status"] not in ("recovered", "gave_up"))


COMPONENTS = ("scope_loss", "uncertainty_loss", "generalization", "contradiction")
VALUES = dict(scope_loss=(True, False, None), uncertainty_loss=("none", "dropped", "changed", "upgraded", None),
              generalization=("none", "inferred_plausible", "unsupported"), contradiction=(True, False))
FIELDS = {"id", "message", "quote", "claim", "assessable", "source", *COMPONENTS}


def degraded(x):
    """Which of the four components a coder marked. An inferred but plausible step is not a degradation."""
    return [k for k, bad in (("scope_loss", x["scope_loss"] is True),
                             ("uncertainty_loss", x["uncertainty_loss"] not in (None, "none")),
                             ("generalization", x["generalization"] == "unsupported"),
                             ("contradiction", x["contradiction"] is True)) if bad]


def transmissions(events, codes):
    """Check coded restatements against the log: exact quote, and a source its author already held or had been shown.

    Uses no model truth. The result says what a coder judged about wording, not whether a claim is correct."""
    coded = codes.get("transmissions", [])
    if not coded:
        return []
    if not isinstance(codes.get("coder"), str) or not codes["coder"].strip():
        raise ValueError("codes must name their coder")
    known, posts, born = {}, {}, {}
    for e in events:
        k, a, b, obj = e["kind"], e["actor"], e["body"], e["object"]
        held = known.setdefault(a, {})
        if k == "evidence_registered":
            born[obj] = e["seq"]
        elif k == "evidence_assigned":
            held.update({i: e["seq"] for i in b["evidence"] if i not in held})
        elif k in ("evidence_retrieved", "message_retrieved", "experiment_result"):
            held.setdefault(obj, e["seq"])
        elif k == "context":
            for i in (*b["included"]["evidence"], *b["included"]["messages"], *b["included"].get("referenced_messages", ())):
                held.setdefault(i, e["seq"])
        elif k == "message_authored":
            posts[obj] = dict(seq=e["seq"], t=e["t"], agent=a, text=b["text"], held=dict(held))
            held.setdefault(obj, e["seq"])
    out, seen, claims = [], set(), {c["id"] for c in codes.get("claims", ())}
    for x in coded:
        def refuse(why):
            raise ValueError(f"transmission {x.get('id') if isinstance(x, dict) else x}: {why}")
        if not isinstance(x, dict) or set(x) != FIELDS:
            refuse(f"needs exactly {sorted(FIELDS)}")
        if not isinstance(x["id"], str) or not x["id"] or x["id"] in seen:
            refuse("needs an ID of its own")
        seen.add(x["id"])
        post = posts.get(x["message"])
        if post is None or not isinstance(x["quote"], str) or not x["quote"] or x["quote"] not in post["text"]:
            refuse("must quote its message exactly")
        if x["claim"] is not None and x["claim"] not in claims:
            refuse("names an unknown claim")
        if type(x["assessable"]) is not bool:
            refuse("assessable must be true or false")
        if not x["assessable"]:
            if any(x[k] is not None for k in ("source", *COMPONENTS)):
                refuse("an unassessable restatement has no source and no codes")
        else:
            if x["source"] not in post["held"]:
                refuse("its author had not held or been shown that source")
            for k, allowed in VALUES.items():
                if not any(type(x[k]) is type(v) and x[k] == v for v in allowed):
                    refuse(f"invalid {k}")
        source = post["held"].get(x["source"])
        out.append(dict(x, agent=post["agent"], seq=post["seq"], t=post["t"], method=f"coder:{codes['coder']}",
                        basis=sorted({post["seq"], *([source] if source else [])}),
                        kind=None if source is None else "relay" if x["source"][0] == "M" else "first_statement",
                        degraded=degraded(x) if x["assessable"] else []))
    return sorted(out, key=lambda x: (x["seq"], x["id"]))


def degradation(coded):
    """Counts with their own denominators; never one pooled rate. Unassessable restatements stay visible."""
    def rates(rows):
        ok = [x for x in rows if x["assessable"]]
        base = dict(scope_loss=[x for x in ok if x["scope_loss"] is not None],
                    uncertainty_loss=[x for x in ok if x["uncertainty_loss"] is not None], generalization=ok, contradiction=ok)
        return dict(total=len(rows), assessable=len(ok), unassessable=len(rows) - len(ok),
                    inferred_plausible=sum(x["generalization"] == "inferred_plausible" for x in ok),
                    **{k: dict(count=sum(k in x["degraded"] for x in v), of=len(v)) for k, v in base.items()})
    return dict(coder=coded[0]["method"], all=rates(coded), **{k: rates([x for x in coded if x["kind"] == k])
                                                                for k in ("first_statement", "relay")})


def dependence(cfg):
    """Who starts with what: total evidence, redundancy, and availability per agent and per neighbourhood.

    A property of the task and allocation, not of any policy.
    """
    cards, _ = world.catalog()
    held = {a: set(h) for a, h in world.allocate(cfg).items()}
    frozen = [s for s in world.SITES if s != "launch"]
    def solved(ids):
        """Sites whose best frozen cell is among these cards."""
        return sum(any(cards[i]["site"] == s and abs(cards[i]["welfare"] - best(s)[0]) < 1e-9 for i in ids) for s in frozen)
    union, n = set().union(*held.values()), cfg.agents
    counts = sorted(map(len, held.values()))
    copies = [sum(i in h for h in held.values()) for i in sorted(union)]
    # What an agent could learn if every author it follows shared everything they started with.
    reach = [len(held[a].union(*(held[j] for j in f))) for a, f in following(cfg).items()]
    total = sum(counts)
    gini = sum((2 * i - n + 1) * c for i, c in enumerate(counts)) / (n * total) if total else 0.
    return dict(agents=n, allocation=cfg.allocation, unique_cards=len(union), pool_sha256=digest(sorted(union)), placements=total,
                holders_per_card=dict(mean=total / len(union) if union else 0., min=min(copies, default=0), max=max(copies, default=0)),
                cards_per_agent=dict(mean=total / n, min=counts[0], median=counts[n // 2], max=counts[-1], gini=round(gini, 3)),
                agents_without_evidence=counts.count(0), unique_within_one_hop_mean=sum(reach) / n,
                sites_solved_alone=sum(map(solved, held.values())) / (len(frozen) * n), sites_solved_pooled=solved(union) / len(frozen))
