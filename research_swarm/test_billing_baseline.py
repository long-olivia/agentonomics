"""Offline regression tests for the explicit historical cost acknowledgment."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from research_swarm import live

DAY = 1798156800
NOW = DAY + 120
BASE = {"project": "proj_swarm", "day": DAY, "amount": "0.0052545"}


def row(project, amount):
    return {"project_id": project, "amount": {"currency": "usd", "value": amount}}


class TestBillingBaseline(unittest.TestCase):
    def setUp(self):
        self.ledger = {DAY - 86400: [], DAY: [row("proj_swarm", "0.0052545")]}
        env = patch.dict(os.environ, OPENAI_PROJECT_ID="proj_swarm",
                         OPENAI_ADMIN_KEY="test", OPENAI_API_KEY="test", OPENAI_ORG_ID="org_test")
        env.start()
        self.addCleanup(env.stop)
        provider = patch.object(live, "request", self.request)
        provider.start()
        self.addCleanup(provider.stop)

    def request(self, path, *args):
        if path.startswith("organization/costs"):
            self.assertIn("group_by=project_id", path)
            return {"has_more": False, "data": [
                {"start_time": d, "results": records} for d, records in self.ledger.items()
            ]}
        return {"has_more": False, "data": [
            {"start_time": max(self.ledger), "results": [{"input_tokens": 10, "output_tokens": 4}]}
        ]}

    def test_exact_acknowledgment_and_org_usage(self):
        self.ledger[DAY].append(row("proj_unrelated", "0.20"))
        self.assertEqual(live.monitor("org_test", NOW, BASE), 14)

    def test_new_or_invalid_cost_blocks(self):
        for day, project, amount in [
            (DAY, "proj_swarm", "0.00000001"),
            (DAY - 86400, "proj_swarm", "0.0052545"),
            (DAY, None, "0.00000001"),
            (DAY, "proj_swarm", "-0.00000001"),
            (DAY, "proj_swarm", "NaN"),
        ]:
            with self.subTest(day=day, project=project, amount=amount):
                self.ledger[day].append(row(project, amount))
                with self.assertRaises(RuntimeError):
                    live.monitor("org_test", NOW, BASE)
                self.ledger[day].pop()

    def test_no_baseline_or_no_matching_charge_blocks(self):
        with self.assertRaises(RuntimeError):
            live.monitor("org_test", NOW)
        self.ledger[DAY] = []
        with self.assertRaises(RuntimeError):
            live.monitor("org_test", NOW, BASE)
        self.assertEqual(live.monitor("org_test", NOW), 14)

    def test_baseline_does_not_roll_forward(self):
        del self.ledger[DAY - 86400]
        self.ledger[DAY + 86400] = []
        self.assertEqual(live.monitor("org_test", NOW + 86400, BASE), 14)
        self.ledger[DAY + 86400] = [row("proj_swarm", "0.0052545")]
        with self.assertRaises(RuntimeError):
            live.monitor("org_test", NOW + 86400, BASE)

    def test_wrong_project_and_date_rejected(self):
        for bad in (dict(BASE, project="proj_other"), dict(BASE, day=DAY + 1)):
            with self.assertRaises(ValueError):
                live.monitor("org_test", NOW, bad)

    def test_failed_refresh_invalidates_previous_reading(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(live.time, "time", lambda: NOW):
            a = SimpleNamespace(study="calibration2", arm="swarm", agents=2, budget=25000, daily_cap=7000000)
            grant = dict(model=live.MODEL, organization="org_test", project="proj_swarm",
                         study=a.study, arm=a.arm, agents=a.agents, budget=a.budget,
                         daily_cap=a.daily_cap, eligible=True, sharing_verified=True,
                         unattended=True, issued=NOW-1, expires=NOW+60, acknowledged_cost=BASE)
            p = Path(tmp) / "authorization.json"
            p.write_text(json.dumps(grant))
            gate = live.Gate(p, a, 0)
            gate.refresh()
            self.assertEqual(gate.ready(NOW), 14)
            self.ledger[DAY].append(row("proj_swarm", "0.01"))
            with self.assertRaises(RuntimeError):
                gate.refresh()
            with self.assertRaises(RuntimeError):
                gate.ready(NOW)
            p.write_text(json.dumps(dict(grant, acknowledged_cost=dict(BASE, amount="0.0152545"))))
            with self.assertRaises(RuntimeError):
                gate.authorized()
