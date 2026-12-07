from datetime import date

from smoke_watch.sources.firms import firms_url


def test_firms_url_uses_forward_slashes() -> None:
    url = firms_url("KEY", "MODIS_SP", "2.0,54.0,32.0,72.0", 1, date(2018, 7, 21))
    assert url == (
        "https://firms.modaps.eosdis.nasa.gov/api/area/csv/KEY/MODIS_SP/2.0,54.0,32.0,72.0/1/2018-07-21"
    )
