"""One download task for every source, plus the registries of sources per pipeline.

The task stores the raw files of a source in object storage and returns their keys. A local
copy of every file is kept at data_dir / key, so the local layout mirrors the bucket.
"""

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from prefect import get_run_logger, task

from smoke_watch.config import get_settings
from smoke_watch.domain import Domain
from smoke_watch.sources import Source, cams, earthdata, ecmwf, firms
from smoke_watch.storage import objectstore, paths


@dataclass(frozen=True)
class DownloadRequest:
    """What every download task gets.

    `day` is the observation day in the daily pipeline and the run date in the forecast.
    """

    domain: Domain
    day: date


def local_path(key: str) -> Path:
    """Local copy of an object: its key under data_dir."""
    return get_settings().data_dir / key


def _store_found[T](prefix: str, found: list[T], source: Source[T]) -> list[str]:
    """Store the files a search found; download only those the bucket does not have yet."""
    items = {prefix + source.file_name(item): item for item in found}
    missing = [item for key, item in items.items() if not objectstore.exists(key)]
    if missing:
        for path in source.fetch(missing, local_path(prefix)):
            objectstore.upload_file(path, prefix + path.name)
    return list(items)


@task(retries=3, retry_delay_seconds=300, task_run_name="download-{source.name}")
def download(source: Source[Any], req: DownloadRequest) -> list[str]:
    """Store the raw files `source` has for this day; return their object keys."""
    prefix = paths.raw_prefix(req.domain.name, source.name, req.day)
    found = source.find(req.domain, req.day)
    if not found:
        get_run_logger().warning("%s: nothing found for %s", source.name, req.day)
    return _store_found(prefix, found, source)


def _registry(*sources: Source[Any]) -> dict[str, Source[Any]]:
    return {source.name: source for source in sources}


# To add once implemented: nilu.NILU_PM25 and s5p.S5P_CO (give S5P the "cdse" tag through
# download.with_options to limit concurrent CDSE requests).
DAILY_SOURCES = _registry(
    earthdata.MAIAC, earthdata.AERDB_SNPP, earthdata.AERDB_NOAA20, firms.FIRMS_MODIS
)

FORECAST_SOURCES = _registry(cams.CAMS_FORECAST, ecmwf.IFS_WIND)


def select[V](registry: dict[str, V], names: list[str] | None) -> dict[str, V]:
    """Pick registry entries by source name; all of them when `names` is None.

    Unknown names raise ValueError before anything is downloaded.
    """
    if names is None:
        return dict(registry)
    unknown = sorted(set(names) - registry.keys())
    if unknown:
        known = ", ".join(registry)
        raise ValueError(f"Unknown source(s): {', '.join(unknown)}. Known sources: {known}")
    return {name: registry[name] for name in names}
