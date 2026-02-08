from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional

import pandas as pd

from .cache import DataCache


class AkShareMissing(RuntimeError):
    pass


@dataclass(frozen=True)
class AkShareConfig:
    cache_dir: str = "data/cache"


class AkShareClient:
    def __init__(self, config: AkShareConfig) -> None:
        self.config = config
        self.cache = DataCache(Path(config.cache_dir))

    def get_etf_list(self, refresh: bool = False) -> pd.DataFrame:
        cache_path = self.cache.paths.etf_list
        if not refresh:
            cached = self.cache.read_csv(cache_path)
            if cached is not None:
                return cached
        ak = _import_akshare()
        df = ak.fund_etf_spot_ths()
        print(df)
        column_map = {}
        if "代码" in df.columns:
            column_map["代码"] = "code"
        if "名称" in df.columns:
            column_map["名称"] = "name"
        if "证券代码" in df.columns:
            column_map["证券代码"] = "code"
        if "证券简称" in df.columns:
            column_map["证券简称"] = "name"
        if "基金代码" in df.columns:
            column_map["基金代码"] = "code"
        if "基金名称" in df.columns:
            column_map["基金名称"] = "name"
        df = df.rename(columns=column_map)
        if "code" not in df.columns:
            raise ValueError("fund_etf_spot_ths 返回结果缺少代码列")
        if "name" not in df.columns:
            df["name"] = ""
        df = df[["code", "name"]]
        df = df.dropna().drop_duplicates()
        df["code"] = df["code"].astype(str).str.strip()
        self.cache.write_csv(cache_path, df)
        return df

    def get_etf_daily(
        self,
        code: str,
        start: Optional[date] = None,
        end: Optional[date] = None,
        refresh: bool = False,
    ) -> pd.DataFrame:
        cache_path = self.cache.paths.etf_daily(code)
        if not refresh:
            cached = self.cache.read_csv(cache_path)
            if cached is not None:
                return _filter_dates(cached, start, end)
        ak = _import_akshare()
        df = ak.fund_etf_hist_sina(symbol=_to_sina_symbol(code))
        if df.empty:
            return df
        df = df.rename(
            columns={
                "date": "date",
                "open": "open",
                "close": "close",
                "high": "high",
                "low": "low",
                "volume": "volume",
            }
        )[["date", "open", "high", "low", "close", "volume"]]
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date")
        self.cache.write_csv(cache_path, df)
        return _filter_dates(df, start, end)

    def get_index_daily(
        self,
        code: str,
        start: Optional[date] = None,
        end: Optional[date] = None,
        refresh: bool = False,
    ) -> pd.DataFrame:
        cache_path = self.cache.paths.index_daily(code)
        if not refresh:
            cached = self.cache.read_csv(cache_path)
            if cached is not None:
                return _filter_dates(cached, start, end)
        ak = _import_akshare()
        df = ak.stock_zh_index_daily(symbol=code)
        df = df.rename(
            columns={
                "date": "date",
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "volume": "volume",
            }
        )[["date", "open", "high", "low", "close", "volume"]]
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date")
        self.cache.write_csv(cache_path, df)
        return _filter_dates(df, start, end)


def _import_akshare():
    try:
        import akshare as ak  # type: ignore
    except Exception as exc:  # pragma: no cover - depends on runtime
        raise AkShareMissing(
            "AkShare not installed. Run: pip install akshare"
        ) from exc
    return ak


def _format_date(value: Optional[date]) -> Optional[str]:
    if value is None:
        return None
    return value.strftime("%Y%m%d")


def _filter_dates(
    df: pd.DataFrame,
    start: Optional[date],
    end: Optional[date],
) -> pd.DataFrame:
    if start is not None:
        df = df[df["date"] >= pd.Timestamp(start)]
    if end is not None:
        df = df[df["date"] <= pd.Timestamp(end)]
    return df.reset_index(drop=True)


def _to_sina_symbol(code: str) -> str:
    code = str(code).strip()
    if code.startswith(("5", "6", "9")):
        return f"sh{code}"
    return f"sz{code}"
