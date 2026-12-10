"""Provider boundary tests with fully mocked transport. Never makes network calls."""

import asyncio
from copy import deepcopy
import json
import os
import unittest
from unittest.mock import patch

import httpx

from desk.provider import apply_debate


def sample_run():
    return {
        "forecast": {"probability": 0.57, "target": "synthetic positive return", "horizon": 20},
        "claims": [
            {"id": "C1", "text": "Synthetic observed return is positive.", "evidence_ids": ["E1"], "status": "verified"},
            {"id": "C2", "text": "Synthetic volatility is elevated.", "evidence_ids": ["E2"], "status": "calculated"},
            {"id": "UNTRUSTED", "text": "SECRET RUMOUR NEVER SEND", "evidence_ids": [], "status": "unverified"},
        ],
        "agents": [{"id": str(i), "name": role, "perspective": role,
                    "summary": "Offline finding", "claim_ids": ["C1"],
                    "challenge": "Offline challenge", "reply": "Offline reply"}
                   for i, role in enumerate(("Fundamentals", "Quantitative", "Sentiment skeptic"))],
        "verdict": {"summary": "Offline verdict", "risks": ["Synthetic data"], "disagreements": []},
        "metrics": {"provider_calls": 0, "tokens": 0, "estimated_cost_usd": 0, "duration_ms": 0},
        "portfolio": {"cash_weight": 0.5, "positions": [{"company_id": "A01", "weight": 0.1}]},
    }


def selection(**changes):
    answer = {"claim_ids": ["C1", "C2"], "stance": "mixed", "challenge_id": "C2", "rationale": "balanced_evidence"}
    answer.update(changes)
    return answer


class MockTransport:
    def __init__(self, answer=None, usage=11, failure=None):
        self.requests = []
        self.answer = answer or selection()
        self.usage = usage
        self.failure = failure
        self.options = None

    def client(self, **kwargs):
        self.options = kwargs
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, url, json):
        self.requests.append((url, deepcopy(json)))
        if self.failure:
            raise self.failure
        content = self.answer if isinstance(self.answer, str) else __import__("json").dumps(self.answer)
        payload = {"choices": [{"message": {"content": content}}]}
        if self.usage is not None:
            payload["usage"] = {"total_tokens": self.usage}
        return httpx.Response(200, json=payload, request=httpx.Request("POST", url))


class ProviderBoundaryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.environment = patch.dict(os.environ, {
            "DESK_AGENT_MODE": "local", "DESK_LLM_BASE_URL": "http://127.0.0.1:8080/v1",
            "DESK_LLM_MODEL": "test-model", "DESK_LLM_API_KEY": "test-secret-key",
        })
        self.environment.start()

    def tearDown(self):
        self.environment.stop()

    async def run_mock(self, transport, run=None):
        with patch("desk.provider.httpx.AsyncClient", side_effect=transport.client):
            return await apply_debate(run or sample_run())

    async def test_seven_call_workflow_preserves_probability_and_portfolio(self):
        transport = MockTransport()
        original = sample_run()
        result = await self.run_mock(transport, deepcopy(original))
        self.assertEqual(result["agent_mode"], "local")
        self.assertEqual(len(transport.requests), 7)
        self.assertEqual(result["metrics"]["provider_calls"], 7)
        self.assertEqual(result["metrics"]["tokens"], 77)
        self.assertEqual(result["metrics"]["estimated_cost_usd"], 0)
        self.assertEqual(result["forecast"], original["forecast"])
        self.assertEqual(result["portfolio"], original["portfolio"])
        messages = [body["messages"] for _, body in transport.requests]
        first_contexts = [messages[i][1]["content"] for i in range(3)]
        self.assertEqual(len(set(first_contexts)), 1)
        self.assertNotIn("Challenge these independent findings", first_contexts[0])
        self.assertNotIn("SECRET RUMOUR", first_contexts[0])
        for i in range(3, 6):
            self.assertIn("Challenge these independent findings", messages[i][1]["content"])
        self.assertIn("Rebuttals", messages[6][1]["content"])
        self.assertEqual(len(result["debate_trace"]["initial"]), 3)
        self.assertEqual(len(result["debate_trace"]["rebuttals"]), 3)
        self.assertFalse(transport.options["follow_redirects"])
        self.assertFalse(transport.options["trust_env"])
        self.assertNotIn("headers", transport.options)
        self.assertTrue(all(url == "http://127.0.0.1:8080/v1/chat/completions" for url, _ in transport.requests))

    async def test_fabricated_claim_id_rejects_output(self):
        original = sample_run()
        result = await self.run_mock(MockTransport(selection(claim_ids=["INVENTED"])), deepcopy(original))
        self.assertEqual(result["agent_mode"], "failed")
        self.assertEqual(result["agents"], original["agents"])
        self.assertEqual(result["verdict"], original["verdict"])
        self.assertEqual(result["forecast"], original["forecast"])
        self.assertNotIn("debate_trace", result)

    async def test_live_verdict_reports_actual_consensus_and_verified_update(self):
        original = sample_run()
        original["verdict"]["disagreements"] = ["stale offline disagreement"]
        original["claims"].append({"id": "C3", "text": "New funding terms in fictional filing.",
                                   "evidence_ids": ["E3"], "status": "verified", "origin": "feed"})
        result = await self.run_mock(MockTransport(), original)
        self.assertEqual(result["agent_mode"], "local")
        self.assertIn("C3", result["verdict"]["claim_ids"])
        self.assertIn("New funding terms", result["verdict"]["summary"])
        self.assertIn("same assessment", result["verdict"]["disagreements"][0])
        self.assertIn("Quantitative asks", result["agents"][0]["challenge"])
        self.assertIn(original["claims"][0]["text"], result["agents"][0]["reply"])

    async def test_failed_round_waits_for_siblings_before_return(self):
        class MixedTransport(MockTransport):
            def __init__(self):
                super().__init__()
                self.started = 0
                self.completed = 0

            async def post(self, url, json):
                ordinal = self.started
                self.started += 1
                if ordinal:
                    await asyncio.sleep(0.02)
                self.requests.append((url, deepcopy(json)))
                answer = selection(claim_ids=["INVENTED"]) if ordinal == 0 else selection()
                self.completed += 1
                return httpx.Response(200, json={"choices": [{"message": {"content": __import__("json").dumps(answer)}}],
                                               "usage": {"total_tokens": 11}}, request=httpx.Request("POST", url))

        transport = MixedTransport()
        result = await self.run_mock(transport)
        self.assertEqual(result["agent_mode"], "failed")
        self.assertEqual(transport.started, 3)
        self.assertEqual(transport.completed, 3)
        self.assertEqual(result["metrics"]["tokens"], 33)

    async def test_unverified_claim_cannot_be_selected(self):
        result = await self.run_mock(MockTransport(selection(claim_ids=["UNTRUSTED"])))
        self.assertEqual(result["agent_mode"], "failed")

    async def test_freeform_facts_and_probability_fields_rejected(self):
        hostile = selection(summary="Uncited fact injected by model", probability=0.99)
        result = await self.run_mock(MockTransport(hostile))
        self.assertEqual(result["agent_mode"], "failed")
        self.assertNotIn("Uncited fact injected", json.dumps(result))
        self.assertEqual(result["forecast"]["probability"], 0.57)

    async def test_malformed_response_fails_closed(self):
        result = await self.run_mock(MockTransport("plain prose instead of JSON"))
        self.assertEqual(result["agent_mode"], "failed")
        self.assertNotIn("plain prose", json.dumps(result))

    async def test_missing_usage_is_unknown_not_zero(self):
        result = await self.run_mock(MockTransport(usage=None))
        self.assertEqual(result["agent_mode"], "local")
        self.assertIsNone(result["metrics"]["tokens"])

    async def test_network_error_redacted_and_usage_unknown(self):
        transport = MockTransport(failure=httpx.ReadTimeout("private token test-secret-key and internal endpoint"))
        result = await self.run_mock(transport)
        self.assertEqual(result["agent_mode"], "failed")
        self.assertNotIn("test-secret-key", json.dumps(result))
        self.assertNotIn("internal endpoint", json.dumps(result))
        self.assertIsNone(result["metrics"]["tokens"])

    async def test_unconfigured_live_mode_does_not_call_network(self):
        with patch.dict(os.environ, {"DESK_LLM_MODEL": ""}):
            transport = MockTransport()
            result = await self.run_mock(transport)
        self.assertEqual(result["agent_mode"], "failed")
        self.assertEqual(transport.requests, [])

    async def test_http_provider_url_rejected(self):
        with patch.dict(os.environ, {"DESK_LLM_BASE_URL": "http://provider.example/v1"}):
            transport = MockTransport()
            result = await self.run_mock(transport)
        self.assertEqual(result["agent_mode"], "failed")
        self.assertEqual(transport.requests, [])

    async def test_hosted_models_and_legacy_paid_settings_cannot_send_requests(self):
        configs = [
            {"DESK_AGENT_MODE": "live", "DESK_LLM_BASE_URL": "https://provider.example/v1"},
            {"DESK_LLM_BASE_URL": "https://provider.example/v1"},
            {"DESK_LLM_MODEL": "example:cloud"},
            {"DESK_LLM_BASE_URL": "http://user@127.0.0.1:8080/v1"},
        ]
        for config in configs:
            with self.subTest(config=config), patch.dict(os.environ, config):
                transport = MockTransport()
                result = await self.run_mock(transport)
                self.assertEqual(transport.requests, [])
                self.assertEqual(result["metrics"]["estimated_cost_usd"], 0)

    async def test_offline_mode_does_not_call_network(self):
        with patch.dict(os.environ, {"DESK_AGENT_MODE": "offline"}):
            transport = MockTransport()
            result = await self.run_mock(transport)
        self.assertEqual(result["agent_mode"], "offline")
        self.assertEqual(transport.requests, [])

    async def test_no_verified_claims_fails_without_calls(self):
        run = sample_run()
        run["claims"] = [run["claims"][-1]]
        transport = MockTransport()
        result = await self.run_mock(transport, run)
        self.assertEqual(result["agent_mode"], "failed")
        self.assertEqual(transport.requests, [])


if __name__ == "__main__":
    unittest.main()
