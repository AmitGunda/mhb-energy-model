# =====================================================================
# MHB – loads, schedules, outdoor air, infiltration, thermostats (v5 -> v6)
# Source of usage profiles: DIN/TS 18599-10:2025-10, Anhang A
# v2: real FAU lecture periods 2025 + Studierendenwerk opening hours (Mensa, Cafeteria)
# =====================================================================
import openstudio
M = openstudio.model

OSM_IN  = "output/mhb_v5_constructions.osm"
OSM_OUT = "output/mhb_v6_loads.osm"

# ---- 1. Usage profiles (DIN/TS 18599-10:2025-10, "mittel" column)
# use   = daily usage time (h)        op   = RLT/heating operating time (h)
# days  = weekdays | monsat | semester
# m2pp  = m2 per person               wpp  = W per person
# p_flh / e_flh = full-load hours per day (people / Arbeitshilfen)
# equip = Arbeitshilfen W/m2          lux  = maintained illuminance
# ca    = relative absence (lighting) oa   = min. outdoor air m3/(h·m2)
P = {
 "Buero":    dict(tab="A.1",  days="weekdays", use=(7,18),  op=(5,18),  m2pp=14,  wpp=70,
                  p_flh=6, equip=6.5, e_flh=6, lux=500, ca=0.30, oa=4),
 "Hoersaal": dict(tab="A.9",  days="semester", use=(8,18),  op=(6,18),  m2pp=1.0, wpp=70,
                  p_flh=6, equip=0.1, e_flh=6, lux=500, ca=0.25, oa=30),
 # Speisesaal: DIN A.12 values; hours = Südmensa serving time Mo–Fr 11:15–14:15 (Studierendenwerk)
 "Kantine":  dict(tab="A.12", days="weekdays", use=(11,15), op=(9,15),  m2pp=1.2, wpp=70,
                  p_flh=3, equip=0.6, e_flh=4, lux=200, ca=0.0,  oa=18, brk=0.9),
 # Cafeteria Südmensa: DIN A.12 values; hours Mo–Do 7:30–18:00, Sa 8:30–15:00 (Studierendenwerk)
 "Cafeteria":dict(tab="A.12", days="monsat",   use=(7,18),  op=(6,18),  m2pp=1.2, wpp=70,
                  p_flh=3, equip=0.6, e_flh=5, lux=200, ca=0.0,  oa=18, brk=0.9),
 # Kitchen: DIN usage 10–23 h, 300 d (restaurant-type). Mensa production 07–15 Mo–Fr – ASSUMPTION
 "Kueche":   dict(tab="A.14", days="weekdays", use=(7,15),  op=(6,15),  m2pp=10,  wpp=80,
                  p_flh=7, equip=300, e_flh=6, lux=500, ca=0.0,  oa=90, brk=0.9),
 "Lesesaal": dict(tab="A.30", days="monsat",   use=(8,20),  op=(6,20),  m2pp=2.5, wpp=70,
                  p_flh=6, equip=0,   e_flh=0, lux=500, ca=0.0,  oa=8),
 "Magazin":  dict(tab="A.32", days="monsat",   use=(8,20),  op=(6,20),  m2pp=None,wpp=70,
                  p_flh=0, equip=0,   e_flh=0, lux=100, ca=0.9,  oa=3),
 # Verkehrsfläche / Lager: DIN gives no times – building hours 07–20 assumed
 "Verkehr":  dict(tab="A.19", days="weekdays", use=(7,20),  op=(6,20),  m2pp=None,wpp=70,
                  p_flh=0, equip=0,   e_flh=0, lux=100, ca=0.8,  oa=0),
 "Lager":    dict(tab="A.20", days="weekdays", use=(7,20),  op=(6,20),  m2pp=None,wpp=70,
                  p_flh=0, equip=0,   e_flh=0, lux=100, ca=0.98, oa=0.15),
}
T_HEAT, SETBACK, T_COOL, T_COOL_OFF = 21, 4, 24, 30   # DIN: 21 / ΔθNA 4 K / 24 °C
LPD_PER_100LX = 2.5   # W/m2 per 100 lx, existing fluorescent lighting – ASSUMPTION
# FAU lecture periods in the model year 2025 (fau.de Semestertermine):
# WS 24/25 until 7 Feb 2025 (break until 6 Jan), SS 25: 23 Apr – 25 Jul, WS 25/26 from 13 Oct (break from 19 Dec)
SEMESTER = [((1, 7), (2, 7)), ((4, 23), (7, 25)), ((10, 13), (12, 18))]
# Activity outside lecture periods (Mensa, Cafeteria, kitchen): 0.9 x semester level.
# Evidence: metered water use in break months (Mar, Aug, Sep) = 0.92 x lecture months, softened water 0.99 x
# Hoersaal: no lectures outside lecture periods (factor 0).

# ---- 2. Zone mixes: area share of each profile per zone
#      Estimated from CAFM floor plans (2011 state) and 1976 Raumplan – ASSUMPTION
MIX = {
 "Mensa_UG":      {"Kueche": 0.15, "Lager": 0.70, "Verkehr": 0.15},           # main kitchen, stores, plant
 "Mensa_EG":      {"Cafeteria": 0.20, "Verkehr": 0.50, "Lager": 0.20, "Buero": 0.10},  # cafeteria, foyer
 "Mensa_OG":      {"Kantine": 0.42, "Kueche": 0.20, "Verkehr": 0.25, "Lager": 0.13}, # Speisesaal, Ausgabe, Spüle
 "Hoersaal_EG":   {"Hoersaal": 0.27, "Verkehr": 0.63, "Buero": 0.10},         # H7–H10 (967 m2), foyer
 "Hoersaal_UG":   {"Buero": 0.35, "Lager": 0.45, "Verkehr": 0.20},            # offices, seminar, technical
 "Fablab_EG":     {"Buero": 1.00},                                            # workshop, office profile as proxy
 "Bibliothek_UG": {"Magazin": 0.80, "Lager": 0.20},
 "Bibliothek_EG": {"Lesesaal": 0.60, "Magazin": 0.20, "Buero": 0.10, "Verkehr": 0.10},
 "Bibliothek_OG": {"Lesesaal": 0.60, "Magazin": 0.20, "Buero": 0.10, "Verkehr": 0.10},
}
DRIVER = {"Mensa_UG": "Kueche", "Mensa_EG": "Cafeteria", "Mensa_OG": "Kueche",
          "Hoersaal_EG": "Hoersaal", "Hoersaal_UG": "Buero", "Fablab_EG": "Buero",
          "Bibliothek_UG": "Lesesaal", "Bibliothek_EG": "Lesesaal", "Bibliothek_OG": "Lesesaal"}

# ---- 3. Infiltration: PNNL-18898 (Gowri et al. 2009): 0.2016 cfm/ft2 exterior wall area at 4 Pa,
#      100 % when HVAC off, 25 % when on
INF_M3S_M2 = 0.2016 * 0.00508   # = 0.00102 m3/(s·m2)

m = M.Model.load(openstudio.toPath(OSM_IN)).get()
yd = m.getYearDescription(); yd.setCalendarYear(2025)   # fixes weekday pattern; TMY weather has no year

def ruleset(name, during, outside, hours, days, by_semester=True, brk=None):
    """Weekday (or Mon–Sat) profile. days='semester': only in lecture periods.
    brk = factor applied outside lecture periods (profile runs all year)."""
    s = M.ScheduleRuleset(m, outside); s.setName(name)
    if brk is not None and brk < 1:       # whole-year rule at reduced level, semester rules override it
        _rule(s, name + "_break", during * brk, outside, hours, days, ((1, 1), (12, 31)))
        for i, per in enumerate(SEMESTER):
            r = _rule(s, name + "_sem", during, outside, hours, days, per)
            s.setScheduleRuleIndex(r, i)    # index 0 = highest priority
        return s
    periods = SEMESTER if (days == "semester" and by_semester) else [((1, 1), (12, 31))]
    for per in periods:
        _rule(s, name + "_rule", during, outside, hours, days, per)
    return s

def _rule(s, name, during, outside, hours, days, per):
    (sm, sd), (em, ed) = per
    r = M.ScheduleRule(s); r.setName(name)
    for d in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday"):
        getattr(r, "setApply" + d)(True)
    if days == "monsat":
        r.setApplySaturday(True)
    r.setStartDate(yd.makeDate(sm, sd)); r.setEndDate(yd.makeDate(em, ed))
    day = r.daySchedule()
    day.addValue(openstudio.Time(0, hours[0], 0, 0), outside)
    day.addValue(openstudio.Time(0, hours[1], 0, 0), during)
    day.addValue(openstudio.Time(0, 24, 0, 0), outside)
    return r

def const(name, v):
    s = M.ScheduleConstant(m); s.setName(name); s.setValue(v); return s

zones = {z.nameString(): z for z in m.getThermalZones()}
print(f"{'Zone':<15}{'people':>8}{'W/m2 pers':>10}{'light':>7}{'equip':>7}{'OA m3/hm2':>10}  driver")
for zn, mix in MIX.items():
    z = zones[zn]
    st = M.SpaceType(m); st.setName("ST_" + zn)
    for sp in z.spaces():
        sp.setSpaceType(st)
    oa = 0.0; pk_pers = 0.0; lpd_tot = 0.0; eq_tot = 0.0
    for pn, share in mix.items():
        p = P[pn]; tag = f"{zn}_{pn}"
        hrs = p["use"][1] - p["use"][0]
        if p["m2pp"]:
            pd = M.PeopleDefinition(m); pd.setName(tag + "_PeopleDef")
            pd.setPeopleperSpaceFloorArea(share / p["m2pp"])
            pd.setSensibleHeatFraction(1.0)              # DIN gives sensible gains per person
            pe = M.People(pd); pe.setSpaceType(st); pe.setName(tag + "_People")
            pe.setNumberofPeopleSchedule(ruleset(tag + "_Occ", p["p_flh"] / hrs, 0.0, p["use"], p["days"], brk=p.get("brk")))
            pe.setActivityLevelSchedule(const(tag + "_Act", p["wpp"]))
            pk_pers += share / p["m2pp"]
        lpd = share * p["lux"] / 100 * LPD_PER_100LX
        ld = M.LightsDefinition(m); ld.setName(tag + "_LightsDef"); ld.setWattsperSpaceFloorArea(lpd)
        li = M.Lights(ld); li.setSpaceType(st); li.setName(tag + "_Lights")
        li.setSchedule(ruleset(tag + "_Light", 1 - p["ca"], 0.0, p["use"], p["days"], brk=p.get("brk")))
        lpd_tot += lpd
        if p["equip"] > 0:
            ed = M.ElectricEquipmentDefinition(m); ed.setName(tag + "_EquipDef")
            ed.setWattsperSpaceFloorArea(share * p["equip"])
            eq = M.ElectricEquipment(ed); eq.setSpaceType(st); eq.setName(tag + "_Equip")
            eq.setSchedule(ruleset(tag + "_Eq", p["e_flh"] / hrs, 0.0, p["use"], p["days"], brk=p.get("brk")))
            eq_tot += share * p["equip"]
        oa += share * p["oa"]

    d = P[DRIVER[zn]]
    oa_sched = ruleset(zn + "_OA", 1.0, 0.0, d["op"], d["days"])
    dsoa = M.DesignSpecificationOutdoorAir(m); dsoa.setName(zn + "_OA")
    dsoa.setOutdoorAirMethod("Flow/Area")
    dsoa.setOutdoorAirFlowperFloorArea(oa / 3600)
    dsoa.setOutdoorAirFlowRateFractionSchedule(oa_sched)
    st.setDesignSpecificationOutdoorAir(dsoa)

    inf = M.SpaceInfiltrationDesignFlowRate(m); inf.setName(zn + "_Infiltration")
    inf.setFlowperExteriorWallArea(INF_M3S_M2); inf.setSpaceType(st)
    inf.setSchedule(ruleset(zn + "_InfSch", 0.25, 1.0, d["op"], d["days"], by_semester=False))

    tstat = M.ThermostatSetpointDualSetpoint(m); tstat.setName(zn + "_Thermostat")
    tstat.setHeatingSetpointTemperatureSchedule(
        ruleset(zn + "_Heat", T_HEAT, T_HEAT - SETBACK, d["op"], d["days"], by_semester=False))
    tstat.setCoolingSetpointTemperatureSchedule(
        ruleset(zn + "_Cool", T_COOL, T_COOL_OFF, d["op"], d["days"], by_semester=False))
    z.setThermostatSetpointDualSetpoint(tstat)

    print(f"{zn:<15}{pk_pers*z.floorArea():8.0f}{sum(s/P[k]['m2pp']*P[k]['wpp'] for k,s in mix.items() if P[k]['m2pp']):10.1f}"
          f"{lpd_tot:7.1f}{eq_tot:7.1f}{oa:10.1f}  {DRIVER[zn]}")

print("\nMensa_Technik: unconditioned, no loads, no thermostat")
m.save(openstudio.toPath(OSM_OUT), True)
print("Saved:", OSM_OUT)
