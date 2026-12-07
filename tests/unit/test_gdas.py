from datetime import date

from smoke_watch.domain import BBox, Domain
from smoke_watch.sources.gdas import GdasSource, gdas1_filenames

DOMAIN = Domain("test", BBox(2.0, 54.0, 32.0, 72.0), "EPSG:3035", 5000, "regions")


def test_gdas1_filenames_for_april_2019() -> None:
    assert gdas1_filenames(2019, 4) == [f"gdas1.apr19.w{w}" for w in range(1, 6)]


def test_gdas1_filenames_february_without_w5() -> None:
    assert gdas1_filenames(2019, 2) == [f"gdas1.feb19.w{w}" for w in range(1, 5)]


def test_find_stays_in_one_week() -> None:
    assert GdasSource("gdas", hours_back=72).find(DOMAIN, date(2018, 7, 21)) == ["gdas1.jul18.w3"]


def test_find_crosses_month_boundary() -> None:
    files = GdasSource("gdas", hours_back=72).find(DOMAIN, date(2018, 7, 2))
    assert files == ["gdas1.jun18.w5", "gdas1.jul18.w1"]
