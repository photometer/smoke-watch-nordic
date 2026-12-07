"""NASA FIRMS active fire detections (area API, CSV), one file per product and day."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import requests

from smoke_watch.config import get_settings
from smoke_watch.domain import Domain

FIRMS_BASE_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"


def firms_url(map_key: str, source: str, area: str, day_range: int, day: date) -> str:
    """Build a FIRMS area API URL.

    URLs are joined with "/" explicitly: os.path.join would insert backslashes on Windows.
    """
    return "/".join([FIRMS_BASE_URL, map_key, source, area, str(day_range), day.isoformat()])


def fetch_firms_csv(
    domain: Domain,
    day: date,
    map_key: str,
    source: str = "MODIS_SP",
    day_range: int = 1,
    timeout_s: float = 60.0,
) -> str:
    """Download fire detections for the domain as CSV text.

    `source` examples: MODIS_SP and VIIRS_SNPP_SP for archive data, *_NRT for recent days.
    """
    url = firms_url(map_key, source, domain.bbox.firms_area(), day_range, day)
    response = requests.get(url, timeout=timeout_s)
    response.raise_for_status()
    return response.text


@dataclass(frozen=True)
class FirmsQuery:
    """One FIRMS request: fire detections over a domain on one day."""

    domain: Domain
    day: date


@dataclass(frozen=True)
class FirmsSource:
    """Fire detections of one FIRMS product (e.g. MODIS_SP, VIIRS_SNPP_SP)."""

    name: str
    product: str

    def find(self, domain: Domain, day: date) -> list[FirmsQuery]:
        """FIRMS answers any area and day, so there is always exactly one file to get."""
        return [FirmsQuery(domain, day)]

    def file_name(self, item: FirmsQuery) -> str:
        return f"firms_{self.product}_{item.day:%Y%m%d}.csv"

    def fetch(self, items: list[FirmsQuery], out_dir: Path) -> list[Path]:
        """Download one CSV per query. The map key comes from SMOKE_FIRMS_MAP_KEY."""
        map_key = get_settings().firms_map_key.get_secret_value()
        out_dir.mkdir(parents=True, exist_ok=True)
        paths = []
        for query in items:
            path = out_dir / self.file_name(query)
            text = fetch_firms_csv(query.domain, query.day, map_key, source=self.product)
            path.write_text(text, encoding="utf-8")
            paths.append(path)
        return paths


FIRMS_MODIS = FirmsSource("firms", product="MODIS_SP")
