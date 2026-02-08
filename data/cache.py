from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pandas as pd


@dataclass(frozen=True)
class CachePaths:
    root: Path

    @property
    def etf_list(self) -> Path:
        return self.root / "etf_list.csv"

    def etf_daily(self, code: str) -> Path:
        safe_code = code.replace("/", "_")
        return self.root / "etf_daily" / f"{safe_code}.csv"

    def index_daily(self, code: str) -> Path:
        safe_code = code.replace("/", "_")
        return self.root / "index_daily" / f"{safe_code}.csv"


class DataCache:
    def __init__(self, root: Path) -> None:
        self.paths = CachePaths(root)
        self.paths.root.mkdir(parents=True, exist_ok=True)
        (self.paths.root / "etf_daily").mkdir(parents=True, exist_ok=True)
        (self.paths.root / "index_daily").mkdir(parents=True, exist_ok=True)

    def read_csv(self, path: Path) -> Optional[pd.DataFrame]:
        if not path.exists():
            return None
        df = pd.read_csv(path)
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"])
        return df

    def write_csv(self, path: Path, df: pd.DataFrame) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(path, index=False)
