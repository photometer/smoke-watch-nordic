"""Forecast pipeline: what smoke is expected over the next three days.

Runs only for recent forecast runs: ECMWF Open Data keeps just the last few days, so there is
no backfill here. Archive questions go to the observations pipeline (flows/daily.py).
"""

from datetime import date, timedelta

from prefect import flow, get_run_logger
from prefect.futures import PrefectFuture

from smoke_watch.config import get_settings, load_domain
from smoke_watch.dates import utc_today
from smoke_watch.flows.common import collect_downloads
from smoke_watch.flows.downloads import FORECAST_SOURCES, DownloadRequest, download, select

# How far back ECMWF Open Data still has runs. Check the current retention before relying on it.
OPEN_DATA_RETENTION_DAYS = 4


@flow
def forecast_pipeline(
    run_date: date | None = None, domain_name: str | None = None, sources: list[str] | None = None
) -> None:
    """Forecast for one run date (UTC). Leave `run_date` empty for today's run.

    `sources` limits the run to some of FORECAST_SOURCES; empty means all.
    """
    logger = get_run_logger()
    settings = get_settings()
    domain = load_domain(domain_name or settings.domain)
    today = utc_today()
    run_date = run_date or today
    if not today - timedelta(days=OPEN_DATA_RETENTION_DAYS) <= run_date <= today:
        raise ValueError(
            f"Forecast run {run_date} is outside the last {OPEN_DATA_RETENTION_DAYS} days; "
            "use the observations pipeline for archive dates"
        )
    selected = select(FORECAST_SOURCES, sources)
    logger.info("Forecast for %s, run %s: %s", domain.name, run_date, ", ".join(selected))

    # 1. Start all downloads at once. The request's day is the run date here.
    request = DownloadRequest(domain, run_date)
    downloads: dict[str, PrefectFuture[list[str]]] = {
        name: download.submit(source, request) for name, source in selected.items()
    }

    # 2. Collect results. A failed source is skipped; the run is marked failed at the end.
    raw_keys, failed = collect_downloads(downloads, logger)

    # 3. Regrid the forecast fields (AOD, PM2.5, wind at 850 hPa) to the domain grid -> COG.
    # 4. Expected smoke per region and day: zonal stats of the forecast AOD/PM2.5.
    # 5. Catalog: STAC items with the forecast run and lead time.
    # TODO: implement once the CAMS and ECMWF readers exist

    if failed:
        raise RuntimeError(f"Sources failed: {', '.join(failed)}")
