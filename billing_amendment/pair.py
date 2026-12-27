"""The unattended pair (unattended_pair/run_pair.py) with its run and preflight commands sent through this policy. Its stop rules are unchanged."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("run_pair", Path(__file__).resolve().parents[1] / "unattended_pair/run_pair.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

LATEST = 22 * 3600 + 1800       # 22:30 UTC. The frozen code starts no study after 23:00 and sends no call in the last minutes of the day
THROUGH = {("compute_economy", "run", "trade", "--live"): ["billing_amendment", "run", "trade", "--live"],
           ("continuous_swarm_v2.mini", "run", "--live"): ["billing_amendment", "run", "mini", "--live"],
           ("continuous_swarm_v2.mini", "preflight"): ["billing_amendment", "preflight", "mini"]}


class Pair(base.Pair):
    def call(self, name, args):
        return super().call(name, THROUGH.get(tuple(args), args))

    def live(self):
        if self.clock() % 86400 >= LATEST:
            print("STOPPED: launch between 00:00 and 22:30 UTC. Nothing was started")
            return 1
        base.LATEST = LATEST
        return super().live()
