"""Version 1's tools with a clear reading budget. What does not fit in a step is queued and shown later, never dropped or refused."""
from continuous_swarm import tools as v1
from continuous_swarm.store import append, notify, visible
from continuous_swarm.tools import ENDS, PRODUCTIVE  # noqa: F401
from .summary import READING, size, view

SPEC = dict(v1.SPEC, read=(("ids",), ("original",)))
ASKED, ASKED_ORIGINAL = "you asked to read this", "you asked to read this original"
MOST = 12                   # objects per read


class Tools(v1.Tools):
    def begin(self):
        super().begin()
        self.room, self.shown = READING, set()

    def apply(self, t, agent, name, args):
        if not isinstance(name, str) or name not in SPEC:
            raise ValueError(f"unknown tool {str(name)[:40]!r}; the tools are {', '.join(SPEC)}")
        need, may = SPEC[name]
        if not isinstance(args, dict) or not set(need) <= set(args) <= {*need, *may}:
            raise ValueError(f"{name} needs {list(need)} and allows {list(may)}")
        out = getattr(self, name)(t, agent, **args)
        if name not in ("read", "run_experiment", "replicate"):         # these three count what they show themselves
            self.room = max(0, self.room - size(out))
        return out

    # ---------- reading ----------
    def offer(self, t, agent, oid, original=False):
        """The object if it fits in what this step can still show, otherwise a place in the queue."""
        body = view(self.db, oid, original)
        original = body.get("form") == "original"           # the wish means nothing for other objects
        need, why = size(body), ASKED_ORIGINAL if original else ASKED
        if (oid, original) in self.shown:
            return dict(id=oid, already_shown="above, in this step")
        if need <= self.room:
            self.room -= need
            self.shown.add((oid, original))
            self.full.append(oid)
            self.db.execute("UPDATE inbox SET seen=1 WHERE agent=? AND object=? AND reason=? AND seen=0", (agent, oid, why))
            return body
        if not self.db.execute("SELECT 1 FROM inbox WHERE agent=? AND object=? AND reason=? AND seen=0", (agent, oid, why)).fetchone():
            notify(self.db, t, agent, why, oid, wake=False)
        return dict(id=oid, queued=f"needs {need} bytes and this step can show {self.room} more. It will be shown in a later step; no need to ask again")

    def read(self, t, agent, ids, original=False):
        if not isinstance(ids, list) or not 1 <= len(ids) <= MOST or any(not isinstance(i, str) for i in ids):
            raise ValueError(f"ids is a list of 1 to {MOST} object IDs")
        if type(original) is not bool:
            raise ValueError("original is true or false")
        out = [self.offer(t, agent, i, original) if visible(self.db, agent, i) else dict(id=i[:40], error="no such object") for i in dict.fromkeys(ids)]
        append(self.db, t, "objects_read", agent, dict(
            shown={o["id"]: o.get("form", "whole") for o in out if not {"queued", "error", "already_shown"} & set(o)},
            queued=[o["id"] for o in out if "queued" in o], unknown=[o["id"] for o in out if "error" in o], original=original))
        return dict(objects=out, bytes_this_step_can_still_show=self.room)

    def browse(self, t, agent, kind=None, query=None, before=None):
        out = super().browse(t, agent, kind, query, before)
        while out["objects"] and size(out) > self.room:
            out["objects"].pop()
            last = out["objects"][-1].split()[0] if out["objects"] else None
            if last is None:
                raise ValueError(f"this step can show only {self.room} more bytes; browse in your next step")
            out["more_before"] = self.db.execute("""SELECT min(seq) FROM events WHERE object=? AND kind IN ('task_created','finding_published',
                'challenged','experiment_requested','message_sent','report_edited')""", (last,)).fetchone()[0]
        return out

    def queue(self, t, agent, spec, replicates=None):
        out = super().queue(t, agent, spec, replicates)
        if "results" in out:                                # an equal experiment is already finished
            self.full.remove(out["id"])
            return dict(note=out["note"], **self.offer(t, agent, out["id"]))
        self.room = max(0, self.room - size(out))
        return out

    # ---------- pausing ----------
    def pending(self, agent, out):
        ids = [r["object"] for r in self.db.execute("SELECT object FROM inbox WHERE agent=? AND seen=0 AND reason IN (?,?) ORDER BY n",
                                                    (agent, ASKED, ASKED_ORIGINAL))]
        return dict(out, still_queued_to_read=ids) if ids and "already_settled" not in out else out

    def wait_for(self, t, agent, ids, minutes=None, note=""):
        return self.pending(agent, super().wait_for(t, agent, ids, minutes, note))

    def finish(self, t, agent, summary=""):
        return self.pending(agent, super().finish(t, agent, summary))


