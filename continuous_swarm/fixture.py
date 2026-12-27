"""Scripted agents for offline use. They exercise the machinery; what they write says nothing about how a model behaves."""
import json
import threading


def call(tool, **args):
    return dict(tool=tool, args=args)


class Scripted:
    """``script(agent, step, view)`` returns a list of calls, or a raw string. Tokens are estimated from bytes."""
    offline, name = True, "scripted"

    def __init__(self, script=None):
        self.script, self.seen, self.lock = script or demo, [], threading.Lock()

    def reply(self, agent, step, request):
        view = json.loads(request["user"])
        with self.lock:
            self.seen.append((view["you"], step, view))
        out = self.script(view["you"], step, view)
        raw = out if isinstance(out, str) else json.dumps(dict(intent=f"scripted step {step}", calls=out))
        prompt = (len(request["system"]) + len(request["user"])) // 4
        return dict(raw=raw, finish="stop", usage=dict(prompt_tokens=prompt, completion_tokens=len(raw) // 4 + 1,
                                                       total_tokens=prompt + len(raw) // 4 + 1))


def demo(name, step, view):
    """Each agent tests its own question, publishes, and builds on what the others found. A1 also writes the report."""
    new = [n for n in view["new"] if isinstance(n.get("object"), dict)]
    owed = [n["object"] for n in new if n["object"]["id"][0] == "C" and n["object"]["status"] == "open" and n["object"]["owner"] == name]
    if owed:
        return [call("answer_challenge", challenge=owed[0]["id"], text="Replication on fresh seeds is the right check; see it.")]
    offered = [t for t in view["your_tasks"] if t["status"] == "assigned"]
    if offered:
        return [call("claim", task=offered[0]["id"]), call("run_experiment", seeds=[7, 8], rounds=60, designs=[
            dict(institution="C4", report_error=.1), dict(institution="C3", report_error=.1)])]
    done = [n["object"] for n in new if n["object"]["id"][0] == "X" and n["object"]["status"] == "done"]
    held = [t for t in view["your_tasks"] if t["status"] == "claimed"]
    others = [line.split()[0] for line in view["shared_record_latest_first"] if line.startswith("F") and f", {name}:" not in line]
    if done and name == "A5" and others and not any(line.startswith("C") for line in view["shared_record_latest_first"]):
        return [call("read", ids=others[:1]), call("challenge", target=others[0], text="Two seeds are few. Does it replicate?")]
    if done and held:
        return [call("publish_finding", claim=f"{done[0]['id']} compares its designs on delivery.", scope="These seeds and settings only",
                     confidence="low", refs=[done[0]["id"]], task=held[0]["id"]),
                call("complete_task", task=held[0]["id"], result="See the finding.", refs=[done[0]["id"]]), call("finish")]
    if done:
        return [call("publish_finding", claim=f"{done[0]['id']} compares its designs on delivery.", scope="These seeds and settings only",
                     confidence="low", refs=[done[0]["id"]]), call("replicate", experiment=done[0]["id"]) if step < 5 else call("finish")]
    n = int(name[1:])
    if step == 1:
        first = [call("note", section="agenda", text="1. Test my question. 2. Read what others found. 3. Follow up."),
                 call("run_experiment", seeds=[1, 2], rounds=60, designs=[
                     dict(institution="C2", replacement_cost=.1 * n), dict(institution="C4", replacement_cost=.1 * n)])]
        return first + ([call("create_task", title="Effect of record errors", goal="Compare C3 and C4 with report_error 0.1",
                              assign_to="A2")] if n == 1 else [])
    found = [line.split()[0] for line in view["shared_record_latest_first"] if line.startswith("F")]
    report = [line for line in view["shared_record_latest_first"] if line.startswith("R:")]
    if n == 1 and len(found) >= 4 and not report:
        return [call("read", ids=found[:3]), call("edit_report", section="Summary", version=0, refs=found[:3],
                                                  text="Early single-setting comparisons; none is general."), call("finish")]
    return [call("finish", summary="nothing to add")]
