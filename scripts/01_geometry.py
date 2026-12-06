"""
Step 1 - Geometry (v3)
Builds the MHB thermal geometry from the LoD2 roof polygons (data/mhb_roofs.geojson).

Each LoD2 roof polygon is extruded as a vertical prism and split into storeys:
  UG   : -H_UG .. 0            (basement, walls to ground)
  EG   : 0 .. H_EG             (Mensa, Bibliothek) or 0 .. roof (Hoersaal, Fablab)
  OG   : H_EG .. roof          (Mensa, Bibliothek)
  Technik: plant room on top of the Mensa (polygon PLANT_ID, above Z_PLANT)

KNOWN ISSUE (see README): z = 0 is the lowest LoD2 terrain point (290.93 m a.s.l.).
The floor plans give the ground floor at 296.40 m a.s.l. (+5.47 m), storey height 3.90 m
and basement height ~4.87 m. These levels are NOT yet used here.
"""
import json, sys, openstudio
M = openstudio.model

ROOFS   = sys.argv[1] if len(sys.argv) > 1 else "data/mhb_roofs.geojson"
OSM_OUT = sys.argv[2] if len(sys.argv) > 2 else "output/mhb_v3_geometry.osm"

# ---- Assumptions
H_UG    = 3.5          # basement height, m (assumed)
H_EG    = 4.2          # ground-floor height Mensa/Bibliothek, m (24 risers x 0.175 m, site count)
PLANT_ID, Z_PLANT = 14, 13.2   # Mensa plant room above 13.2 m
SKIP    = {4}          # polygon 4 lies inside polygon 9 (library) -> skipped
NO_UG   = {"Fablab"}   # Fablab has no basement
WINGS   = {"Mensa": [6, 8, 10, 11, 12, 13, 14], "Hoersaal": [0, 2, 3, 5, 7],
           "Fablab": [1], "Bibliothek": [4, 9]}
TWO_STOREY = {"Mensa", "Bibliothek"}

feats = json.load(open(ROOFS, encoding="utf-8"))["features"]
x0 = min(c[0] for f in feats for c in f["geometry"]["coordinates"][0])
y0 = min(c[1] for f in feats for c in f["geometry"]["coordinates"][0])

m = M.Model()
m.getSimulationControl().setSolarDistribution("FullExterior")
stories = {}
def story(name):
    if name not in stories:
        s = M.BuildingStory(m); s.setName(name); stories[name] = s
    return stories[name]
zones = {}
def zone(name):
    if name not in zones:
        z = M.ThermalZone(m); z.setName(name); zones[name] = z
    return zones[name]

def make(name, ring, z_bot, z_top, st, zn, in_total=True):
    pts = openstudio.Point3dVector()
    for x, y in ring:
        pts.append(openstudio.Point3d(x, y, z_bot))
    sp = M.Space.fromFloorPrint(pts, z_top - z_bot, m)
    if not sp.is_initialized():
        raise RuntimeError(f"fromFloorPrint failed for {name}")
    sp = sp.get(); sp.setName(name); sp.setBuildingStory(story(st)); sp.setThermalZone(zone(zn))
    sp.setPartofTotalFloorArea(in_total)
    return sp

wing_of = {i: w for w, ids in WINGS.items() for i in ids}
for f in feats:
    i = f["properties"]["id"]; top = f["properties"]["z_rel"]
    if i in SKIP:
        continue
    w = wing_of[i]
    ring = [(c[0] - x0, c[1] - y0) for c in f["geometry"]["coordinates"][0]]
    if ring[0] == ring[-1]:
        ring = ring[:-1]
    # fromFloorPrint needs clockwise vertices (seen from above)
    area2 = sum(ring[k][0] * ring[(k + 1) % len(ring)][1] - ring[(k + 1) % len(ring)][0] * ring[k][1]
                for k in range(len(ring)))
    if area2 > 0:
        ring = ring[::-1]
    if w not in NO_UG:
        make(f"{w}_UG_{i}", ring, -H_UG, 0.0, "UG", f"{w}_UG")
    if w in TWO_STOREY:
        make(f"{w}_EG_{i}", ring, 0.0, H_EG, "EG", f"{w}_EG")
        og_top = Z_PLANT if i == PLANT_ID else top
        make(f"{w}_OG_{i}", ring, H_EG, og_top, "OG", f"{w}_OG")
        if i == PLANT_ID:
            make(f"{w}_Technik_{i}", ring, Z_PLANT, top, "Technik", f"{w}_Technik", in_total=False)
    else:
        make(f"{w}_EG_{i}", ring, 0.0, top, "EG", f"{w}_EG")

spaces = M.SpaceVector()
for s in m.getSpaces():
    spaces.append(s)
M.intersectSurfaces(spaces); M.matchSurfaces(spaces)
# basement walls and lowest floors touch the ground
for s in m.getSurfaces():
    vz = [p.z() + s.space().get().zOrigin() for p in s.vertices()]
    if s.outsideBoundaryCondition() == "Outdoors":
        if s.surfaceType() == "Wall" and max(vz) <= 1e-6:
            s.setOutsideBoundaryCondition("Ground")
        elif s.surfaceType() == "Floor":
            s.setOutsideBoundaryCondition("Ground")

m.save(openstudio.toPath(OSM_OUT), True)
print(f"{len(spaces)} spaces, {len(zones)} zones, "
      f"{m.getBuilding().floorArea():,.0f} m2 -> {OSM_OUT}")
