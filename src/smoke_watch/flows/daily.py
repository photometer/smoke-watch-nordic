"""Daily pipeline: download sources, validate, regrid, summarise per region, catalog."""

from datetime import date

from prefect import flow, get_run_logger
from prefect.futures import PrefectFuture

from smoke_watch.config import get_settings, load_domain
from smoke_watch.dates import resolve_day
from smoke_watch.flows.common import collect_downloads
from smoke_watch.flows.downloads import DAILY_SOURCES, DownloadRequest, download, select

# from smoke_watch.catalog import stac_items
# from smoke_watch.processing import cog, grid, smoke_rule, validate, zonal
# from smoke_watch.sources import boundaries, hysplit
# from smoke_watch.storage import objectstore, paths


@flow
def daily_pipeline(
    day: date | None = None, domain_name: str | None = None, sources: list[str] | None = None
) -> None:
    """Observations for one UTC day: was there smoke over each region?

    Leave `day` empty for yesterday (the daily schedule) or set any archive date (manual runs,
    backfill). Every source here must therefore have an archive; forecast sources live in
    flows/forecast.py. `sources` limits the run to some of DAILY_SOURCES; empty means all.
    """
    logger = get_run_logger()
    settings = get_settings()
    domain = load_domain(domain_name or settings.domain)
    day = resolve_day(day)
    selected = select(DAILY_SOURCES, sources)
    logger.info("Running %s for %s: %s", domain.name, day, ", ".join(selected))

    # 1. Start all downloads at once; they run concurrently on the flow's thread pool.
    #    Each task stores its raw files in object storage and returns their keys.
    request = DownloadRequest(domain, day)
    downloads: dict[str, PrefectFuture[list[str]]] = {
        name: download.submit(source, request) for name, source in selected.items()
    }

    # 2. Collect results. A failed source is skipped so the others still go through;
    #    the run is marked failed at the end.
    raw_keys, failed = collect_downloads(downloads, logger)

    # 3. Validate. Bad inputs go to quarantine instead of breaking the steps below.
    # fields: dict[str, xr.DataArray] = {}
    # for product, (source, variable) in PRODUCTS.items():  # e.g. "aod": ("maiac", ...)
    #     if source not in raw_keys:
    #         continue
    #     da = open_field(raw_keys[source], variable)  # TODO: readers for HDF4, NetCDF4, GRIB2
    #     try:
    #         validate.check_missing_fraction(da, max_missing=0.9)
    #         validate.check_value_range(da, *VALID_RANGES[product])
    #     except validate.ValidationError as err:
    #         logger.warning("%s rejected: %s", product, err)
    #         # TODO: move raw files to paths.quarantine_prefix(domain.name, source, day)
    #         continue
    #     fields[product] = da

    # 4. Regrid every field to the shared domain grid and store it as a COG.
    # bounds = grid.target_bounds(domain)
    # for product, da in fields.items():
    #     fields[product] = regrid(da, domain.crs, bounds, domain.resolution_m)  # TODO: helper
    #     key = paths.processed_key(domain.name, product, day)
    #     cog.write_cog(fields[product], settings.data_dir / key)
    #     objectstore.upload_file(settings.data_dir / key, key)

    # 5. Statistics per region (mean, p90, valid fraction) -> database.
    # region_key = paths.reference_key("boundaries", domain.region_key)
    # regions_path = settings.data_dir / region_key
    # objectstore.download_file(region_key, regions_path)
    # regions = boundaries.load_regions(regions_path)
    # region_stats = {product: zonal.zonal_stats(da, regions) for product, da in fields.items()}
    # TODO: save region_stats to PostGIS (storage.db)

    # 6. Upwind fires: back trajectories from each region (HYSPLIT on archived GDAS winds,
    #    available for 2018 too), then fires near the trajectory points.
    # GDAS winds come from raw_keys once gdas.GDAS1 can fetch and is in DAILY_SOURCES.
    # TODO: per region: hysplit.write_control(...), run_hysplit(...), parse_tdump(...),
    #       then count FIRMS detections within a buffer around the trajectory points

    # 7. Smoke rule per region: combine the evidence into a smoke-day flag.
    # thresholds = smoke_rule.Thresholds(
    #     aod_p90=..., co_anomaly=..., upwind_fire_count=..., pm25_max=...
    # )
    # for region in regions.itertuples():
    #     evidence = smoke_rule.Evidence(
    #         aod_p90=..., co_anomaly=..., upwind_fire_count=..., pm25_max=...
    #     )  # None for every signal whose source failed
    #     flag = smoke_rule.is_smoke_day(evidence, thresholds)
    # TODO: save flags to PostGIS

    # 8. Catalog: one STAC item per processed product.
    # for product in fields:
    #     key = paths.processed_key(domain.name, product, day)
    #     item = stac_items.build_item(product, day, domain, f"s3://{settings.s3_bucket}/{key}")
    #     # TODO: insert item into pgSTAC

    if failed:
        raise RuntimeError(f"Sources failed: {', '.join(failed)}")


if __name__ == "__main__":
    daily_pipeline.serve(name="daily-dev", cron="0 6 * * *")
