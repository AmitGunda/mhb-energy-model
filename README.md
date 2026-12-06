# MHB Energy Model – open-data building energy model of a 1976 university complex

A scripted OpenStudio/EnergyPlus model of the **MHB complex** (Mensa · Hörsaal · Bibliothek · Tiefgarage)
at FAU Erlangen-Nürnberg, Erwin-Rommel-Str. 60, Erlangen, built 1976, about 19,400 m² modelled floor area.

The question behind it: **can a calibrated energy model of an existing building be built from open data and
standard values alone?**

![Calibration progress](docs/calibration_progress.png)

## Status

| Part | Status |
|---|---|
| Geometry from Bavarian LoD2 CityGML | ✅ working, **known level error (see below)** |
| Windows, constructions, DIN/TS 18599-10 usage profiles | ✅ |
| HVAC: 3 air handling units + district heating loop, ideal loads for rooms | ✅ 0 unmet hours |
| Heating calibration (ASHRAE Guideline 14, monthly) | ✅ NMBE −3.8 %, CV(RMSE) 14.1 % (on the current geometry) |
| Cooling calibration | ❌ NMBE +7.6 %, CV(RMSE) 41.8 % |
| Sensitivity study, scenarios (heat pump + PV vs district heating) | ⏳ not started |

The project is **paused** and open for contributions. See [Known issues](#known-issues) and
[CONTRIBUTING.md](CONTRIBUTING.md).

## Pipeline

| Step | Script | Output |
|---|---|---|
| 1 | `scripts/01_geometry.py` | LoD2 roof polygons → 36 spaces, 10 thermal zones |
| 2 | `scripts/02_windows.py` | window-to-wall ratio 0.60 (lecture halls 0.10), sill 0.8 m |
| 3 | `scripts/03_constructions.py` | U-values from BAnz AT 04.12.2020 B2 (1969–78), glazing U 1.3 / g 0.40 |
| 4 | `scripts/04_loads.py` | people, lighting, equipment, setpoints, schedules from DIN/TS 18599-10:2025, semester calendar |
| 5 | `scripts/05_hvac.py` | weather, ground (C/F-factor), ideal loads, infiltration, output meters |
| 6 | `scripts/06_fix_volume.py` | explicit zone volumes (EnergyPlus mis-computes them for this geometry) |
| 7 | `scripts/07_ahu.py` | 3 AHUs (100 % outdoor air, heat recovery), district-heating plant, hot water load |

## Quick start

Requirements: Python 3.10+, OpenStudio SDK 3.11, EnergyPlus 25.2.

```bash
pip install -r requirements.txt
# download the weather files (not included) into weather/:
#   DEU_BY_Nurnberg.AP.107630_TMYx.2011-2025.epw / .ddy   from https://climate.onebuilding.org
python run_all.py                         # build model + simulate (~1 min)
python run_all.py --meter your_meter.csv  # + ASHRAE Guideline 14 check
```

If `pyenergyplus` is not found, set `ENERGYPLUS_DIR` to your EnergyPlus install folder
(e.g. `C:\EnergyPlusV25-2-0`). Results: `output/run/eplustbl.htm`.

**Meter data is not included.** It belongs to the building operator and was provided for a study project only.

## Known issues

1. **Storey levels are wrong (main open issue).** The model puts the ground floor at the lowest LoD2 terrain
   point (290.93 m a.s.l.). The floor plans give:
   - ground floor (OKF ±0.00) at **296.40 m a.s.l.**, i.e. +5.47 m above that terrain point
   - storey height **3.90 m** (2 × 13 risers × 15 cm, stair next to lecture hall H7)
   - basement about **4.87 m** below the ground floor (garage ramp −4.87 → −3.30)
   - lecture halls H7–H9 are voids from the basement up to the roof (“Luftraum Hörsaal” on the 1st floor plan)

   Consequence: roof heights are right, but every floor sits 4–5 m too low, about 3.5 m of extra volume sits
   below ground, and the basement is treated as fully buried. The heating calibration above was reached
   **on this geometry**, so other parameters compensate for the error (equifinality). Fix
   `H_UG`, `H_EG` and the z-reference in `01_geometry.py`, then recalibrate.
2. **Cooling:** the model cools every zone; in reality probably only some zones are cooled, and there is a
   winter base load (process cooling) that is not modelled.
3. **Basement conditioning:** all basements (~7,500 m²) are modelled as heated and cooled; only the library
   basement is confirmed.
4. **Window-to-wall ratio** is one global value, not measured per façade.
5. Remaining best-practice checks: set the AHU sizing supply temperature to 21 °C, switch internal gains off
   on the heating design day.

## Key assumptions

See [docs/assumptions.md](docs/assumptions.md). Calibration parameters are marked `*` in the scripts.

## Data sources and licences

- **Geometry:** `data/mhb_roofs.geojson`, derived from the 3D building model LoD2.
  Geobasisdaten: Bayerische Vermessungsverwaltung – www.geodaten.bayern.de (Daten verändert), Lizenz: CC BY 4.0.
- **Weather:** TMYx Nürnberg 2011–2025 (WMO 107630), climate.onebuilding.org – not redistributed here.
- **Standards (referenced, not included):** DIN/TS 18599-10:2025-10; BAnz AT 04.12.2020 B2;
  ASHRAE 90.1 Appendix A (C/F-factors); PNNL-18898 (infiltration); ASHRAE Guideline 14.
- **Code:** MIT licence, see [LICENSE](LICENSE).

## Author

Amit Gunda – MSc Clean Energy Processes, FAU Erlangen-Nürnberg. Study project, not an official FAU model.
