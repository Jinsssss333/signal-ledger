"""Self-financing paper replay on aligned synthetic session closes."""
from math import fsum
from statistics import mean, stdev


COST_RATE = 0.001  # 10 bps per unit of equity bought or sold
FIRST_SIGNAL = 160
REBALANCE_INTERVAL = 20
DRAWDOWN_TRIGGER = 0.05


class PaperBook:
    def __init__(self):
        self.holdings = {}  # marked position values, in units of initial NAV
        self.cash = self.peak = self.nav = 1.0
        self.max_drawdown = self.drawdown = self.turnover = self.cost_paid = 0.0
        self.returns = []

    def settle(self, relatives, targets):
        previous = self.nav
        self.holdings = {name: value * relatives[name] for name, value in self.holdings.items()}
        before_trade = self.cash + fsum(self.holdings.values())
        if targets is not None:
            self.rebalance(before_trade, targets)
        self.nav = self.cash + fsum(self.holdings.values())
        self.peak = max(self.peak, self.nav)
        self.drawdown = 1 - self.nav / self.peak
        self.max_drawdown = max(self.max_drawdown, self.drawdown)
        self.returns.append(self.nav / previous - 1)

    def rebalance(self, before, targets):
        """Solve post-fee NAV so cash pays actual fees on both buys and sells."""
        if any(weight < 0 for weight in targets.values()) or fsum(targets.values()) > 1 + 1e-12:
            raise ValueError("Invalid long-only paper allocation")
        names = targets.keys() | self.holdings.keys()

        def traded_value(after):
            return fsum(abs(after * targets.get(name, 0) - self.holdings.get(name, 0)) for name in names)

        after = before
        # Fixed point has contraction <= COST_RATE for non-levered targets.
        for _ in range(12):
            after = before - COST_RATE * traded_value(after)
        traded = traded_value(after)
        self.cost_paid += COST_RATE * traded
        self.turnover += traded / before
        self.holdings = {name: after * weight for name, weight in targets.items() if weight > 0}
        self.cash = after * max(0.0, 1 - fsum(targets.values()))

    def metrics(self):
        dispersion = stdev(self.returns) if len(self.returns) > 1 else 0
        return {"net_return": self.nav - 1, "max_drawdown": self.max_drawdown,
                "sharpe": mean(self.returns) / dispersion if dispersion else None,
                "turnover": self.turnover, "cost_paid": self.cost_paid}


def replay(companies, choose_weights):
    """Decide at close t, fill at close t+1 after marking old positions."""
    strategy, benchmark = PaperBook(), PaperBook()
    prices = {company["id"]: company["prices"] for company in companies}
    last_session = len(companies[0]["prices"]) - 1
    benchmark_weights = {name: 1 / len(prices) for name in prices}
    decisions, curve = [], []
    last_defensive = False
    scheduled = (None, None)
    for session in range(FIRST_SIGNAL, last_session + 1):
        if session > FIRST_SIGNAL:
            relatives = {name: rows[session]["close"] / rows[session - 1]["close"]
                         for name, rows in prices.items()}
            strategy.settle(relatives, scheduled[0])
            benchmark.settle(relatives, scheduled[1])
        curve.append({"session": session, "strategy_nav": strategy.nav, "benchmark_nav": benchmark.nav,
                      "strategy_drawdown": strategy.drawdown})
        scheduled = (None, None)
        if session == last_session:
            break
        regular = (session - FIRST_SIGNAL) % REBALANCE_INTERVAL == 0
        defensive = strategy.drawdown >= DRAWDOWN_TRIGGER
        if regular or (defensive and not last_defensive):
            target = choose_weights(companies, session, strategy.drawdown)
            scheduled = (target, benchmark_weights if regular else None)
            decisions.append({"signal_session": session, "execution_session": session + 1,
                              "defensive": defensive, "scheduled_rebalance": regular,
                              "target_weights": target})
            last_defensive = defensive
    return {"strategy": strategy.metrics(), "benchmark": benchmark.metrics(),
            "observations": len(strategy.returns), "signal_count": len(decisions),
            "current_drawdown": strategy.drawdown, "decisions": decisions, "curve": curve,
            "assumptions": {"mode": "synthetic", "first_signal_session": FIRST_SIGNAL,
                            "rebalance_interval_sessions": REBALANCE_INTERVAL, "execution_lag_sessions": 1,
                            "cost_bps_per_equity_side": COST_RATE * 10000, "cash_return": 0,
                            "risk_free_return": 0, "sharpe_units": "per synthetic session, unannualized",
                            "turnover": "Sum of buys plus sells divided by pre-trade NAV at each fill",
                            "cost_units": "Fraction of initial NAV",
                            "benchmark": "Fully invested equal-weight basket on regular rebalance dates, same closes and costs",
                            "execution": "Fractional positions at next close; 10 bps friction per buy or sell, no separate liquidity model",
                            "terminal_value": "Marked to last close without forced liquidation"}}
