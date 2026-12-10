from copy import deepcopy
import unittest

from desk.debate import analyze_evidence
from desk.engine import build_run


class EvidenceDebateTests(unittest.TestCase):
    def test_changing_price_direction_changes_resolution(self):
        run = build_run("A01")
        claims = deepcopy(run["claims"])
        positive = deepcopy(claims)
        negative = deepcopy(claims)
        positive[5]["calculation"]["result"] = 0.04
        negative[5]["calculation"]["result"] = -0.04
        a = analyze_evidence(run["company"], positive, run["forecast"])
        b = analyze_evidence(run["company"], negative, run["forecast"])
        self.assertIn("both rose", a[1]["summary"])
        self.assertIn("price fell", b[1]["summary"])
        self.assertNotEqual(a[1]["disagreements"], b[1]["disagreements"])

    def test_verified_update_has_cited_consequence(self):
        run = build_run("A01")
        event = {"id": "C7", "status": "verified", "text": "Fixture lender raises its funding cost.",
                 "origin": "feed", "event_id": "test-release", "impact": "funding_pressure",
                 "evidence_ids": ["official-fixture:p1"]}
        claims = run["claims"] + [event]
        agents, verdict = analyze_evidence(run["company"], claims, run["forecast"])
        self.assertIn("cost of financing", verdict["summary"])
        self.assertIn(event["text"], verdict["summary"])
        self.assertIn(event["id"], verdict["claim_ids"])
        self.assertIn(event["id"], agents[0]["claim_ids"])
        event["status"] = "unverified"
        _, clean_verdict = analyze_evidence(run["company"], claims, run["forecast"])
        self.assertNotIn(event["text"], clean_verdict["summary"])

    def test_all_cited_claim_ids_resolve(self):
        for company_id in ["A01", "A10"]:
            run = build_run(company_id)
            agents, verdict = analyze_evidence(run["company"], run["claims"], run["forecast"])
            valid = {claim["id"] for claim in run["claims"]}
            for record in agents + [verdict]:
                self.assertTrue(record["claim_ids"])
                self.assertTrue(set(record["claim_ids"]) <= valid)

