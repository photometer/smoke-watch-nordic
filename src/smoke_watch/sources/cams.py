"""CAMS global composition forecast (AOD, PM2.5) from the Atmosphere Data Store, GRIB."""

from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

import cdsapi

from smoke_watch.domain import Domain


@cache
def _client() -> cdsapi.Client:
    """Atmosphere Data Store client, built on first use.

    cdsapi reads CDSAPI_URL and CDSAPI_KEY from the environment (.env.dev / .env.dev.local).
    """
    return cdsapi.Client()


@dataclass(frozen=True)
class CamsForecastQuery:
    """One CAMS request: the 00 UTC forecast run of `run_date`, cut to the domain."""

    domain: Domain
    run_date: date


@dataclass(frozen=True)
class CamsForecastSource:
    """CAMS global atmospheric composition forecast for the domain, one GRIB file per run.

    TODO: fetch with _client().retrieve(...); the request takes the area as
    domain.bbox.cds_area().
    """

    name: str

    def find(self, domain: Domain, day: date) -> list[CamsForecastQuery]:
        """One run per run date (`day` is the run date in the forecast pipeline)."""
        return [CamsForecastQuery(domain, day)]

    def file_name(self, item: CamsForecastQuery) -> str:
        return f"cams_forecast_{item.run_date:%Y%m%d}00.grib"

    def fetch(self, items: list[CamsForecastQuery], out_dir: Path) -> list[Path]:
        raise NotImplementedError


CAMS_FORECAST = CamsForecastSource("cams")
