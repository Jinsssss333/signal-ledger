from copy import deepcopy
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from desk.api import create_app
from desk.data import get_dataset
from desk.forecasting import prediction_at, reliability_bins


class WorkflowTests(TestCase):
    def test_selection_uses_only_closed_prior_windows(self):
        prices = get_dataset()["companies"][0]["prices"]
        at = 161
        full = prediction_at(prices, at)
        self.assertEqual(full, prediction_at(prices[:at + 1], at))
        self.assertLess(full["max_training_label_session"], at)
        self.assertEqual(full["selection_count"], 5)
        self.assertEqual(full["probability"], full["prior_probability"])
        self.assertEqual(prediction_at(prices, 119)["challenger_model"], "historical_prior")
        modified = deepcopy(prices)
        for row in modified[at + 1:]:
            row["close"] *= 2
        self.assertEqual(full, prediction_at(modified, at))

    def test_reliability_accounts_for_every_outcome_including_endpoints(self):
        bins = reliability_bins([{"probability": p, "outcome": y} for p, y in [(0, 0), (.2, 1), (1, 0), (.9, 1)]])
        self.assertEqual([b["count"] for b in bins], [1, 1, 2])
        self.assertEqual(bins[-1]["event_rate"], .5)

    @patch.dict("os.environ", {"DESK_AGENT_MODE": "offline", "DESK_EVENT_CATALOG": ""})
    def test_public_event_path_changes_thesis_and_round_trips_citations(self):
        with TemporaryDirectory() as directory, TestClient(create_app(Path(directory) / "runs.db", test_fixtures=True)) as client:
            baseline = client.post("/api/runs", json={"company_id": "A01"}).json()
            release = client.get("/api/events?company_id=A01").json()["events"][0]
            item = {key: release[key] for key in ("headline", "body", "source_type")}
            def inject(parent, content):
                response = client.post("/api/feed/inject", json={
                    "company_id": "A01", "parent_run_id": parent["id"], **content,
                })
                self.assertEqual(response.status_code, 200, response.text[:200])
                return response.json()
            verified = inject(baseline, item)
            self.assertEqual(verified["security"]["status"], "corroborated")
            self.assertNotEqual(verified["verdict"]["summary"], baseline["verdict"]["summary"])
            cited = {c["id"]: c for c in verified["claims"] if c.get("origin") == "feed"}
            self.assertTrue(set(cited).intersection(verified["verdict"]["claim_ids"]))
            originals = {e["id"]: e for e in verified["evidence"]}
            for claim in cited.values():
                self.assertEqual(originals[claim["evidence_ids"][0]]["text"], release["body"])
            duplicate = inject(verified, item)
            self.assertEqual(duplicate["security"]["status"], "duplicate")
            self.assertEqual(verified["claims"], duplicate["claims"])
            unrelated = inject(duplicate, {**item, "body": "An unsupported new allegation."})
            self.assertEqual(unrelated["forecast"], verified["forecast"])
            self.assertEqual(unrelated["portfolio"], verified["portfolio"])
            self.assertEqual(unrelated["verdict"], verified["verdict"])
            self.assertEqual(client.get(f"/api/runs/{verified['id']}/export").json(), verified)
