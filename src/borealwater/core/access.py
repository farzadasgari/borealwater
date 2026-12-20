from __future__ import annotations

import os
import ssl

#: GDAL options for fast, robust remote COG reads.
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
