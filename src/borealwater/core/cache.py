"""Where downloaded and intermediate arrays are kept between runs."""

from __future__ import annotations

import os
from pathlib import Path

ENV_VAR = "BOREALWATER_CACHE"


def cache_dir(*parts: str, create: bool = True) -> Path:
    """Cache folder, ``$BOREALWATER_CACHE`` or ``~/.cache/borealwater``, joined with ``parts``."""
    root = Path(os.environ.get(ENV_VAR) or Path.home() / ".cache" / "borealwater")
    path = root.joinpath(*parts)
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path
