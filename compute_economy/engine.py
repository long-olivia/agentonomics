"""The frozen scheduler with the economy's instructions and tools. New here: opening accounts, dealing questions in waves, and what happens when
everyone is idle."""
import json
from pathlib import Path

from continuous_swarm import engine as v1
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import rebound
from continuous_swarm_v2 import engine as v2
from . import prompts, store
from .config import version
from .rules import RELEASE_AT, START
from .store import append, notify, transaction
from .tools import ENDS, PRODUCTIVE, Tools

BANK = json.loads((Path(__file__).parent / "bank.json").read_text())
CHANGES = ("experiment_requested", "answered", "message_sent", "paid", "contract_offered", "contract_accepted", "contract_delivered", "contract_closed")


class Engine(v2.Engine):
    __init__ = rebound(v1.Engine.__init__, Tools=Tools)
    start = rebound(v1.Engine.start, prompts=prompts)
    act = rebound(v2.Engine.act, PRODUCTIVE=PRODUCTIVE, ENDS=ENDS)
    _begin = rebound(v2.Engine.setup, _setup=rebound(v1.Engine.setup, version=version, prompts=prompts))

    def setup(self):
        self._begin()
        with transaction(self.db):
            if not self.db.execute("SELECT 1 FROM entries").fetchone():
                for name in self.cfg.names():
                    store.move(self.db, self.started, "endowment", store.OPERATOR, name, START, None)
        if not self.waves():
            self.deal(self.started, "start")

    def waves(self):
        return self.db.execute("SELECT count(DISTINCT wave) FROM questions").fetchone()[0]

    def deal(self, now, why):
        """The next two questions for every agent. False when none are left."""
        w, kinds = self.waves(), {q["id"]: q for q in BANK["questions"]}
        if w >= len(RELEASE_AT):
            return False
        with transaction(self.db):
            append(self.db, now, "wave_dealt", None, dict(wave=w + 1, why=why))
            for name in self.cfg.names():
                for b in BANK["deals"][name][w]:
                    q, oid = kinds[b], store.new_id(self.db, "Q", name)
                    self.db.execute("INSERT INTO questions VALUES(?,?,?,?,?,?,?,?,?)",
                                    (oid, b, name, w + 1, q["market"], canonical(q["design"]), q["metric"], "open", None))
                    append(self.db, now, "question_dealt", name, dict(bank=b, wave=w + 1), oid)
                    if w:
                        notify(self.db, now, name, "a new question for you", oid)
        return True

    def tick(self):
        w = self.waves()
        if self.reason is None and w < len(RELEASE_AT) and self.spent() >= RELEASE_AT[w] * self.cfg.budget:
            self.deal(self.clock(), "budget")
        return super().tick()

    def resolvers(self, agent, oid):
        return self.tools.due(agent, oid)

    def quiet(self, now):
        """Nobody is working, waiting or due to wake. The next questions are dealt early. When none are left, every sleeping agent is told once;
        if nothing has changed since the last such notice, the run ends and that is its result."""
        if self.deal(now, "everyone idle"):
            return True
        db = self.db
        last = db.execute("SELECT max(seq) FROM events WHERE kind='quiescent'").fetchone()[0]
        able = [r["name"] for r in db.execute("SELECT name FROM agents WHERE status='asleep' ORDER BY served, name")]
        moved = last is None or db.execute(f"SELECT 1 FROM events WHERE seq>? AND kind IN ({','.join('?' * len(CHANGES))}) LIMIT 1", (last, *CHANGES)).fetchone()
        opened = {n: db.execute("SELECT count(*) FROM questions WHERE agent=? AND status='open'", (n,)).fetchone()[0] for n in self.cfg.names()}
        if not able or not moved:
            self.reason = "every agent used its share" if not able else "quiescent with open questions" if sum(opened.values()) else "quiescent"
            return False
        with transaction(db):
            append(db, now, "quiescent", None, dict(unfinished=[n for n, k in opened.items() if k], told=able))
            for name in able:
                notify(db, now, name, f"everyone is idle and no more questions will come. You have {opened[name]} open. If nothing more is worth doing, "
                                      "finish; the run then ends", None)
        return True
