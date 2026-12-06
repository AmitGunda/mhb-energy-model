# Assumptions

`*` = calibration parameter (changed from the standard value to fit the monthly heating meter data).

## Geometry (`01_geometry.py`, `02_windows.py`)

| Item | Value | Source |
|---|---|---|
| Footprints, roof heights | 15 LoD2 roof polygons, building DEBY_LOD2_3166489 | Bavarian LoD2 CityGML |
| Height reference | lowest LoD2 terrain point, 290.93 m a.s.l. | LoD2 (**wrong, see README**) |
| Basement height | 3.5 m | assumption (**drawings: ~4.87 m**) |
| Ground floor height, Mensa/Bibliothek | 4.2 m (24 × 0.175 m) | site step count (**drawings: 3.90 m**) |
| Plant room | Mensa polygon 14 above 13.2 m, unconditioned, excluded from floor area | assumption |
| Window-to-wall ratio | 0.60; lecture hall polygon 7: 0.10; plant room: 0 | documented assumption, glazed façades |
| Sill height | 0.8 m | assumption |

## Envelope (`03_constructions.py`, `05_hvac.py`)

| Element | U-value, W/(m²K) | Source |
|---|---|---|
| External wall | 1.0 | BAnz AT 04.12.2020 B2, construction class 1969–78 |
| Roof (flat) | 0.6 | same |
| Window (whole) | 1.3, g = 0.40 *, VT 0.70 | assumption; g calibrated (0.60 → 0.40) |
| Basement walls | C-factor 6.47 W/(m²K) | ASHRAE 90.1 App. A |
| Ground floor slabs | F-factor 1.26 W/(m·K) | ASHRAE 90.1 App. A |
| Infiltration | 0.2016 cfm/ft² exterior wall, 25 % when HVAC on | PNNL-18898 |

## Usage (`04_loads.py`)

DIN/TS 18599-10:2025-10, Annex A profiles: office A.1, lecture hall A.9, canteen A.12, kitchen A.14,
reading room A.30, stacks A.32, circulation A.19, storage A.20. Lighting 2.5 W/m² per 100 lx.
Lecture periods from the FAU semester calendar; the canteen runs in breaks too.

## HVAC (`07_ahu.py`)

| Item | Value |
|---|---|
| AHUs | 3 (Mensa, Hörsaal + Fablab, Bibliothek), 100 % outdoor air, flow = DIN outdoor-air rate |
| Supply air temperature | 21 °C * |
| Heat recovery (sensible) | 0.50 * |
| Heating setpoint / setback | 22 °C * / 0 K * (DIN: 21 °C / 4 K) |
| Kitchen equipment heat to zones | × 0.5 * |
| Lecture-hall AHU | runs all weekdays, not only in lecture periods * |
| Hot water + distribution losses | 35 kW continuous * |
| Room heating/cooling | ideal loads, reported as district heating / district cooling |
| Cooling setpoint | 24 °C (30 °C outside operation) |
