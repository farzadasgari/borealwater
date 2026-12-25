# Methods

## Floods (Sentinel-1)

1. Calibrated VV sigma0 on a 40 m grid (4 x 4 multilook), 3 x 3 median filter.
2. Water where sigma0 < -18 dB.
3. Normal water: water in at least half of the summer reference scenes.
4. Flood water: water outside normal water, on the floodplain (at most 4 m above and 5 km from the
   nearest river or lake; Copernicus DEM GLO-30 and JRC Global Surface Water).
5. One scene per week: the one where normal water looks most open. Weeks where under 60 % looks
   open are dropped as ice or wind.

## Peatland rewetting (Sentinel-2)

NDMI = (B8A - B11) / (B8A + B11) on clear pixels (SCL classes 4-7). Site, 1 km buffer and reference
bogs (ESA WorldCover classes 90 and 100, at least 2 km away). The effect of restoration is the change
at the site minus the change at the reference bogs between a before and an after period (BACI).

## Lake chlorophyll-a (Sentinel-2)

NDCI = (B5 - B4) / (B5 + B4) on SCL water pixels; chlorophyll-a = 14.039 + 86.115 NDCI + 194.325 NDCI²
(Mishra and Mishra, 2012). Classes: low < 20, moderate 20-50, elevated >= 50 mg/m3.

## Limitations

Thresholds are experimental and not calibrated with field data in every region. NDMI is a proxy for
wetness, not a water-table measurement. Radar water detection is disturbed by wind, wet snow and ice.
