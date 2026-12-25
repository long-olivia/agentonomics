"""Credential-free record of each provider reply, captured before any normalization.

The legacy billing boundary in ``research_swarm/live.py`` is left unchanged so the frozen
Pilot 2 fingerprint is unaffected. ``TracedGate.infer`` performs the same request and the
same model and usage checks as ``Gate.infer`` and additionally fills a caller-owned dict.
No HTTP headers, request credentials or provider error bodies are retained.
"""
import json
import os
import time

from research_swarm import live

SECRETS = ("OPENAI_API_KEY", "OPENAI_ADMIN_KEY", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID")


def public(res):
    """Whitelisted projection of a chat completion: public content, finish reasons, usage."""
    if not isinstance(res, dict):
        return {"malformed": type(res).__name__}
    choices = []
    for c in res.get("choices") if isinstance(res.get("choices"), list) else []:
        c = c if isinstance(c, dict) else {}
        message = c.get("message") if isinstance(c.get("message"), dict) else {}
        choices.append({"index": c.get("index"), "finish_reason": c.get("finish_reason"),
                        "role": message.get("role"), "content": message.get("content"),
                        "refusal": message.get("refusal")})
    usage = res.get("usage")
    return {"id": res.get("id"), "created": res.get("created"), "model": res.get("model"),
            "system_fingerprint": res.get("system_fingerprint"), "service_tier": res.get("service_tier"),
            "choices": choices, "usage": usage if isinstance(usage, dict) else None}


def scrub(trace, secrets):
    """Replace any credential or account identifier that somehow reached the record."""
    text = json.dumps(trace, sort_keys=True, default=str)
    for value in secrets:
        if isinstance(value, str) and len(value) >= 8:
            text = text.replace(json.dumps(value)[1:-1], "[redacted]")
    clean = json.loads(text)
    trace.clear()
    trace.update(clean)
    return trace


def error(exc):
    return f"{type(exc).__name__}: {exc}"[:200]


class TracedGate(live.Gate):
    def infer(self, body, trace=None):
        trace = {} if trace is None else trace
        trace["outcome"] = "not_sent"
        try:
            self.ready(time.time())
            trace["outcome"] = "sent"
            try:
                res = live.request("chat/completions", self.key, self.org, self.project, body)
            except Exception as exc:
                trace.update(outcome="unavailable", error=error(exc))
                raise
            trace.update(outcome="received", response=public(res))
            try:
                # Identical acceptance rules to live.Gate.infer.
                if res["model"] != live.MODEL:
                    raise ValueError("unexpected model")
                usage = res["usage"]
                total = live.integer(usage["total_tokens"])
                if not total or total != live.integer(usage["prompt_tokens"]) + live.integer(usage["completion_tokens"]):
                    raise ValueError("incomplete token receipt")
                content = res["choices"][0]["message"]["content"]
            except Exception as exc:
                trace.update(outcome="invalid_receipt", error=error(exc))
                raise
            trace["outcome"] = "valid_receipt"
            return content, total
        except Exception as exc:
            trace.setdefault("error", error(exc))
            raise
        finally:
            scrub(trace, [self.key, self.org, self.project, *(os.environ.get(k) for k in SECRETS)])
