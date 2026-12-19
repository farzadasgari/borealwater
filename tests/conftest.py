import os

import pytest


def pytest_collection_modifyitems(config, items):
    """Tests marked ``network`` read the public buckets; run them with BOREALWATER_NETWORK_TESTS=1."""
    if os.environ.get("BOREALWATER_NETWORK_TESTS") == "1":
        return
    skip = pytest.mark.skip(reason="network test (set BOREALWATER_NETWORK_TESTS=1)")
    for item in items:
        if "network" in item.keywords:
            item.add_marker(skip)
