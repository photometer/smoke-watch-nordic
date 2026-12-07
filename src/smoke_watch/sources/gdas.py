"""NOAA GDAS1 meteorology in ARL format (weekly global files), used as HYSPLIT input."""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil
from pathlib import Path

from smoke_watch.domain import Domain

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def week_of(day: date) -> int:
    """GDAS1 week file holding `day`: w1 = days 1-7, w2 = 8-14, ..., w5 = day 29 to month end."""
    return (day.day - 1) // 7 + 1


def gdas1_filename(day: date) -> str:
    """Name of the weekly file that holds `day`, e.g. gdas1.jul18.w3."""
    return f"gdas1.{MONTHS[day.month - 1]}{day.year % 100:02d}.w{week_of(day)}"


def gdas1_filenames(year: int, month: int) -> list[str]:
    """All weekly files of a month: w1 ... w4, plus w5 when the month has more than 28 days."""
    last_day = calendar.monthrange(year, month)[1]
    return [gdas1_filename(date(year, month, d)) for d in range(1, last_day + 1, 7)]


@dataclass(frozen=True)
class GdasSource:
    """Weekly GDAS1 files covering a day and the `hours_back` before it (back trajectories).

    TODO: fetch over HTTPS from the READY archive or the public AWS bucket
    noaa-oar-arl-hysplit-pds, checking the md5 listing. A weekly file is published the day
    after its week ends, so recent days are missing for up to 8 days.
    TODO: the files are global and weekly, but object keys are per domain and day, so a
    backfill would store each file several times; give GDAS a shared key first.
    """

    name: str
    hours_back: int = 72

    def find(self, domain: Domain, day: date) -> list[str]:
        """Names of the weekly files from `hours_back` before the day up to the day itself."""
        first = day - timedelta(days=ceil(self.hours_back / 24))
        days = [first + timedelta(days=i) for i in range((day - first).days + 1)]
        return list(dict.fromkeys(gdas1_filename(d) for d in days))

    def file_name(self, item: str) -> str:
        return item

    def fetch(self, items: list[str], out_dir: Path) -> list[Path]:
        raise NotImplementedError


GDAS1 = GdasSource("gdas")
