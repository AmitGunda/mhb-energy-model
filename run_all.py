"""
Runs the full MHB pipeline: geometry -> windows -> constructions -> loads -> HVAC -> AHU,
then EnergyPlus, then (optionally) the ASHRAE Guideline 14 check against monthly meter data.

    python run_all.py                       # build model + simulate
    python run_all.py --meter path/to.csv   # + NMBE / CV(RMSE) against monthly meter data

Meter CSV format (not included in this repository): semicolon-separated, decimal comma,
one row per month in chronological order, columns: month; heat kWh; cooling kWh; ...
"""
import argparse, os, pathlib, shutil, sqlite3, subprocess, sys
import numpy as np

STEPS = ["01_geometry.py", "02_windows.py", "03_constructions.py", "04_loads.py",
         "05_hvac.py", "06_fix_volume.py", "07_ahu.py"]
EPW = "weather/DEU_BY_Nurnberg.AP.107630_TMYx.2011-2025.epw"
OSM = "output/mhb_v8_ahu.osm"

def build():
    pathlib.Path("output").mkdir(exist_ok=True)
    for s in STEPS:
        print(f"--- {s}")
        r = subprocess.run([sys.executable, f"scripts/{s}"], capture_output=True, text=True)
        out = [l for l in r.stdout.splitlines() if l.strip()]
        print("\n".join(out[-3:]))
        if r.returncode:
            sys.exit(f"{s} failed:\n{r.stderr[-2000:]}")

def simulate():
    import openstudio
    m = openstudio.model.Model.load(openstudio.toPath(OSM)).get()
    ws = openstudio.energyplus.ForwardTranslator().translateModel(m)
    ws.save(openstudio.toPath("output/mhb_v8_ahu.idf"), True)
    args = ["-w", EPW, "-d", "output/run", "output/mhb_v8_ahu.idf"]
    ep_dir = os.environ.get("ENERGYPLUS_DIR")          # e.g. C:\EnergyPlusV25-2-0
    if ep_dir:
        sys.path.insert(0, ep_dir)
    try:
        from pyenergyplus.api import EnergyPlusAPI
        api = EnergyPlusAPI(); st = api.state_manager.new_state()
        api.runtime.set_console_output_status(st, False)
        rc = api.runtime.run_energyplus(st, args)
    except ImportError:
        exe = shutil.which("energyplus") or (os.path.join(ep_dir, "energyplus") if ep_dir else None)
        if not exe:
            sys.exit("EnergyPlus not found: set ENERGYPLUS_DIR to your EnergyPlus install folder")
        rc = subprocess.run([exe] + args).returncode
    print("--- EnergyPlus exit code", rc, "| report: output/run/eplustbl.htm")
    if rc:
        sys.exit("EnergyPlus failed, see output/run/eplusout.err")

def monthly(name):
    db = sqlite3.connect("output/run/eplusout.sql")
    q = """SELECT t.Month, SUM(r.Value) FROM ReportData r
           JOIN ReportDataDictionary d ON r.ReportDataDictionaryIndex = d.ReportDataDictionaryIndex
           JOIN Time t ON r.TimeIndex = t.TimeIndex
           JOIN EnvironmentPeriods e ON t.EnvironmentPeriodIndex = e.EnvironmentPeriodIndex
           WHERE e.EnvironmentType = 3 AND d.Name = ? GROUP BY t.Month"""
    v = np.zeros(12)
    for mo, val in db.execute(q, (name,)):
        v[mo - 1] = val / 3.6e9          # J -> MWh
    return v

def gl14(meas, sim):
    n = len(meas)
    nmbe = (meas - sim).sum() / ((n - 1) * meas.mean()) * 100
    cv = np.sqrt(((meas - sim) ** 2).sum() / (n - 1)) / meas.mean() * 100
    return nmbe, cv

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--meter"); ap.add_argument("--skip-build", action="store_true")
    a = ap.parse_args()
    if not a.skip_build:
        build()
    simulate()
    H, C = monthly("DistrictHeatingWater:Facility"), monthly("DistrictCooling:Facility")
    print(f"Heating {H.sum():,.0f} MWh/a | Cooling {C.sum():,.0f} MWh/a")
    if a.meter:
        import pandas as pd
        d = pd.read_csv(a.meter, sep=";", decimal=",", encoding="utf-8-sig")
        mo = np.arange(len(d)) % 12
        MH = d.iloc[:, 1].groupby(mo).mean().values / 1000   # average year, MWh
        MC = d.iloc[:, 2].groupby(mo).mean().values / 1000
        for lbl, M_, S_ in [("Heating", MH, H), ("Cooling", MC, C)]:
            nmbe, cv = gl14(M_, S_)
            ok = abs(nmbe) <= 5 and cv <= 15
            print(f"{lbl}: NMBE {nmbe:+.1f} %  CV(RMSE) {cv:.1f} %  -> "
                  f"{'meets' if ok else 'fails'} ASHRAE Guideline 14 (monthly: |NMBE| <= 5 %, CV <= 15 %)")
