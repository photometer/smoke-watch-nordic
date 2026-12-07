"""ECMWF Open Data IFS forecast (GRIB2). Global fields: crop to the domain after download."""

from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

from ecmwf.opendata import Client

from smoke_watch.domain import Domain


@cache
def _client() -> Client:
    """Open Data client for the 0.25 degree IFS forecast, built on first use."""
    return Client(
        source="ecmwf",
        model="ifs",
        resol="0p25",
        preserve_request_order=False,
        infer_stream_keyword=True,
    )


@dataclass(frozen=True)
class IfsOpenDataSource:
    """IFS forecast fields on pressure levels, one GRIB2 file per 00 UTC run.

    Open Data keeps only the last few days of runs, so this works for recent run dates only.
    """

    name: str
    params: tuple[str, ...]
    levels_hpa: tuple[int, ...]
    steps_h: tuple[int, ...]

    def find(self, domain: Domain, day: date) -> list[date]:
        """One run per run date (`day` is the run date). The fields are global."""
        return [day]

    def file_name(self, item: date) -> str:
        return f"ifs_{'_'.join(self.params)}_{item:%Y%m%d}00.grib2"

    def fetch(self, items: list[date], out_dir: Path) -> list[Path]:
        out_dir.mkdir(parents=True, exist_ok=True)
        paths = []
        for run_date in items:
            path = out_dir / self.file_name(run_date)
            _client().retrieve(
                date=int(f"{run_date:%Y%m%d}"),
                time=0,
                type="fc",
                step=list(self.steps_h),
                param=list(self.params),
                levtype="pl",
                levelist=list(self.levels_hpa),
                target=str(path),
            )
            paths.append(path)
        return paths


IFS_WIND = IfsOpenDataSource(
    "ecmwf", params=("u", "v"), levels_hpa=(850,), steps_h=tuple(range(0, 73, 6))
)
