from __future__ import annotations
import logging
import re

log = logging.getLogger(__name__)

BUCKET = "https://sentinel-s1-l1c.s3.eu-central-1.amazonaws.com"
ORBIT_OFFSET = {"S1A": 73, "S1C": 172}
LOOKS = 4

ESTONIA_ORBITS = frozenset({7, 51, 58, 80, 87, 131, 153, 160})
ESTONIA_PASS_TIME = re.compile(r"_\d{8}T(04[1-5]\d|050\d|15[3-5]\d|16[01]\d)\d\d_")

_NAME = re.compile(r"(S1[A-D])_\w+?_\d{8}T\d{6}_\d{8}T\d{6}_(\d{6})_")
