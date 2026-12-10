"""Economic invariants of the synthetic paper replay."""
import unittest
from copy import deepcopy

from desk.backtest import COST_RATE, DRAWDOWN_TRIGGER, FIRST_SIGNAL, replay
from desk.data import get_dataset
from desk.portfolio import allocate, target_weights


def panel_with_final_closes(tail):
    closes = [100] * (FIRST_SIGNAL + 1) + tail
    return [{"id": "A01", "sector": "Test", "prices": [
        {"session": session, "close": close} for session, close in enumerate(closes)
    ]}]


class BacktestTests(unittest.TestCase):
    def test_fill_lag_and_intermediate_drawdown(self):
        # The first price doubles before entry. The next price halves, then recovers.
        companies = panel_with_final_closes([200, 100, 200])
        result = replay(companies, lambda companies, t, dd: {"A01": 1})
        first_fill = result["curve"][1]["strategy_nav"]
        self.assertAlmostEqual(first_fill, 1 / (1 + COST_RATE))
        self.assertAlmostEqual(result["strategy"]["max_drawdown"], 1 - first_fill * 0.5)
        self.assertAlmostEqual(result["strategy"]["net_return"], first_fill - 1)
        self.assertEqual(result["strategy"], result["benchmark"])
        self.assertEqual(result["decisions"][0]["execution_session"], FIRST_SIGNAL + 1)
        self.assertTrue(result["decisions"][1]["defensive"])

    def test_trading_charges_both_legs_and_cash_keeps_value(self):
        companies = panel_with_final_closes([100] * 21)
        result = replay(companies, lambda companies, t, dd: {"A01": 1} if t == FIRST_SIGNAL else {})
        invested = 1 / (1 + COST_RATE)
        self.assertAlmostEqual(result["strategy"]["net_return"], invested * (1 - COST_RATE) - 1)
        self.assertAlmostEqual(result["strategy"]["cost_paid"], invested * COST_RATE * 2)
        self.assertAlmostEqual(result["strategy"]["turnover"], invested + 1)
        cash = replay(companies, lambda *_: {})
        self.assertEqual(cash["strategy"]["net_return"], 0)
        self.assertIsNone(cash["strategy"]["sharpe"])
        self.assertEqual(cash["strategy"]["turnover"], 0)

    def test_future_closes_cannot_change_past_decisions(self):
        original = get_dataset()["companies"]
        changed = deepcopy(original)
        cutoff = FIRST_SIGNAL + 41
        for company in changed:
            for row in company["prices"][cutoff + 1:]:
                row["close"] = 5
        base = allocate(original)["backtest"]
        other = allocate(changed)["backtest"]
        for field, key in [("curve", "session"), ("decisions", "signal_session")]:
            self.assertEqual([row for row in base[field] if row[key] <= cutoff],
                             [row for row in other[field] if row[key] <= cutoff])

    def test_drawdown_halves_nominal_exposure(self):
        companies = get_dataset()["companies"]
        normal = target_weights(companies, 299, 0)
        defensive = target_weights(companies, 299, DRAWDOWN_TRIGGER)
        self.assertTrue(normal)
        self.assertEqual({k: v * 0.5 for k, v in normal.items()}, defensive)

    def test_invalid_panel_rejected(self):
        companies = panel_with_final_closes([100, 101])
        companies[0]["prices"][-1]["session"] += 1
        with self.assertRaises(ValueError):
            allocate(companies)
