"""NASA Earthdata products (MAIAC, VIIRS Deep Blue) found and downloaded with earthaccess."""

import posixpath
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path
from urllib.parse import urlparse

import earthaccess as ea

from smoke_watch.domain import Domain


@cache
def _login() -> ea.Auth:
    """Log in once, from EARTHDATA_USERNAME / EARTHDATA_PASSWORD (never prompts)."""
    auth = ea.login(strategy="environment")
    if not auth.authenticated:
        raise RuntimeError("Login failed: check EARTHDATA_USERNAME and EARTHDATA_PASSWORD")
    return auth


@dataclass(frozen=True)
class EarthdataSource:
    """One Earthdata product, e.g. MCD19A2 v061 (MAIAC) or AERDB_L2_VIIRS_SNPP v2.1.

    `variables` are the layers the processing reads from each file; download takes whole files.
    """

    name: str
    short_name: str
    version: str
    suffix: str
    variables: tuple[str, ...] = ()

    def find(self, domain: Domain, day: date) -> list[ea.DataGranule]:
        """Granules covering the domain on the given day."""
        _login()
        return ea.search_data(
            short_name=self.short_name,
            version=self.version,
            bounding_box=tuple(domain.bbox.stac_bbox()),
            temporal=(day.isoformat(), day.isoformat()),
        )

    def file_name(self, item: ea.DataGranule) -> str:
        """File name of the granule's data file, known before download (taken from its URL)."""
        names = [posixpath.basename(urlparse(url).path) for url in item.data_links()]
        matches = [name for name in names if name.endswith(self.suffix)]
        if len(matches) != 1:
            raise ValueError(f"Expected one {self.suffix} file in granule links, got: {names}")
        return matches[0]

    def fetch(self, items: list[ea.DataGranule], out_dir: Path) -> list[Path]:
        """Download granules to out_dir."""
        _login()
        out_dir.mkdir(parents=True, exist_ok=True)
        return [Path(p) for p in ea.download(items, str(out_dir))]


MAIAC = EarthdataSource(
    "maiac",
    short_name="MCD19A2",
    version="061",
    suffix=".hdf",
    variables=("Optical_Depth_055", "AOD_QA", "AngstromExp_470-780"),
)
AERDB_SNPP = EarthdataSource(
    "aerdb_snpp", short_name="AERDB_L2_VIIRS_SNPP", version="2.1", suffix=".nc"
)
AERDB_NOAA20 = EarthdataSource(
    "aerdb_noaa20", short_name="AERDB_L2_VIIRS_NOAA20", version="2.1", suffix=".nc"
)
