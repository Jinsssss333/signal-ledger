"""Exercise the NSE boundary with generated data and no external network calls."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx

from desk import market_prices as market


class MarketPricesTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("desk.providers.adjusted", side_effect=ImportError))
        self.enterContext(patch("desk.providers.mcp_quote", side_effect=ImportError))
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = Path(folder.name) / "test.json"
        self.now = datetime(2026, 12, 10, 8, 45, tzinfo=timezone.utc)
        self.requests = []
        self.outage = False
        self.symbol = "RELIANCE"
        self.quote_time = "2026-12-10 14:14:00"
        client = httpx.Client
        self.enterContext(patch.object(market, "CACHE", self.cache))
        self.enterContext(patch.object(market, "_now", side_effect=lambda: self.now))
        self.enterContext(patch.object(market.httpx, "Client", side_effect=lambda **options: client(
            transport=httpx.MockTransport(self.respond), **options)))

    def respond(self, request):
        self.requests.append(request)
        self.assertIn(str(request.url), (market.QUOTE_URL, market.HISTORY_URL))
        self.assertNotIn("Authorization", request.headers)
        if self.outage:
            return httpx.Response(503)
        body = json.loads(request.content)
        if body["method"] == "initialize":
            return httpx.Response(200, json={"result": {"protocolVersion": "2025-03-26"}},
                                  headers={"mcp-session-id": "session"})
        self.assertEqual(request.headers["mcp-session-id"], "session")
        if body["method"] == "notifications/initialized":
            return httpx.Response(202)
        args = body["params"]["arguments"]
        self.assertEqual(args["symbol"], "RELIANCE")
        if body["params"]["name"] == "get_stock_history":
            end = datetime.fromisoformat(args["endDate"]).date()
            records = [{"symbol": self.symbol, "series": "EQ", "close": 100 + i,
                        "date": (end - timedelta(days=i)).isoformat()} for i in range(30)]
            records[2]["series"] = "T0"
            result = {"symbol": "RELIANCE", "trading_days": len(records), "data": records,
                      "next_end_date": (end - timedelta(days=30)).isoformat()}
        else:
            self.assertEqual(body["params"]["name"], "cm_get_stock_quote")
            result = {"stock": {"symbol": self.symbol, "series": "EQ", "lastTradedPrice": 172.3,
                                "latestTimestamp": self.quote_time}}
        return httpx.Response(200, json={"id": body["id"], "result": {
            "content": [{"type": "text", "text": json.dumps(result)}]}})

    def test_pages_only_eq_completed_bars_and_reuses_cache(self):
        result = market.load_market_prices()
        prices = result["prices"]
        self.assertEqual(len(prices), 8 * 29 - 1)
        self.assertEqual(prices[-1], {"session": 230, "date": "2026-12-09", "close": 101})
        self.assertEqual(result["quote"]["as_of"], "2026-12-10T08:44:00+00:00")
        self.assertEqual(result["quote"]["kind"], "delayed")
        self.assertEqual(result["history"]["as_of"], "2026-12-09T10:00:00+00:00")
        self.assertEqual(result["cache_status"], "fresh")
        count = len(self.requests)
        self.assertEqual(market.load_market_prices()["cache_status"], "cached")
        self.assertEqual(len(self.requests), count)
        self.now += timedelta(seconds=61)
        market.load_market_prices()
        self.assertEqual({str(r.url) for r in self.requests[count:]}, {market.QUOTE_URL})

    def test_outage_preserves_last_good_cache_and_original_times(self):
        first = market.load_market_prices()
        original = self.cache.read_bytes()
        self.outage = True
        self.now += timedelta(days=1)
        cached = market.load_market_prices()
        self.assertEqual(cached["cache_status"], "stale")
        self.assertEqual(cached["quote"], first["quote"])
        self.assertEqual(cached["history"], first["history"])
        self.assertTrue(cached["warnings"])
        self.assertEqual(self.cache.read_bytes(), original)

    def test_future_quote_falls_back_to_last_close(self):
        self.quote_time = "2026-12-10 15:00:00"
        result = market.load_market_prices()
        self.assertEqual(result["quote"]["kind"], "eod")
        self.assertEqual(result["quote"]["price"], result["prices"][-1]["close"])
        self.assertEqual(result["quote"]["as_of"], result["history"]["as_of"])
        self.assertEqual(result["cache_status"], "stale")

    def test_invalid_instrument_and_corrupt_cache_fail_closed(self):
        self.symbol = "OTHER"
        self.cache.write_text("broken", encoding="utf-8")
        with self.assertRaises(market.MarketDataUnavailable):
            market.load_market_prices()
        self.assertEqual(self.cache.read_text(encoding="utf-8"), "broken")

    def test_invalid_or_short_series_cannot_replace_completed_history(self):
        original = market.load_market_prices()
        history = json.loads(self.cache.read_text(encoding="utf-8"))["history"]
        fresh = history["rows"]
        self.now += timedelta(days=1)
        for invalid in (fresh[:180], fresh + fresh, [{**fresh[0], "close": float("nan")}, *fresh[1:]]):
            with patch.object(market, "_fetch_history", return_value={**history, "rows": invalid}):
                result = market.load_market_prices()
            self.assertEqual(result["prices"], original["prices"])
            self.assertEqual(result["cache_status"], "stale")
