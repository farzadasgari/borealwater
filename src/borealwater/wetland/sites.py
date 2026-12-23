"""Ready-made Estonian peatland sites restored by LIFE Mires Estonia (2018-2021)."""

from __future__ import annotations

from .pipeline import WetlandSite

ESTONIA_SITES = (
    WetlandSite(
        "sirtsi",
        "Sirtsi bog",
        (26.809, 59.266),
        11.5,
        2778,
        122,
        "2018–2021",
        "2019-07",
        {
            "en": "Raised bog in Lääne-Viru and Ida-Viru counties. LIFE Mires Estonia closed 122 km of drainage ditches "
            "here between 2018 and 2021, including the former Palasi peat-cutting field.",
            "et": "Kõrgraba Lääne- ja Ida-Virumaal. LIFE Mires Estonia sulges siin aastatel 2018–2021 122 km "
            "kuivenduskraave, sealhulgas endisel Palasi turbaväljal.",
        },
    ),
    WetlandSite(
        "ohepalu",
        "Ohepalu bog",
        (25.92, 59.35),
        11.5,
        1120,
        28,
        "2018–2021",
        "2019-07",
        {
            "en": "Bog and lake landscape in Lääne-Viru County. 28 km of ditches were closed with 200 dams between 2018 and 2021.",
            "et": "Raba- ja järvemaastik Lääne-Virumaal. Aastatel 2018–2021 suleti 200 paisuga 28 km kraave.",
        },
    ),
)
