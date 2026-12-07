"""NILU air quality stations and hourly observations (JSON API), one file per day."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

from smoke_watch.domain import Domain


def fetch_stations() -> pd.DataFrame:
    """Station metadata: id, name, lat, lon."""
    raise NotImplementedError


def fetch_observations(day: date, component: str = "PM2.5") -> pd.DataFrame:
    """Hourly observations of `component` for all stations on the given day."""
    raise NotImplementedError


@dataclass(frozen=True)
class NiluSource:
    """Hourly station observations of one component (e.g. PM2.5), saved as Parquet."""

    name: str
    component: str

    def find(self, domain: Domain, day: date) -> list[date]:
        """All Norwegian stations in one file, so the domain is not needed."""
        return [day]

    def file_name(self, item: date) -> str:
        component = self.component.lower().replace(".", "")
        return f"nilu_{component}_{item:%Y%m%d}.parquet"

    def fetch(self, items: list[date], out_dir: Path) -> list[Path]:
        out_dir.mkdir(parents=True, exist_ok=True)
        paths = []
        for day in items:
            path = out_dir / self.file_name(day)
            fetch_observations(day, self.component).to_parquet(path)
            paths.append(path)
        return paths


NILU_PM25 = NiluSource("nilu", component="PM2.5")
