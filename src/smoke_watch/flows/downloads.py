"""Download tasks: one per source, all taking the same DownloadRequest.

Each task stores the raw files of its source in object storage and returns their keys. A local
copy of every file is kept at data_dir / key, so the local layout mirrors the bucket.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from prefect import Task, task

from smoke_watch.config import get_settings
from smoke_watch.domain import Domain
from smoke_watch.sources import cams, ecmwf, firms, modis, nilu, s5p, viirs
from smoke_watch.storage import objectstore, paths


@dataclass(frozen=True)
class DownloadRequest:
    """What every download task gets.

    `day` is the observation day in the daily pipeline and the run date in the forecast.
    """

    domain: Domain
    day: date


type DownloadTask = Task[[DownloadRequest], list[str]]


def local_path(key: str) -> Path:
    """Local copy of an object: its key under data_dir."""
    return get_settings().data_dir / key


def _raw_prefix(req: DownloadRequest, source: str) -> str:
    return paths.raw_prefix(req.domain.name, source, req.day)


def _store_one(key: str, fetch: Callable[[Path], object]) -> str:
    """Store one file under `key`; download it only if the bucket does not have it yet.

    `fetch` writes the file to the local path it is given.
    """
    if objectstore.exists(key):
        return key
    path = local_path(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    fetch(path)
    objectstore.upload_file(path, key)
    return key


def _store_all(prefix: str, files: Iterable[Path]) -> list[str]:
    """Upload files a source has already saved locally, each under prefix + file name.

    For sources whose file names are known only from a search (granules, products).
    TODO: once those sources exist, check the keys after the search and download only the
    missing files, like _store_one does.
    """
    keys = []
    for path in files:
        key = prefix + path.name
        objectstore.upload_file(path, key)
        keys.append(key)
    return keys


@task(retries=3, retry_delay_seconds=60)
def download_firms(req: DownloadRequest) -> list[str]:
    source = "MODIS_SP"
    key = _raw_prefix(req, "firms") + f"firms_{source}_{req.day:%Y%m%d}.csv"

    def fetch(path: Path) -> None:
        map_key = get_settings().firms_map_key.get_secret_value()
        text = firms.fetch_firms_csv(req.domain, req.day, map_key, source=source)
        path.write_text(text, encoding="utf-8")

    return [_store_one(key, fetch)]


@task(retries=3, retry_delay_seconds=300)
def download_maiac(req: DownloadRequest) -> list[str]:
    prefix = _raw_prefix(req, "maiac")
    granules = modis.search_maiac(req.domain, req.day, req.day)
    return _store_all(prefix, modis.download_granules(granules, local_path(prefix)))


@task(retries=3, retry_delay_seconds=300)
def download_aerdb(req: DownloadRequest) -> list[str]:
    prefix = _raw_prefix(req, "aerdb")
    granules = viirs.search_aerdb(req.domain, req.day, req.day)
    return _store_all(prefix, viirs.download_granules(granules, local_path(prefix)))


@task(retries=3, retry_delay_seconds=120, tags=["cdse"])  # tag: concurrency limit for CDSE
def download_s5p(req: DownloadRequest) -> list[str]:
    prefix = _raw_prefix(req, "s5p")
    product_ids = s5p.search_s5p(req.domain, req.day)
    return _store_all(prefix, s5p.download_s5p(product_ids, local_path(prefix)))


@task(retries=3, retry_delay_seconds=120)
def download_nilu(req: DownloadRequest) -> list[str]:
    key = _raw_prefix(req, "nilu") + f"nilu_pm25_{req.day:%Y%m%d}.parquet"
    return [_store_one(key, lambda path: nilu.fetch_observations(req.day).to_parquet(path))]


@task(retries=2, retry_delay_seconds=600)  # CDS queues requests, so retry rarely
def download_cams_forecast(req: DownloadRequest) -> list[str]:
    prefix = _raw_prefix(req, "cams")
    path = cams.fetch_cams_forecast(req.domain, req.day, local_path(prefix))
    return _store_all(prefix, [path])


@task(retries=3, retry_delay_seconds=120)
def download_ifs_wind(req: DownloadRequest) -> list[str]:
    prefix = _raw_prefix(req, "ecmwf")
    return _store_all(prefix, [ecmwf.fetch_ifs_wind(req.day, local_path(prefix))])


DAILY_DOWNLOADS: dict[str, DownloadTask] = {
    "firms": download_firms,
    "maiac": download_maiac,
    "aerdb": download_aerdb,
    "s5p": download_s5p,
    "nilu": download_nilu,
    # TODO: CAMS analysis or reanalysis (EAC4) for this day, if the smoke rule needs it
}

FORECAST_DOWNLOADS: dict[str, DownloadTask] = {
    "cams": download_cams_forecast,
    "ecmwf": download_ifs_wind,
}


def select(registry: dict[str, DownloadTask], names: list[str] | None) -> dict[str, DownloadTask]:
    """Pick download tasks by source name; all of them when `names` is None.

    Unknown names raise ValueError before anything is downloaded.
    """
    if names is None:
        return dict(registry)
    unknown = sorted(set(names) - registry.keys())
    if unknown:
        known = ", ".join(registry)
        raise ValueError(f"Unknown source(s): {', '.join(unknown)}. Known sources: {known}")
    return {name: registry[name] for name in names}
