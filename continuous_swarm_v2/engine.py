"""Version 1's scheduler, unchanged, with version 2's instructions and tools. Two methods differ: ``act`` pairs every call with its
outcome, and ``setup`` keeps a pause between days from running out agents' waits and claims."""
import json

from continuous_swarm import engine as v1
from continuous_swarm.engine import Stop  # noqa: F401
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import rebound
from continuous_swarm.store import append, clip, transaction
from . import prompts
from .config import version
from .tools import ENDS, PRODUCTIVE, Tools

_setup = rebound(v1.Engine.setup, version=version, prompts=prompts)


class Engine(v1.Engine):
    __init__ = rebound(v1.Engine.__init__, Tools=Tools)
    start = rebound(v1.Engine.start, prompts=prompts)

    def setup(self):
        last = self.db.execute("SELECT max(t) FROM events").fetchone()[0]
        _setup(self)
        if last is not None and (gap := self.started - last) > 0:       # nobody could act while the run was paused
            with transaction(self.db):
                self.db.execute("UPDATE waits SET since=since+?, deadline=deadline+?", (gap, gap))
                self.db.execute("UPDATE tasks SET lease=lease+?", (gap,))
                append(self.db, self.started, "pause_excluded", None, dict(seconds=round(gap, 1)))

    def act(self, now, name, step, reply):
        """Carry out a reply's requests in order. Each one stands or falls alone, and its result names it and says whether it was done."""
        self.tools.begin()
        try:
            if reply.get("raw") is None:
                raise ValueError(f"no usable reply (finish reason: {reply.get('finish')}); keep replies shorter")
            data = json.loads(reply["raw"])
            canonical(data).encode()            # NaN, infinities and broken characters could not be stored
            if not isinstance(data, dict) or not isinstance(data.get("calls"), list) or not data["calls"]:
                raise ValueError('reply with {"intent":"...","calls":[{"tool":"...","args":{...}}]}')
        except (ValueError, RecursionError) as exc:
            why = clip(str(exc), 200)
            append(self.db, now, "reply_rejected", name, dict(reason=why), f"{name}.{step}")
            return "", [], [dict(call=None, done=False, reason=f"your whole reply was unusable: {why}")], 0, None
        intent = clip(data["intent"], 600) if isinstance(data.get("intent"), str) else ""
        asked = [(c.get("tool"), c.get("args", {})) if isinstance(c, dict) else (None, None) for c in data["calls"]]
        asked, extra = asked[:self.cfg.calls], asked[self.cfg.calls:]
        calls = [dict(tool=str(tool)[:40], args=clip(args, 1500) if len(canonical(args).encode()) > 1500 else args) for tool, args in asked]
        append(self.db, now, "step_intent", name, dict(intent=intent, calls=calls, beyond_limit=len(extra)), f"{name}.{step}")
        results, made, ended = [], 0, None

        def refuse(tool, reason):
            results.append(dict(call=str(tool)[:40], done=False, reason=clip(reason, 300)))
            append(self.db, now, "request_refused", name, dict(tool=str(tool)[:40], reason=results[-1]["reason"]), f"{name}.{step}")
        for tool, args in asked:
            if ended:
                refuse(tool, f"not carried out: {ended} was the last call")
                continue
            self.db.execute("SAVEPOINT request")
            kept, room, shown = len(self.tools.full), self.tools.room, set(self.tools.shown)
            try:
                out = self.tools.apply(now, name, tool, args)
                self.db.execute("RELEASE request")
            except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError) as exc:
                self.db.execute("ROLLBACK TO request")
                self.db.execute("RELEASE request")
                del self.tools.full[kept:]
                self.tools.room, self.tools.shown = room, shown
                refuse(tool, str(exc))
                continue
            made += tool in PRODUCTIVE and not str(out.get("note", "")).startswith("this exact")
            if tool in ENDS and "already_settled" not in out:
                ended = tool
            results.append(dict(call=tool, done=True, **out))
        if extra:
            refuse(f"{len(extra)} more", f"not carried out: at most {self.cfg.calls} calls per step")
        append(self.db, now, "step_outcome", name, dict(outcomes=[[r["call"], r["done"]] for r in results]), f"{name}.{step}")
        return intent, calls, results, made, ended
