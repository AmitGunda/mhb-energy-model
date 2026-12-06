# MHB – constructions (v4 windows -> v5 constructions)
import openstudio
M = openstudio.model

OSM_IN  = "output/mhb_v4_windows.osm"
OSM_OUT = "output/mhb_v5_constructions.osm"
import sys
if len(sys.argv) == 3 and sys.argv[1].endswith(".osm"):      # (test runs only)
    OSM_IN, OSM_OUT = sys.argv[1], sys.argv[2]

# ---- Target U-values, W/(m2K) – documented assumptions
# Opaque: "Regeln zur Datenaufnahme und Datenverwendung im Nichtwohngebäudebestand"
#         (BAnz AT 04.12.2020 B2), Tab. 2, Baualtersklasse 1969–1978, no retrofit
U_WALL   = 1.0   # Außenwand, massive
U_ROOF   = 0.6   # flat roof = oberste Geschossdecke, massive slab
U_UGWALL = 1.0   # wall to ground (same row as Außenwand)
U_UGFLR  = 1.2   # Boden gegen Erdreich, Stahlbeton
# Windows: retrofit assumed – MHB document lists window U 1.1–1.4 W/(m2K)
U_WIN    = 1.3   # whole-window U incl. frame
G_WIN    = 0.40  # g-value – calibrated (0.60 = generic double low-e; 0.40 fits the meter data) *
VT_WIN   = 0.70  # visible transmittance – ASSUMPTION

m = M.Model.load(openstudio.toPath(OSM_IN)).get()

def mat(name, d, lam, rho, cp):
    x = M.StandardOpaqueMaterial(m, "MediumRough", d, lam, rho, cp)
    x.setName(name); return x

# Concrete per DIN EN ISO 10456 (reinforced, 1 % steel): λ 2.3, ρ 2300, cp 1000
CONC = dict(lam=2.3, rho=2300, cp=1000)
INS  = dict(lam=0.04, rho=30, cp=1450)                # generic insulation

def layered(name, u, rsi, rse, d_conc=0.20):
    """Concrete slab + insulation layer sized so the total U hits the target."""
    r_needed = 1/u - rsi - rse - d_conc/CONC["lam"]
    d_ins = max(r_needed * INS["lam"], 0.001)
    c = M.Construction(m); c.setName(name)
    layers = openstudio.model.MaterialVector()
    layers.append(mat(name + "_Ins",  d_ins, **INS))   # outside layer
    layers.append(mat(name + "_Conc", d_conc, **CONC)) # inside layer (thermal mass)
    c.setLayers(layers)
    print(f"{name:<14} U={u:.2f}  insulation {d_ins*100:.1f} cm + concrete {d_conc*100:.0f} cm")
    return c

ext_wall = layered("ExtWall_1976",  U_WALL,   0.13, 0.04)
roof     = layered("Roof_1976",     U_ROOF,   0.10, 0.04)
ug_wall  = layered("UGWall_1976",   U_UGWALL, 0.13, 0.00)
ug_floor = layered("UGFloor_1976",  U_UGFLR,  0.17, 0.00)

def single(name, d):                                   # interior: concrete only
    c = M.Construction(m); c.setName(name)
    v = openstudio.model.MaterialVector(); v.append(mat(name + "_Conc", d, **CONC))
    c.setLayers(v); return c
int_slab = single("IntSlab_Concrete", 0.20)
int_wall = single("IntWall_Concrete", 0.15)            # simplification

gl = M.SimpleGlazing(m, U_WIN, G_WIN); gl.setVisibleTransmittance(VT_WIN)
gl.setName(f"Glazing_U{U_WIN}_g{G_WIN}")
win = M.Construction(m); win.setName("Window_U1.3_g0.6")
v = openstudio.model.MaterialVector(); v.append(gl); win.setLayers(v)

cs = M.DefaultConstructionSet(m); cs.setName("MHB_1976_retrofitWindows")
ext = M.DefaultSurfaceConstructions(m)
ext.setWallConstruction(ext_wall); ext.setRoofCeilingConstruction(roof)
ext.setFloorConstruction(ug_floor)
grd = M.DefaultSurfaceConstructions(m)
grd.setWallConstruction(ug_wall); grd.setFloorConstruction(ug_floor)
grd.setRoofCeilingConstruction(roof)
intr = M.DefaultSurfaceConstructions(m)
intr.setWallConstruction(int_wall); intr.setFloorConstruction(int_slab)
intr.setRoofCeilingConstruction(int_slab)
sub = M.DefaultSubSurfaceConstructions(m)
sub.setFixedWindowConstruction(win); sub.setOperableWindowConstruction(win)
cs.setDefaultExteriorSurfaceConstructions(ext)
cs.setDefaultGroundContactSurfaceConstructions(grd)
cs.setDefaultInteriorSurfaceConstructions(intr)
cs.setDefaultExteriorSubSurfaceConstructions(sub)
m.getBuilding().setDefaultConstructionSet(cs)

# check: every surface and window resolves to a construction
miss = [s.nameString() for s in m.getSurfaces() if not s.construction().is_initialized()]
miss += [s.nameString() for s in m.getSubSurfaces() if not s.construction().is_initialized()]
print("\nSurfaces/windows without construction:", len(miss))

# envelope summary  (H_T = sum U*A, transmission heat loss coefficient)
ua = {}
for s in m.getSurfaces():
    bc = s.outsideBoundaryCondition()
    if bc not in ("Outdoors", "Ground"): continue
    key = f"{s.surfaceType()}-{bc}"
    a = s.netArea(); u = 1/(1/ {"Wall-Outdoors":U_WALL,"RoofCeiling-Outdoors":U_ROOF,
        "Wall-Ground":U_UGWALL,"Floor-Ground":U_UGFLR}[key])
    ua.setdefault(key, [0, 0]); ua[key][0] += a; ua[key][1] += u*a
for s in m.getSubSurfaces():
    ua.setdefault("Windows", [0, 0]); ua["Windows"][0] += s.grossArea(); ua["Windows"][1] += U_WIN*s.grossArea()
print(f"\n{'Element':<22}{'Area m2':>9}{'U·A W/K':>10}")
for k, (a, x) in ua.items():
    print(f"{k:<22}{a:9.0f}{x:10.0f}")
print(f"{'TOTAL H_T':<22}{sum(a for a,_ in ua.values()):9.0f}{sum(x for _,x in ua.values()):10.0f}")

m.save(openstudio.toPath(OSM_OUT), True)
print("Saved:", OSM_OUT)
