"""Data sources. Each source finds, names and downloads the raw files it has for one day."""

from datetime import date
from pathlib import Path
from typing import Protocol

from smoke_watch.domain import Domain


class Source[T](Protocol):
    """What the download task needs from a source.

    `T` is whatever the source uses to describe one file before it is downloaded: a granule,
    a product, a query.
    """

    @property
    def name(self) -> str:
        """Short source name used in object keys and logs."""
        ...

    def find(self, domain: Domain, day: date) -> list[T]:
        """The files this source has for the domain on the given day."""
        ...

    def file_name(self, item: T) -> str:
        """Name the file of `item` will have once downloaded; used to build its object key."""
        ...

    def fetch(self, items: list[T], out_dir: Path) -> list[Path]:
        """Download `items` to out_dir and return their paths, named as file_name says."""
        ...
