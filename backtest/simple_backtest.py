from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional

import pandas as pd

from strategies.momentum_rotation import (
    MomentumConfig,
    build_target_weights,
    compute_momentum_score,
    generate_rebalance_dates,
    select_top_assets,
)
from risk.rules import RiskConfig, apply_max_positions, apply_trend_filter


@dataclass(frozen=True)
class BacktestConfig:
    start: date
    end: date
    initial_cash: float = 1_000_000.0
    transaction_cost: float = 0.0


@dataclass
class BacktestResult:
    nav: pd.DataFrame
    trades: pd.DataFrame


def run_backtest(
    price_data: Dict[str, pd.DataFrame],
    index_data: Optional[pd.DataFrame],
    strat_cfg: MomentumConfig,
    risk_cfg: RiskConfig,
    bt_cfg: BacktestConfig,
) -> BacktestResult:
    all_dates = sorted(
        pd.to_datetime([d for df in price_data.values() for d in df["date"]])
    )
    rebalance_dates = generate_rebalance_dates(all_dates, strat_cfg.rebalance_freq)
    rebalance_dates = [
        d for d in rebalance_dates
        if bt_cfg.start <= pd.Timestamp(d).date() <= bt_cfg.end
    ]

    nav_rows: List[Dict[str, float]] = []
    trades: List[Dict[str, str]] = []
    holdings: Dict[str, float] = {}
    cash = bt_cfg.initial_cash

    for current_date in rebalance_dates:
        current_date = pd.Timestamp(current_date)
        if index_data is not None and risk_cfg.trend_filter_enabled:
            if not apply_trend_filter(index_data, current_date, risk_cfg.trend_ma_window):
                holdings = {}
                nav = cash
                nav_rows.append({"date": current_date, "nav": nav})
                trades.append({
                    "date": current_date.strftime("%Y-%m-%d"),
                    "action": "ALL_SELL",
                    "details": "Trend filter: move to cash",
                })
                continue

        signals: Dict[str, float] = {}
        momenta: Dict[str, float] = {}
        for code, df in price_data.items():
            df = df[df["date"] <= current_date]
            if len(df) < strat_cfg.lookback_days + 1:
                continue
            score, momentum = compute_momentum_score(
                df, strat_cfg.lookback_days, strat_cfg.risk_aversion
            )
            if pd.notna(score) and pd.notna(momentum):
                signals[code] = float(score)
                momenta[code] = float(momentum)

        selected = select_top_assets(signals, strat_cfg.top_n)
        if not selected or all(momenta.get(code, -1.0) <= 0 for code, _ in selected):
            target_weights: Dict[str, float] = {}
        else:
            target_weights = build_target_weights(selected, risk_cfg.max_weight_per_asset)
            target_weights = apply_max_positions(target_weights, risk_cfg.max_positions)

        prices = {
            code: df[df["date"] <= current_date]["close"].iloc[-1]
            for code, df in price_data.items()
            if code in target_weights
        }

        nav = cash + sum(holdings.get(code, 0.0) * prices.get(code, 0.0) for code in holdings)
        if nav <= 0:
            break

        new_holdings: Dict[str, float] = {}
        for code, weight in target_weights.items():
            alloc = nav * weight
            price = prices.get(code)
            if price is None or price <= 0:
                continue
            shares = alloc / price
            new_holdings[code] = shares

        turnover = sum(
            abs(new_holdings.get(code, 0.0) - holdings.get(code, 0.0)) * prices.get(code, 0.0)
            for code in set(new_holdings) | set(holdings)
        )
        cash = nav - sum(
            new_holdings[code] * prices.get(code, 0.0) for code in new_holdings
        )
        cash -= turnover * bt_cfg.transaction_cost

        trades.append({
            "date": current_date.strftime("%Y-%m-%d"),
            "action": "REBALANCE",
            "details": ", ".join(
                f"{code}:{weight:.2%}" for code, weight in target_weights.items()
            ),
        })

        holdings = new_holdings
        nav_rows.append({"date": current_date, "nav": nav})

    nav_df = pd.DataFrame(nav_rows)
    trades_df = pd.DataFrame(trades)
    return BacktestResult(nav=nav_df, trades=trades_df)


def compute_metrics(nav: pd.DataFrame) -> Dict[str, float]:
    if nav.empty:
        return {}
    nav = nav.sort_values("date")
    returns = nav["nav"].pct_change().dropna()
    if returns.empty:
        return {}
    total_return = nav["nav"].iloc[-1] / nav["nav"].iloc[0] - 1.0
    annualized = (1 + total_return) ** (252 / max(len(returns), 1)) - 1
    cummax = nav["nav"].cummax()
    drawdown = (nav["nav"] - cummax) / cummax
    max_dd = drawdown.min()
    sharpe = (returns.mean() / returns.std()) * (252 ** 0.5) if returns.std() != 0 else 0.0
    return {
        "total_return": float(total_return),
        "annualized_return": float(annualized),
        "max_drawdown": float(max_dd),
        "sharpe": float(sharpe),
    }
