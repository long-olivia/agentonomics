"""Version 1's own tests, run against version 2. Each file is loaded as a second module whose names point at this version."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace

from continuous_swarm import __main__ as cli1, engine as e1, live as l1, prompts as p1
from continuous_swarm_v2 import __main__ as cli, config, engine, install_grant, live, prompts


class Through:
    """Reads version 2 first; a changed setting goes to version 1's module, where the shared code looks for it."""
    def __init__(self, old, new):
        self.__dict__.update(old=old, new=new)

    def __getattr__(self, k):
        return getattr(self.new, k) if hasattr(self.new, k) else getattr(self.old, k)

    def __setattr__(self, k, v):
        setattr(self.old, k, v)


def refusals(b, agent):
    return [r["reason"] for a, _, v in b.seen if a == agent for s in v["recent_steps"][-1:] for r in s.get("results", [])
            if isinstance(r, dict) and r.get("done") is False]


def second(name):
    """``continuous_swarm/<name>.py`` seeing version 2."""
    path = Path(e1.__file__).with_name(name + ".py")
    spec = importlib.util.spec_from_file_location("v2_" + name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    both = SimpleNamespace(**{**vars(cli1), "STUDIES": cli.STUDIES, "settings": cli.settings, "study_arguments": cli.study_arguments})
    for k, v in dict(engine=Through(e1, engine), prompts=Through(p1, prompts), cs=Through(l1, live), install_grant=install_grant, version=config.version, cli=both,
                     errors=refusals).items():
        if hasattr(m, k):
            setattr(m, k, v)
    if hasattr(m, "play") and name == "test_engine":
        m.play.__defaults__ = tuple(engine.Engine if d is e1.Engine else d for d in m.play.__defaults__)
    return m


def take(name, into, skip):
    """Version 1's tests and fixtures from one file. ``skip`` names those about version 1 itself, each with its replacement or reason."""
    m = second(name)
    found = {k: v for k, v in vars(m).items() if k.startswith("test_") or k in ("env", "tonight")}
    assert set(skip) <= set(found)
    into.update({k: v for k, v in found.items() if k not in skip})
    return m
