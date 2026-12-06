# =====================================================================
# MHB – air-handling units (AHU) + hot water / distribution losses (v7 -> v8)
#   * 3 AHUs (Mensa, Hoersaal+Fablab, Bibliothek): 100 % outdoor air, sensible heat recovery,
#     hot-water heating coil on a district-heating plant loop, fixed supply air temperature
#   * Zone ideal loads keep covering the remaining room heating/cooling, WITHOUT outdoor air
#   * Hot water + distribution losses as a district-heating load without room heat gain
# =====================================================================
import openstudio
M = openstudio.model

OSM_IN  = "output/mhb_v7_hvac.osm"
OSM_OUT = "output/mhb_v8_ahu.osm"
DDY     = "weather/DEU_BY_Nurnberg.AP.107630_TMYx.2011-2025.ddy"

# ---- Assumptions (documented, calibration parameters marked *)
T_SUPPLY = 21.0      # AHU supply air temperature, °C *
HR_EFF   = 0.50      # sensible heat recovery effectiveness *
FAN_DP   = 800.0     # fan pressure rise, Pa (SFP ≈ 1.5 kW/(m3/s))
FAN_EFF  = 0.60      # fan total efficiency
DHW_KW   = 35.0      # hot water + circulation/distribution losses, continuous average kW *
                     #   (= metered summer average Jun–Aug 2022–25)
KITCHEN_EQ_FACTOR = 0.5   # share of DIN kitchen heat (300 W/m2) reaching the blended Mensa zones *
HEAT_SETPOINT     = 22.0  # room heating setpoint during operation, °C (DIN: 21) *
SETBACK_K         = 0.0   # night/weekend setback, K (DIN: 4) *
HALL_AHU_ALL_YEAR = True  # lecture-hall AHU runs on all weekdays, not only in lecture periods *
AHUS = {"AHU_Mensa":      ["Mensa_UG", "Mensa_EG", "Mensa_OG"],
        "AHU_Hoersaal":   ["Hoersaal_EG", "Hoersaal_UG", "Fablab_EG"],
        "AHU_Bibliothek": ["Bibliothek_UG", "Bibliothek_EG", "Bibliothek_OG"]}

m = M.Model.load(openstudio.toPath(OSM_IN)).get()
zones = {z.nameString(): z for z in m.getThermalZones()}
on = m.alwaysOnDiscreteSchedule()

def const(name, v):
    s = M.ScheduleConstant(m); s.setName(name); s.setValue(v); return s

# ---- 0. Design days from the .ddy (same zip as the EPW) – needed to autosize coils and plant
dm = openstudio.energyplus.ReverseTranslator().loadModel(openstudio.toPath(DDY)).get()
for d in dm.getDesignDays():
    n = d.nameString()
    if ("Htg 99.6%" in n and "Condns DB" in n) or ("Clg .4%" in n and "DB=>MWB" in n):
        d.clone(m); print("Design day:", n)
sc = m.getSimulationControl()
sc.setDoZoneSizingCalculation(True); sc.setDoSystemSizingCalculation(True)
sc.setDoPlantSizingCalculation(True); sc.setRunSimulationforSizingPeriods(False)

# ---- 1. District heating plant loop (hot water 70/50 °C, autosized)
loop = M.PlantLoop(m); loop.setName("DH_HotWaterLoop")
loop.sizingPlant().setLoopType("Heating")
loop.sizingPlant().setDesignLoopExitTemperature(70.0)
loop.sizingPlant().setLoopDesignTemperatureDifference(20.0)
pump = M.PumpConstantSpeed(m); pump.setName("DH_Pump"); pump.setRatedPumpHead(1.0)  # pump energy negligible
pump.addToNode(loop.supplyInletNode())
dh = M.DistrictHeatingWater(m); dh.setName("DistrictHeating_MHB")
loop.addSupplyBranchForComponent(dh)
M.SetpointManagerScheduled(m, const("DH_SupplyTemp", 70.0)).addToNode(loop.supplyOutletNode())

# zero-flow outdoor-air spec for the zone ideal loads (otherwise OpenStudio re-assigns the zone's DSOA
# and outdoor air would be counted twice: once by the AHU, once by the ideal loads)
no_oa = M.DesignSpecificationOutdoorAir(m); no_oa.setName("NoOutdoorAir_IdealLoads")
no_oa.setOutdoorAirMethod("Flow/Area"); no_oa.setOutdoorAirFlowperFloorArea(0.0)
no_oa.setOutdoorAirFlowperPerson(0.0)

# ---- 2. AHUs (air flows fixed = DIN outdoor-air flows; coils autosized)
print(f"{'AHU':<16}{'OA m3/h':>10}  zones")
for ahu, zlist in AHUS.items():
    flows = {}
    for zn in zlist:
        z = zones[zn]
        st = z.spaces()[0].spaceType().get()
        dsoa = st.designSpecificationOutdoorAir().get()
        flows[zn] = (dsoa.outdoorAirFlowperFloorArea() * z.floorArea(),
                     dsoa.outdoorAirFlowRateFractionSchedule().get())
    v = sum(f for f, _ in flows.values())                          # m3/s

    al = M.AirLoopHVAC(m); al.setName(ahu); al.setDesignSupplyAirFlowRate(v)
    al.sizingSystem().setTypeofLoadtoSizeOn("VentilationRequirement")
    ss = al.sizingSystem()
    ss.setAllOutdoorAirinCooling(True); ss.setAllOutdoorAirinHeating(True)
    ss.setDesignOutdoorAirFlowRate(v)
    ss.setCentralHeatingDesignSupplyAirTemperature(T_SUPPLY); ss.setPreheatDesignTemperature(T_SUPPLY)
    ctrl = M.ControllerOutdoorAir(m); ctrl.setName(ahu + "_OAController")
    ctrl.setMinimumOutdoorAirFlowRate(v); ctrl.setMaximumOutdoorAirFlowRate(v)
    ctrl.setEconomizerControlType("NoEconomizer")
    ctrl.setMinimumFractionofOutdoorAirSchedule(on)          # 100 % outdoor air
    ctrl.controllerMechanicalVentilation().setAvailabilitySchedule(m.alwaysOffDiscreteSchedule())  # flows set by terminals
    oas = M.AirLoopHVACOutdoorAirSystem(m, ctrl); oas.setName(ahu + "_OASystem")
    oas.addToNode(al.supplyOutletNode())
    coil = M.CoilHeatingWater(m, on); coil.setName(ahu + "_HeatingCoil")   # autosized in sizing run
    coil.addToNode(al.supplyOutletNode())
    loop.addDemandBranchForComponent(coil)
    fan = M.FanConstantVolume(m, on); fan.setName(ahu + "_Fan")
    fan.setPressureRise(FAN_DP); fan.setFanEfficiency(FAN_EFF); fan.setMotorEfficiency(0.9)
    fan.setMaximumFlowRate(v)
    fan.addToNode(al.supplyOutletNode())
    hx = M.HeatExchangerAirToAirSensibleAndLatent(m); hx.setName(ahu + "_HeatRecovery")
    hx.setNominalSupplyAirFlowRate(v)
    for f in ("SensibleEffectivenessat100HeatingAirFlow", "SensibleEffectivenessat100CoolingAirFlow"):
        getattr(hx, "set" + f)(HR_EFF)
    for f in ("LatentEffectivenessat100HeatingAirFlow", "LatentEffectivenessat100CoolingAirFlow"):
        getattr(hx, "set" + f)(0.0)
    hx.setEconomizerLockout(False)
    hx.addToNode(oas.outboardOANode().get())
    M.SetpointManagerScheduled(m, const(ahu + "_SupplyTemp", T_SUPPLY)).addToNode(al.supplyOutletNode())

    for zn, (f, sch) in flows.items():
        z = zones[zn]
        term = M.AirTerminalSingleDuctConstantVolumeNoReheat(m, sch)   # runs on the zone's OA schedule
        term.setName(zn + "_AHU_Terminal"); term.setMaximumAirFlowRate(f)
        al.addBranchForZone(z, term)
        z.sizingZone().setAccountforDedicatedOutdoorAirSystem(True)
        # AHU air first, ideal loads second: the ideal loads then covers what is left after the AHU air
        z.setCoolingPriority(term, 1); z.setHeatingPriority(term, 1)
        # ideal loads now only covers room loads: no outdoor air, no heat recovery
        for eq in z.equipment():
            if eq.to_ZoneHVACIdealLoadsAirSystem().is_initialized():
                il = eq.to_ZoneHVACIdealLoadsAirSystem().get()
                il.setDesignSpecificationOutdoorAirObject(no_oa); il.setHeatRecoveryType("None")
    print(f"{ahu:<16}{v*3600:10.0f}  {', '.join(zlist)}")

# plant loop flow, pump and coil water flows are autosized in the sizing run

# ---- 3. Hot water + distribution losses: district-heating load, no room heat gain
od = M.OtherEquipmentDefinition(m); od.setName("DHW_and_Losses_Def"); od.setDesignLevel(DHW_KW * 1000)
od.setFractionLost(1.0); od.setFractionLatent(0.0); od.setFractionRadiant(0.0)
oe = M.OtherEquipment(od); oe.setName("DHW_and_Losses"); oe.setSpace(zones["Mensa_UG"].spaces()[0])
oe.setFuelType("DistrictHeatingWater"); oe.setEndUseSubcategory("DHW_Losses"); oe.setSchedule(on)

# ---- 4. Operational calibration parameters
for ed in m.getElectricEquipmentDefinitions():
    if "Kueche" in ed.nameString():
        ed.setWattsperSpaceFloorArea(ed.wattsperSpaceFloorArea().get() * KITCHEN_EQ_FACTOR)
for z in m.getThermalZones():
    t = z.thermostatSetpointDualSetpoint()
    if not t.is_initialized():
        continue
    sch = t.get().heatingSetpointTemperatureSchedule().get().to_ScheduleRuleset().get()
    for d in [sch.defaultDaySchedule()] + [r.daySchedule() for r in sch.scheduleRules()]:
        tv = list(zip(d.times(), d.values())); d.clearValues()
        for tt, v in tv:                      # >19 °C = operating value, otherwise = setback value
            d.addValue(tt, HEAT_SETPOINT if v > 19 else HEAT_SETPOINT - SETBACK_K)
if HALL_AHU_ALL_YEAR:
    yd = m.getYearDescription()
    for r in m.getScheduleRulesetByName("Hoersaal_EG_OA").get().scheduleRules():
        r.setStartDate(yd.makeDate(1, 1)); r.setEndDate(yd.makeDate(12, 31))

# ---- 5. Extra outputs
om = M.OutputMeter(m); om.setName("Fans:Electricity"); om.setReportingFrequency("Monthly")
for var in ["Heating Coil Heating Energy", "Heat Exchanger Sensible Heating Energy"]:
    M.OutputVariable(var, m).setReportingFrequency("Monthly")

ft = openstudio.energyplus.ForwardTranslator(); ws = ft.translateModel(m)
print("Translation errors:", len(ft.errors()))
for e in list(ft.errors())[:5]:
    print("  ", e.logMessage())
m.save(openstudio.toPath(OSM_OUT), True)
print("Saved:", OSM_OUT)
