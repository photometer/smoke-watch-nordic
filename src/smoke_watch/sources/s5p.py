"""Sentinel-5P TROPOMI CO and aerosol index (L2, NetCDF4 swath) from Copernicus Data Space."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import requests

from smoke_watch.config import get_settings
from smoke_watch.domain import Domain


def _access_token() -> str:
    """CDSE access token from client credentials (SMOKE_CDSE_CLIENT_ID, SMOKE_CDSE_SECRET).

    Tokens expire within minutes, so get a fresh one for each download, never at import time.
    Send it as the header {"Authorization": f"Bearer {token}"}.
    """
    settings = get_settings()
    response = requests.post(
        settings.cdse_token_url,
        data={
            "grant_type": "client_credentials",
            "client_id": settings.cdse_client_id,
            "client_secret": settings.cdse_secret.get_secret_value(),
        },
        timeout=30,
    )
    response.raise_for_status()
    return str(response.json()["access_token"])


@dataclass(frozen=True)
class S5pSource:
    """One Sentinel-5P L2 product type, e.g. L2__CO____ or L2__AER_AI.

    TODO: search with the CDSE OData catalogue (filter by domain.bbox.wkt() and the day) and
    download each product with the token from _access_token().
    """

    name: str
    product_type: str

    def find(self, domain: Domain, day: date) -> list[dict[str, Any]]:
        """Products of this type intersecting the domain on the given day (OData entries)."""
        raise NotImplementedError

    def file_name(self, item: dict[str, Any]) -> str:
        return str(item["Name"])

    def fetch(self, items: list[dict[str, Any]], out_dir: Path) -> list[Path]:
        raise NotImplementedError


S5P_CO = S5pSource("s5p", product_type="L2__CO____")
