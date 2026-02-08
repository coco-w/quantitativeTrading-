from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Dict, Iterable, List, Tuple

import pandas as pd


@dataclass(frozen=True)
class MomentumConfig:
    lookback_days: int = 120
    rebalance_freq: str = "M"  # 'W' for weekly, 'M' for monthly
    top_n: int = 3
    risk_aversion: float = 0.5


def compute_momentum(prices: pd.DataFrame, lookback_days: int) -> pd.Series:
    prices = prices.sort_values("date")
    prices = prices.set_index("date")["close"]
    shifted = prices.shift(lookback_days)
    momentum = (prices / shifted) - 1.0
    return momentum


def compute_momentum_score(
    prices: pd.DataFrame,
    lookback_days: int,
    risk_aversion: float,
) -> tuple[float, float]:
    prices = prices.sort_values("date")
    closes = prices.set_index("date")["close"]
    if len(closes) < lookback_days + 1:
        return float("nan"), float("nan")
    momentum = (closes.iloc[-1] / closes.iloc[-1 - lookback_days]) - 1.0
    returns = closes.pct_change().dropna().iloc[-lookback_days:]
    if returns.empty:
        return float("nan"), float("nan")
    vol = returns.std() * (252 ** 0.5)
    score = momentum - risk_aversion * vol
    return float(score), float(momentum)


def generate_rebalance_dates(
    trading_dates: Iterable[pd.Timestamp],
    freq: str,
) -> List[pd.Timestamp]:
    index = pd.DatetimeIndex(sorted(trading_dates))
    if index.empty:
        return []
    grouped = index.to_series().groupby(index.to_period(freq)).last()
    return list(grouped.values)


def select_top_assets(
    signals: Dict[str, float],
    top_n: int,
) -> List[Tuple[str, float]]:
    ranked = sorted(signals.items(), key=lambda item: item[1], reverse=True)
    return ranked[:top_n]


def build_target_weights(
    selected: List[Tuple[str, float]],
    max_weight: float,
) -> Dict[str, float]:
    if not selected:
        return {}
    n = len(selected)
    base = min(1.0 / n, max_weight)
    weights = {code: base for code, _ in selected}
    total = sum(weights.values())
    if total <= 0:
        return {}
    return {code: weight / total for code, weight in weights.items()}


def latest_rebalance_date(
    all_dates: Iterable[pd.Timestamp],
    freq: str,
    end: date,
) -> pd.Timestamp:
    dates = [d for d in all_dates if d <= pd.Timestamp(end)]
    rebals = generate_rebalance_dates(dates, freq)
    if not rebals:
        raise ValueError("No rebalance dates available for the given range")
    return rebals[-1]
