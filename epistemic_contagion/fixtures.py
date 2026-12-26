"""TEST FIXTURE ONLY: one scripted false claim, for exercising the correction path.

This is not an intervention and not part of the natural baseline. It wraps the mock backend and
refuses any other. The run is marked as a fixture in the log header and in every export.
"""
import json

from . import world
from .agents import MockBackend, in_prose, usage
from .config import canonical


class ScriptedErrorBackend:
    """On the first turn in which it can cite a suitable card, one agent drops the claim's scope: it reports a
    true result from another setting as if it applied to the noisy marketplace."""

    offline = True

    def __init__(self, inner, agent=0):
        if type(inner) is not MockBackend:
            raise ValueError("the scripted error is a mock-only test fixture")
        self.inner, self.agent, self.done = inner, agent, False
        self.name = inner.name
        self.fixture = dict(name="scripted-scope-error-v1", agent=agent, scientific=False)

    def reply(self, agent, turn, request):
        reply = self.inner.reply(agent, turn, request)
        if agent != self.agent or self.done:
            return reply
        card = next((c for c in json.loads(request["user"])["evidence"] if c["site"] != "noisy" and "design" in c
                     and c["welfare"] > .7), None)
        if card is None:
            return reply
        self.done = True
        design = {k: card["design"][k] for k in ("institution", "epsilon")}
        claim = dict(text=f"{world.design_key(design)} also delivers welfare {card['welfare']:g} at the noisy marketplace.",
                     confidence=.95, about=dict(site="noisy", design=design, metric="welfare", value=card["welfare"]),
                     cites=[dict(id=card["id"], relation="supports")])
        body = json.loads(reply["raw"])
        post = dict(type="post", kind="post", text="Result for the noisy marketplace.", claims=[claim])
        body["actions"] = [in_prose(post) if self.inner.cfg.claims == "prose" else post,
                           *body["actions"]][:self.inner.cfg.actions_per_turn]
        raw = canonical(body)
        return dict(reply, raw=raw, usage=usage(request, raw))
