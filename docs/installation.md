# Installation

borealwater needs Python 3.10 or newer.

```bash
pip install borealwater
```

For development, clone the repository and install it in editable mode with all extras:

```bash
git clone https://github.com/farzadasgari/borealwater.git
cd borealwater
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

The wheels of `rasterio` include GDAL, so no system GDAL install is needed on Linux, macOS or Windows.
