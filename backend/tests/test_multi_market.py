from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch, Mock
from desk import market, providers


class MultiMarketTests(TestCase):
    def test_replay_every_stock(self):
        def snapshot(symbol="RELIANCE", **kwargs):
            rows = [{"session":i, "date":str(date(2026,12,9)-timedelta(days=259-i)),
                     "close":100+i*(0.13 if symbol=="NIFTY50" else 0.2)+i%7} for i in range(260)]
            meta = {"provider":"fixture","url":"https://example.org","as_of":"2026-12-09T10:00:00+00:00",
                    "basis":"fixture","tool":"fixture","fetched_at":"2026-12-09T10:01:00+00:00"}
            return {"prices":rows,"history":meta,"quote":dict(meta,price=rows[-1]["close"])}
        with patch.object(market,"load_market_prices",snapshot):
            for symbol in market.COMPANIES:
                with self.subTest(symbol=symbol):
                    run=market.build_market_run(symbol)
                    self.assertEqual(run["forecast"]["benchmark"],"NIFTY 50")
                    self.assertEqual(len(run["portfolio"]["universe"]),4)
                    self.assertTrue(any(e.get("role")=="filing" for e in run["evidence"]))
                    event=run["market"]["releases"][0]
                    child=market.build_market_run(symbol,dict(company_id=symbol,source_type="RBI_POLICY",
                        headline=event["headline"],body=event["text"]),run)
                    self.assertEqual(child["security"]["status"],"corroborated")
                    self.assertEqual(child["dataset_hash"],run["dataset_hash"])
                    self.assertEqual(child["forecast"],run["forecast"])
                    self.assertNotEqual(child["verdict"],run["verdict"])

    def test_feed_cache(self):
        with TemporaryDirectory() as folder, patch.object(providers,"ROOT",Path(folder)):
            fetch=Mock(return_value=[{"title":"Example"}])
            self.assertEqual(providers.cached("test",fetch)["status"],"fresh")
            self.assertEqual(providers.cached("test",fetch)["status"],"cached")
            fetch.assert_called_once()
            self.assertEqual(providers.cached("other",Mock(side_effect=OSError))["status"],"unavailable")

    def test_adjusted_history_and_mcp_mapping(self):
        from types import SimpleNamespace
        from datetime import datetime
        frame=Mock()
        frame.dropna.return_value.iterrows.return_value=[
            (datetime(2025,1,1)+timedelta(days=i),dict(Open=10,High=12,Low=9,Close=11,Volume=50))
            for i in range(190)]
        ticker=Mock()
        ticker.return_value.history.return_value=frame
        row=dict(symbol="TCS",series="EQ",lastTradedPrice=120,latestTimestamp="2026-12-09 15:00:00")
        nse=SimpleNamespace(nse_mcp_cm_get_stock_quote=lambda symbol: {"stock":row},
                            nse_mcp_cm_get_index_quote=lambda symbol: {"index":dict(row,indexName=symbol)})
        with patch.dict("sys.modules",yfinance=SimpleNamespace(Ticker=ticker),nsepython=nse):
            self.assertEqual(providers.adjusted("NIFTY50")["rows"][0]["volume"],50)
            ticker.assert_called_once_with("^NSEI")
            self.assertEqual(providers.mcp_quote("TCS")["price"],120)
            self.assertEqual(providers.mcp_quote("NIFTY50")["as_of"],"2026-12-09T09:30:00+00:00")
            with self.assertRaises(ValueError):
                providers.mcp_quote("INFY")
