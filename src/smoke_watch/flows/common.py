"""Helpers shared by the flows."""

import logging

from prefect.futures import PrefectFuture


def collect_downloads(
    downloads: dict[str, PrefectFuture[list[str]]], logger: logging.Logger | logging.LoggerAdapter
) -> tuple[dict[str, list[str]], list[str]]:
    """Wait for every download, log the outcome and return (keys per source, failed sources).

    A failed source is logged and skipped so the others still go through.
    """
    keys: dict[str, list[str]] = {}
    failed: list[str] = []
    for source, future in downloads.items():
        try:
            keys[source] = future.result()
        except Exception:
            logger.exception("Download failed: %s", source)
            failed.append(source)
            continue
        logger.info("%s: stored %d file(s)", source, len(keys[source]))
    return keys, failed
