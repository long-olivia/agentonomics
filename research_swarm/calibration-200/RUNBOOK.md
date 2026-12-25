# coord200 operator runbook

Prepared 2026-12-25 for implementation commit `5723277956c9b7cb1935024625a1f207602c5351` and workflow `c101b1be708983cf8b1c858c28657889a9c7c854f474e6322e9a742dc3049fd5`. **Nothing here is authorized until the owner authorizes it in writing for this commit and these manifests.** Run every block in the operator's own terminal, from the repository root, with bash. Coding agents must not run sections 2–6.

Frozen order: (1) `coord200-combined`, (2) `coord200-separate`. **Run each condition in its own fresh UTC day.** Section 0 explains why.

## 0. Token headroom

| Basis | Value |
|---|---|
| Pilot 2 actual tokens per call (200 calls) | mean 1,447, sd 203, p95 1,632, max 1,703 |
| Pilot 2 reservation per call | mean 5,617 (about 3.9× actual), max 6,450 |
| New harness reservation | prompt UTF-8 bytes + 512 + 768. Mock prompts are 2.7–3.8 KB. Live prompts grow with mail and receipts: state is truncated above 18 KB, and a request reserving more than 24,000 halts the run. |
| Expected actual per condition | 100 calls × 1,447 × 1.5 for longer contexts ≈ **220,000** |
| Hard ceiling per condition | **250,000** lifetime: settled tokens + pending reservations + uncertain holds. If calls average more than about 2,500 tokens, admission stops before 100 calls. That is a real stop, not a failure. Do not top up. |
| Daily admission check | local charged today + organization usage today (the same tokens counted twice) + next reservation ≤ **1,000,000** |
| Worst case for one condition in a fresh UTC day | 250k local + 250k organization ≈ 500k. Leaves about 476k for any other organization traffic that day after one maximum 24k reservation. |
| Both conditions in one UTC day | 500k + 500k reaches the 1,000,000 cap. The second condition would be blocked by the daily cap rather than its own limits. Blocked investigators wait until midnight UTC and resume if the grant is still valid; otherwise grant expiry halts the run. Either way the two arms would be treated unequally. **Do not do this.** |
| Today, 2026-12-25 UTC | The local ledger already holds 295,867 tokens today, plus matching organization usage. Not a valid day for either condition. |

Start a condition early in a UTC day, for example after 00:15 UTC. New calls are blocked in the last 2 minutes of each day, and a call that crosses midnight counts against both days. The complimentary daily allowance itself (stated as 10M for this model tier in the [operations guide](../README.md)) must be confirmed in the dashboard. The 1,000,000 cap is a local safeguard, not that allowance.

## 1. Offline preflight (no network)

```bash
cd "$(git rev-parse --show-toplevel)"
# Later documentation-only commits are allowed. The frozen implementation commit must be an ancestor of HEAD,
# and no fingerprinted, frozen or manifest file may differ from it, either committed or in the working tree.
impl=5723277956c9b7cb1935024625a1f207602c5351
frozen=(RESEARCH_MEMO.md agentonomics research_swarm/evaluator.py research_swarm/store.py research_swarm/live.py research_swarm/__main__.py research_swarm/investigator research_swarm/confirmation.py research_swarm/test_confirmation.py research_swarm/calibration-200/combined.json research_swarm/calibration-200/separate.json research_swarm/calibration-200/confirmation_panel.json research_swarm/calibration-200/CONFIRMATION_PROTOCOL.md research_swarm/calibration-200/RUBRIC.md research_swarm/calibration-200/SHA256SUMS)
git merge-base --is-ancestor "$impl" HEAD && git diff --quiet "$impl" -- "${frozen[@]}" && echo "implementation commit OK (HEAD $(git rev-parse --short HEAD))"
test "$(python3 -c 'from research_swarm.investigator import work;print(work.fingerprint())')" = c101b1be708983cf8b1c858c28657889a9c7c854f474e6322e9a742dc3049fd5 && echo "fingerprint OK"
common=(--arm swarm --agents 5 --turns 20 --profile pilot --archive on-demand --budget 250000 --daily-cap 1000000)
for c in combined separate; do python3 -m research_swarm.investigator manifest --study "coord200-$c" --submission "$c" "${common[@]}" | diff -u "research_swarm/calibration-200/$c.json" - && echo "$c manifest OK"; done
python3 -m research_swarm.confirmation verify
shasum -a 256 research_swarm/state/baselines/pilot2/live.sqlite artifacts/*/frozen_manifest.json
python3 -m pytest -q tests research_swarm
ls research_swarm/state/investigator | grep coord200 && echo "NOT FRESH: stop" || echo "fresh"
```

Expected: Pilot 2 snapshot `32a63dad…ce4e`, and manifests as listed in the [handoff](../HANDOFF.md). 885 tests pass.

## 2. Manual dashboard checks (operator, before each condition)

Record each check with its UTC time, privately.

1. Complimentary data-sharing eligibility covers `gpt-5.4-mini-2026-03-17` on the exact project you will use. Data sharing with the provider is enabled for that project.
2. The balance is positive.
3. Today's organization usage leaves at least 500,000 tokens of the local 1,000,000 cap. Coordinate so no other traffic uses the shared allowance.
4. **Project costs for yesterday and today are exactly $0.** The gate halts on any cost for the project in either bucket, and on any cost not attributed to a project. Live traffic ran on 2026-12-25, and a legacy run halted at 19:02:53 UTC that day.
   - If the dashboard shows a nonzero project cost for 2026-12-25, a run on 2026-12-26 will halt at the first monitor check.
   - Either wait until a day whose yesterday and today are both $0, or add an `acknowledged_cost` that you have verified (format in `research_swarm/live.py`). Never derive it from a charge without checking the dashboard.
5. You authorize unattended operation for the duration of the grant.

## 3. Credentials (operator terminal only)

Export the four variables privately: shell history off, no files. Then check presence only:

```bash
for v in OPENAI_API_KEY OPENAI_ADMIN_KEY OPENAI_ORG_ID OPENAI_PROJECT_ID; do [ -n "${!v}" ] && echo "$v set" || echo "$v MISSING"; done
case "$OPENAI_PROJECT_ID" in proj_*) echo "project format OK";; *) echo "bad project ID";; esac
```

## 4. Grant for one condition (operator only)

Set `c=combined` (first) or `c=separate` (second). The script copies the scope from the frozen manifest. Organization and project come from your environment. Running it is your attestation that the section 2 checks passed. It writes no keys. It refuses to overwrite an existing grant or to issue one before the last halt or uncertain marker. It replaces the file atomically with mode 0600.

```bash
c=combined   # second time: c=separate
python3 - "$c" <<'PY'
import json, os, sqlite3, sys, time
from pathlib import Path
c = sys.argv[1]; assert c in ("combined", "separate")
m = json.loads(Path(f"research_swarm/calibration-200/{c}.json").read_text())
state = Path("research_swarm/state"); d = state/"investigator"; target = d/"authorization.json"
assert not target.exists(), "remove the previous grant only after its run has stopped and been reconciled"
led = sqlite3.connect((state/"live.sqlite").resolve().as_uri()+"?mode=ro", uri=True)
stopped = led.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
pending = led.execute("SELECT count(*) FROM calls WHERE status='pending'").fetchone()[0]
led.close(); assert pending == 0, "pending calls: inspect before issuing"
now = int(time.time()); assert now > stopped, "issue after the last halt"
w = m["workflow"]
grant = dict(workflow=w, turns=m["turns"], study=w["study"], arm=w["arm"], agents=w["agents"],
             budget=w["budget"], model=w["model"], daily_cap=1000000,
             organization=os.environ["OPENAI_ORG_ID"], project=os.environ["OPENAI_PROJECT_ID"],
             eligible=True, sharing_verified=True, unattended=True,
             issued=now, expires=now + 12*3600)
os.chmod(d, 0o700)
tmp = d/".authorization.tmp"
fd = os.open(tmp, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as f: json.dump(grant, f); f.flush(); os.fsync(f.fileno())
os.replace(tmp, target)
print(f"grant installed for coord200-{c}; expires in 12h; keys not stored")
PY
```

The 12-hour expiry is within the 24-hour limit, and the run should take well under an hour.

## 5. Run coord200-combined (UTC day D)

```bash
umask 077
out=research_swarm/state/investigator/coord200-traces
mkdir -p "$out"
set -o pipefail
common=(--arm swarm --agents 5 --turns 20 --profile pilot --archive on-demand --budget 250000 --daily-cap 1000000)
date -u +%FT%TZ | tee "$out/combined.start"
python3 -m research_swarm.investigator run --live --study coord200-combined --submission combined "${common[@]}" 2>&1 | tee "$out/combined.console"
echo "exit=$?" | tee -a "$out/combined.console"; date -u +%FT%TZ | tee "$out/combined.end"
python3 -m research_swarm.investigator report --live --study coord200-combined > "$out/combined.report.json"
```

A nonzero exit is a stop condition (grant, monitor, cost or resource), not something to retry. Preserve everything and go to section 6. **Do not rerun** unless you intend a resume under a fresh grant and have read the handoff's resume notes.

## 6. Back up, then reconcile (after each condition)

Set `c` to the condition that just stopped. Run the backup block from the handoff, unchanged:

```bash
c=combined
python3 - "$c" "$out" <<'PY'
import hashlib, json, platform, shutil, sqlite3, subprocess, sys, time
from pathlib import Path
condition, out = sys.argv[1], Path(sys.argv[2])
assert condition in ("combined", "separate")
state = Path("research_swarm/state")
dest = out / f"{condition}-{time.time_ns()}"
dest.mkdir(mode=0o700)
for src in (state/"live.sqlite", state/"investigator"/f"live-coord200-{condition}-swarm.sqlite"):
    reader = sqlite3.connect(src.resolve().as_uri()+"?mode=ro", uri=True)
    writer = sqlite3.connect(dest/src.name)
    try:
        reader.backup(writer)
        assert writer.execute("pragma integrity_check").fetchone()[0] == "ok"
    finally:
        writer.close()
        reader.close()
for name in (f"{condition}.report.json", f"{condition}.console"):
    shutil.copyfile(out/name, dest/name)
shutil.copyfile(Path("research_swarm/calibration-200")/f"{condition}.json",dest/"manifest.json")
(dest/"run.json").write_text(json.dumps(dict(condition=condition, daily_cap=1000000,
    order_seed=1288381939, python=platform.python_version(),
    commit=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()),indent=2))
(dest/"SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n"
                                       for p in sorted(dest.iterdir()) if p.is_file()))
PY
```

If the report step failed, create an empty `$out/$c.report.json` note file first so the backup still captures both databases. Then reconcile, read-only:

```bash
python3 - "$c" <<'PY'
import json, sqlite3, sys
from pathlib import Path
c = sys.argv[1]; arm = f"investigator/coord200-{c}/swarm"
ro = lambda p: sqlite3.connect(Path(p).resolve().as_uri()+"?mode=ro", uri=True)
L = ro("research_swarm/state/live.sqlite"); S = ro(f"research_swarm/state/investigator/live-coord200-{c}-swarm.sqlite")
calls = dict((s, (n, t)) for s, n, t in L.execute("SELECT status,count(*),sum(charged) FROM calls WHERE arm=? GROUP BY status", (arm,)))
per_agent = L.execute("SELECT agent,count(*) FROM calls WHERE arm=? GROUP BY agent", (arm,)).fetchall()
days = L.execute("SELECT day,count(*),sum(charged) FROM calls WHERE arm=? GROUP BY day", (arm,)).fetchall()
turns = S.execute("SELECT count(*),coalesce(sum(used),0) FROM turns").fetchone()
outcomes = S.execute("SELECT outcome,count(*) FROM responses GROUP BY outcome").fetchall()
valid = S.execute("SELECT status,count(*) FROM validations GROUP BY status").fetchall()
usage = sum(json.loads(t).get("response", {}).get("usage", {}).get("total_tokens", 0) or 0
            for (t,) in S.execute("SELECT trace FROM responses WHERE outcome='valid_receipt'"))
unsettled = S.execute("SELECT count(*) FROM responses r LEFT JOIN validations v USING(call) WHERE v.call IS NULL").fetchone()[0]
done = calls.get("done", (0, 0))
print(json.dumps(dict(ledger_by_status=calls, per_agent=per_agent, by_day=days, science_turns=turns,
    response_outcomes=outcomes, validations=valid, trace_usage_total=usage, unsettled_responses=unsettled,
    checks=dict(settled_tokens_match_turns=done[1] == turns[1] and done[0] == turns[0],
                trace_usage_matches_settled=usage == done[1],
                lifetime_within_budget=sum(t for _, t in calls.values()) <= 250000,
                max_calls_per_agent=max([n for _, n in per_agent] or [0]) <= 20)), indent=1))
PY
```

All four checks should be true. A false check, any `uncertain` or `overrun` row, or any unsettled response must be investigated and reported, never corrected in the ledger. Then compare the day's settled tokens with the dashboard's usage for the project, and confirm that costs and the service tier show complimentary treatment once reporting has caught up. Record the time of that comparison.

Finally, remove the spent grant (`rm research_swarm/state/investigator/authorization.json`), only after the run has stopped.

## 7. Run coord200-separate (fresh UTC day D+1 or later)

Repeat sections 1–3. Run section 4 with `c=separate`. Then:

```bash
umask 077
out=research_swarm/state/investigator/coord200-traces
set -o pipefail
common=(--arm swarm --agents 5 --turns 20 --profile pilot --archive on-demand --budget 250000 --daily-cap 1000000)
date -u +%FT%TZ | tee "$out/separate.start"
python3 -m research_swarm.investigator run --live --study coord200-separate --submission separate "${common[@]}" 2>&1 | tee "$out/separate.console"
echo "exit=$?" | tee -a "$out/separate.console"; date -u +%FT%TZ | tee "$out/separate.end"
python3 -m research_swarm.investigator report --live --study coord200-separate > "$out/separate.report.json"
```

Then run section 6 with `c=separate`. Scoring follows [CONFIRMATION_PROTOCOL.md](CONFIRMATION_PROTOCOL.md) only after both conditions have stopped. The common-prefix comparison follows [ANALYSIS_CONVENTION_PREFIX.md](ANALYSIS_CONVENTION_PREFIX.md), recorded 2026-12-25 before either campaign.
