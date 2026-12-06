# =====================================================================
# MHB – weather, ground contact, ideal-loads HVAC, outputs (v6 -> v7)
# =====================================================================
import os, math
import openstudio
M = openstudio.model

OSM_IN  = "output/mhb_v6_loads.osm"
OSM_OUT = "output/mhb_v7_hvac.osm"
EPW     = "weather/DEU_BY_Nurnberg.AP.107630_TMYx.2011-2025.epw"

# ---- Assumptions (documented)
HR_EFF = 0.50          # sensible heat recovery effectiveness, all AHUs – ASSUMPTION (calibration parameter)
# Ground contact: ASHRAE 90.1 App. A – uninsulated below-grade wall C-1.140, unheated slab F-0.730 (IP)
C_FACTOR = 1.140 * 5.678     # = 6.47 W/(m2·K)
F_FACTOR = 0.730 * 1.7307    # = 1.26 W/(m·K)
H_UG = 3.5                   # basement wall height below grade (same as geometry)

m = M.Model.load(openstudio.toPath(OSM_IN)).get()

# ---- 1. Weather file + site + ground temperatures (0.5 m, from EPW header)
if os.path.exists(EPW):
    epw = openstudio.EpwFile(openstudio.toPath(EPW))
    M.WeatherFile.setWeatherFile(m, epw)
    site = m.getSite()
    site.setName(epw.city()); site.setLatitude(epw.latitude()); site.setLongitude(epw.longitude())
    site.setTimeZone(epw.timeZone()); site.setElevation(epw.elevation())
    with open(EPW, encoding="latin-1") as f:
        gt_line = [next(f) for _ in range(4)][3].split(",")     # GROUND TEMPERATURES,n,depth,...
    gt = [float(x) for x in gt_line[6:18]]                     # first depth (0.5 m), Jan..Dec
    g = m.getSiteGroundTemperatureFCfactorMethod()
    months = ["January","February","March","April","May","June","July","August",
              "September","October","November","December"]
    for mo, t in zip(months, gt):
        getattr(g, f"set{mo}GroundTemperature")(t)
    print("Weather:", epw.city(), "| lat", epw.latitude(), "| ground temps 0.5 m:", gt)
else:
    print("!! EPW not found – download it first:", EPW)

# ---- 2. Ground contact surfaces -> C-factor walls / F-factor floors
def width(s):                     # horizontal length of a vertical wall
    v = s.vertices()
    return max(math.hypot(a.x()-b.x(), a.y()-b.y()) for a in v for b in v)

cwall = M.CFactorUndergroundWallConstruction(m, C_FACTOR, H_UG); cwall.setName("UGWall_C1.140")
n_w = n_f = 0
for sp in m.getSpaces():
    walls  = [s for s in sp.surfaces() if s.surfaceType() == "Wall" and s.outsideBoundaryCondition() == "Ground"]
    floors = [s for s in sp.surfaces() if s.surfaceType() == "Floor" and s.outsideBoundaryCondition() == "Ground"]
    for s in walls:
        s.setOutsideBoundaryCondition("GroundFCfactorMethod"); s.setConstruction(cwall); n_w += 1
    if floors:
        # exposed perimeter = length of ground walls (basement) or outdoor walls (slab on grade)
        edge = walls if walls else [s for s in sp.surfaces()
                                    if s.surfaceType() == "Wall" and s.outsideBoundaryCondition() == "Outdoors"]
        perim = sum(width(s) for s in edge)
        for fl in floors:
            ff = M.FFactorGroundFloorConstruction(m, F_FACTOR, fl.grossArea(), max(perim, 0.0))
            ff.setName(f"Floor_F0.73_{sp.nameString()}")
            fl.setOutsideBoundaryCondition("GroundFCfactorMethod"); fl.setConstruction(ff); n_f += 1
print(f"Ground contact: {n_w} C-factor walls, {n_f} F-factor floors")

# ---- 3. Ideal loads (= district heating / district cooling) per conditioned zone
n = 0
for z in m.getThermalZones():
    if not z.thermostatSetpointDualSetpoint().is_initialized():
        continue                                             # Mensa_Technik: unconditioned
    il = M.ZoneHVACIdealLoadsAirSystem(m); il.setName(z.nameString() + "_IdealLoads")
    il.addToThermalZone(z)
    st = z.spaces()[0].spaceType().get()
    il.setDesignSpecificationOutdoorAirObject(st.designSpecificationOutdoorAir().get())
    il.setHeatRecoveryType("Sensible"); il.setSensibleHeatRecoveryEffectiveness(HR_EFF)
    il.setOutdoorAirEconomizerType("NoEconomizer")
    il.setDehumidificationControlType("None"); il.setHumidificationControlType("None")
    n += 1
print("Ideal loads systems:", n)

# ---- 4. Simulation control: no sizing needed (ideal loads unlimited), full year
sc = m.getSimulationControl()
sc.setDoZoneSizingCalculation(False); sc.setDoSystemSizingCalculation(False)
sc.setDoPlantSizingCalculation(False); sc.setRunSimulationforSizingPeriods(False)
sc.setRunSimulationforWeatherFileRunPeriods(True)
m.getTimestep().setNumberOfTimestepsPerHour(4)
rp = m.getRunPeriod(); rp.setBeginMonth(1); rp.setBeginDayOfMonth(1); rp.setEndMonth(12); rp.setEndDayOfMonth(31)

# ---- 5. Outputs
for meter in ["DistrictHeatingWater:Facility", "DistrictCooling:Facility", "Electricity:Facility",
              "InteriorLights:Electricity", "InteriorEquipment:Electricity"]:
    for freq in ["Monthly", "Hourly"]:
        om = M.OutputMeter(m); om.setName(meter); om.setReportingFrequency(freq)
for var, freq in [("Zone Ideal Loads Zone Total Heating Energy", "Monthly"),
                  ("Zone Ideal Loads Zone Total Cooling Energy", "Monthly"),
                  ("Zone Ideal Loads Heat Recovery Sensible Heating Energy", "Monthly"),
                  ("Zone Ideal Loads Supply Air Total Heating Rate", "Hourly"),
                  ("Zone Mean Air Temperature", "Hourly"),
                  ("Site Outdoor Air Drybulb Temperature", "Hourly")]:
    ov = M.OutputVariable(var, m); ov.setReportingFrequency(freq)

# ---- 6. Check: translate to EnergyPlus and report errors
ft = openstudio.energyplus.ForwardTranslator()
ws = ft.translateModel(m)
errs = [e.logMessage() for e in ft.errors()]
print("Translation errors:", len(errs))
for e in errs[:5]:
    print("  ", e)
m.save(openstudio.toPath(OSM_OUT), True)
print("Saved:", OSM_OUT)
