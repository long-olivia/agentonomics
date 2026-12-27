"""Policy ``owner-monitored-v1``, asked for by the owner on December 27, 2026 UTC: GPT-5.4's own daily token limit no longer pauses this study.
Token use is printed instead and the owner watches it. Everything else is the frozen code: the stop on any charge, the stop on use the ledger
cannot explain, the study's token budget, the shared daily cap, grants, locks and no retries."""
import sqlite3
import time

from compute_economy import live as frozen
from continuous_swarm import live as v1
from continuous_swarm.models import LARGE_ALLOWANCE, key, rebound
from research_swarm import store

POLICY = "owner-monitored-v1"
HOME, grant_path, acknowledged, preconditions = frozen.HOME, frozen.grant_path, frozen.acknowledged, frozen.preconditions
scope = rebound(frozen.scope, POLICY=POLICY)            # a grant for the old rule does not cover this one


def used(ledger, now, cfg):
    study = ledger.execute("SELECT coalesce(sum(charged),0) FROM calls WHERE arm=?", (key(cfg),)).fetchone()[0]
    large = v1.today(ledger, now, v1.LARGE)
    return dict(study_so_far=study, study_budget_left=cfg.budget - study, gpt54_today=large, gpt54_free_left_today=LARGE_ALLOWANCE - large,
                all_models_today=v1.today(ledger, now))


def room(ledger, cfg, now):
    r, u = frozen.room(ledger, cfg, now), used(ledger, now, cfg)
    fits = (cfg.daily_cap - (r["worst_case"] - 2 * r["lifetime_left"])) // 2        # the shared cap only
    return dict(u, usable_today=max(0, min(r["lifetime_left"], fits)), could_pass_free_allowance_by=max(0, u["study_budget_left"] - u["gpt54_free_left_today"]))


class Admit(v1.Admit):
    shown = 0.

    def __call__(self, note):
        external = super().__call__(note)
        now = self.clock()
        if now - self.shown >= 60:
            self.shown = now
            large = v1.today(self.ledger, now, v1.LARGE)
            print(f"{time.strftime('%H:%M:%S', time.gmtime(now))} UTC  running; GPT-5.4 today {large:,} tokens (open calls at their maximum); "
                  f"OpenAI reports {self.gate.large:,}; no charge", flush=True)
        return external

    def room(self):
        return None


preflight = rebound(frozen.preflight, room=room)
run = rebound(frozen.run, scope=scope, Admit=Admit)


def report(cfg, home=HOME, now=None):
    db = sqlite3.connect(f"{(home / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        u = used(db, now or time.time(), cfg)
    finally:
        db.close()
    return (f"This study: {u['study_so_far']:,} tokens, at most {u['study_budget_left']:,} more\n"
            f"GPT-5.4 today: {u['gpt54_today']:,} of {LARGE_ALLOWANCE:,} free; {u['gpt54_free_left_today']:,} left\nAll models today: {u['all_models_today']:,}")
