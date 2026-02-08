from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional

import pandas as pd

from backtest.simple_backtest import BacktestConfig, compute_metrics, run_backtest
from data.akshare_client import AkShareClient, AkShareConfig
from report.reporting import (
    ReportConfig,
    export_csv,
    export_excel,
    export_markdown,
    print_rebalance_suggestion,
)
from risk.rules import RiskConfig, apply_max_positions, apply_trend_filter
from strategies.momentum_rotation import (
    MomentumConfig,
    build_target_weights,
    compute_momentum_score,
    generate_rebalance_dates,
    latest_rebalance_date,
    select_top_assets,
)


@dataclass(frozen=True)
class AppConfig:
    etf_codes: Optional[List[str]] = None
    index_code: Optional[str] = "sh000300"
    start: date = date(2018, 1, 1)
    end: date = date.today()


def load_price_data(client: AkShareClient, codes: List[str], start: date, end: date) -> Dict[str, pd.DataFrame]:
    data: Dict[str, pd.DataFrame] = {}
    for code in codes:
        code_str = str(code).strip()
        if not code_str:
            continue
        df = client.get_etf_daily(code_str, start=start, end=end)
        if not df.empty:
            data[code_str] = df
    return data


def build_latest_suggestion(
    price_data: Dict[str, pd.DataFrame],
    index_data: Optional[pd.DataFrame],
    strat_cfg: MomentumConfig,
    risk_cfg: RiskConfig,
    end: date,
) -> Dict[str, float]:
    all_dates = sorted(
        {d for df in price_data.values() for d in df["date"]}
    )
    as_of = latest_rebalance_date(all_dates, strat_cfg.rebalance_freq, end)

    if index_data is not None and risk_cfg.trend_filter_enabled:
        if not apply_trend_filter(index_data, as_of, risk_cfg.trend_ma_window):
            return {}

    signals: Dict[str, float] = {}
    momenta: Dict[str, float] = {}
    for code, df in price_data.items():
        df = df[df["date"] <= as_of]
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
        return {}
    target_weights = build_target_weights(selected, risk_cfg.max_weight_per_asset)
    target_weights = apply_max_positions(target_weights, risk_cfg.max_positions)
    return target_weights


def diff_holdings(prev: Dict[str, float], target: Dict[str, float]) -> Dict[str, List[str]]:
    prev_set = set(prev)
    target_set = set(target)
    buys = sorted(target_set - prev_set)
    sells = sorted(prev_set - target_set)
    return {"buys": buys, "sells": sells}


def main() -> None:
    app_cfg = AppConfig()
    ak_cfg = AkShareConfig()
    strat_cfg = MomentumConfig(lookback_days=120, rebalance_freq="M", top_n=3)
    risk_cfg = RiskConfig(max_positions=3, max_weight_per_asset=0.4, trend_filter_enabled=False)
    bt_cfg = BacktestConfig(start=app_cfg.start, end=app_cfg.end)
    report_cfg = ReportConfig()

    client = AkShareClient(ak_cfg)

    if app_cfg.etf_codes:
        codes = app_cfg.etf_codes
    else:
        etf_list = client.get_etf_list()
        codes = etf_list["code"].tolist()

    price_data = load_price_data(client, codes, app_cfg.start, app_cfg.end)
    index_data = None
    if app_cfg.index_code:
        index_data = client.get_index_daily(app_cfg.index_code, app_cfg.start, app_cfg.end)

    result = run_backtest(price_data, index_data, strat_cfg, risk_cfg, bt_cfg)
    metrics = compute_metrics(result.nav)

    export_csv(result.nav, result.trades, report_cfg.output_dir)
    export_excel(result.nav, result.trades, report_cfg.output_dir)
    export_markdown(result.nav, metrics, report_cfg.output_dir)

    latest_weights = build_latest_suggestion(price_data, index_data, strat_cfg, risk_cfg, app_cfg.end)
    prev_weights = {}
    if len(result.trades) >= 2:
        prev_trade = result.trades.iloc[-2]
        prev_weights = _parse_weights(prev_trade.get("details", ""))
    diff = diff_holdings(prev_weights, latest_weights)

    all_dates = sorted({d for df in price_data.values() for d in df["date"]})
    rebalance_dates = generate_rebalance_dates(all_dates, strat_cfg.rebalance_freq)
    as_of = pd.Timestamp(rebalance_dates[-1]).strftime("%Y-%m-%d") if rebalance_dates else "N/A"
    print_rebalance_suggestion(as_of, latest_weights, diff["buys"], diff["sells"])


def _parse_weights(details: str) -> Dict[str, float]:
    weights: Dict[str, float] = {}
    if not details:
        return weights
    parts = [p.strip() for p in details.split(",") if p.strip()]
    for part in parts:
        if ":" not in part:
            continue
        code, weight_str = part.split(":", 1)
        weight_str = weight_str.strip().replace("%", "")
        try:
            weights[code.strip()] = float(weight_str) / 100
        except ValueError:
            continue
    return weights


if __name__ == "__main__":
    main()
