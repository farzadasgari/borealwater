"""HTTP and GDAL settings for reading open data with no account.

All inputs (Sentinel-1 GRD, Sentinel-2 L2A COGs, Copernicus DEM, ESA WorldCover,
JRC Global Surface Water) are public files. Cloud-Optimised GeoTIFFs are read
with HTTP range requests, so only the tiles that cover a site are downloaded.
"""

from __future__ import annotations

import os
import ssl
import time
import urllib.request

#: GDAL options for fast, robust remote COG reads (set only if not already set).
GDAL_HTTP_OPTIONS: dict[str, str] = {
    "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
    "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tiff,.tif",
    "GDAL_HTTP_MERGE_CONSECUTIVE_RANGES": "YES",
    "GDAL_HTTP_MULTIPLEX": "YES",
    "GDAL_HTTP_MAX_RETRY": "3",
    "GDAL_HTTP_RETRY_DELAY": "2",
}


def configure_gdal() -> None:
    """Apply :data:`GDAL_HTTP_OPTIONS` to the environment without overriding user settings."""
    for key, value in GDAL_HTTP_OPTIONS.items():
        os.environ.setdefault(key, value)


def ssl_context() -> ssl.SSLContext:
    """TLS context that honours ``CURL_CA_BUNDLE`` or ``SSL_CERT_FILE`` (corporate proxies)."""
    ca = os.environ.get("CURL_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE")
    return ssl.create_default_context(cafile=ca) if ca else ssl.create_default_context()


def http_get(
    url: str, tries: int = 3, timeout: float = 90.0, backoff: float = 2.0
) -> bytes:
    """Download ``url`` and return its bytes, retrying with a growing pause on failure."""
    if tries < 1:
        raise ValueError("tries must be at least 1")
    ctx = ssl_context()
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, context=ctx, timeout=timeout) as response:
                return response.read()
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(backoff * (attempt + 1))
    raise AssertionError("unreachable")
