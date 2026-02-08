from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

import pandas as pd


@dataclass(frozen=True)
class RiskConfig:
    max_positions: int = 3
    max_weight_per_asset: float = 0.4
    trend_filter_enabled: bool = False
    trend_ma_window: int = 200


def apply_max_positions(weights: Dict[str, float], max_positions: int) -> Dict[str, float]:
    if max_positions <= 0:
        return {}
    items = list(weights.items())[:max_positions]
    total = sum(w for _, w in items)
    if total == 0:
        return {}
    return {code: weight / total for code, weight in items}


def apply_trend_filter(
    index_df: pd.DataFrame,
    as_of: pd.Timestamp,
    ma_window: int,
) -> bool:
    df = index_df[index_df["date"] <= as_of].sort_values("date")
    if len(df) < ma_window:
        return False
    close = df["close"]
    ma = close.rolling(ma_window).mean().iloc[-1]
    return close.iloc[-1] >= ma
