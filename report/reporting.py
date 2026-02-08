from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import pandas as pd


@dataclass(frozen=True)
class ReportConfig:
    output_dir: str = "report/output"


def ensure_output_dir(path: str) -> Path:
    out = Path(path)
    out.mkdir(parents=True, exist_ok=True)
    return out


def print_rebalance_suggestion(
    as_of: str,
    weights: Dict[str, float],
    buys: List[str],
    sells: List[str],
) -> None:
    print(f"调仓日期: {as_of}")
    print("目标仓位:")
    for code, weight in weights.items():
        print(f"  {code}: {weight:.2%}")
    print("买入:", ", ".join(buys) if buys else "无")
    print("卖出:", ", ".join(sells) if sells else "无")


def export_csv(nav: pd.DataFrame, trades: pd.DataFrame, output_dir: str) -> None:
    out = ensure_output_dir(output_dir)
    nav.to_csv(out / "nav.csv", index=False)
    trades.to_csv(out / "trades.csv", index=False)


def export_excel(nav: pd.DataFrame, trades: pd.DataFrame, output_dir: str) -> None:
    out = ensure_output_dir(output_dir)
    path = out / "report.xlsx"
    with pd.ExcelWriter(path) as writer:
        nav.to_excel(writer, index=False, sheet_name="NAV")
        trades.to_excel(writer, index=False, sheet_name="Trades")


def export_markdown(nav: pd.DataFrame, metrics: Dict[str, float], output_dir: str) -> None:
    out = ensure_output_dir(output_dir)
    lines = ["# 回测报告", "", "## 指标", ""]
    for key, value in metrics.items():
        lines.append(f"- {key}: {value:.4f}")
    lines.append("")
    lines.append("## 净值")
    lines.append("")
    lines.append(nav.tail(20).to_markdown(index=False))
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
