# MHB – set zone volumes explicitly (fixes EnergyPlus fallback volume of 10 m3)
import openstudio
M = openstudio.model
OSM = "output/mhb_v7_hvac.osm"     # overwritten in place

m = M.Model.load(openstudio.toPath(OSM)).get()
print(f"{'Zone':<16}{'volume m3':>11}{'avg height m':>14}")
for z in sorted(m.getThermalZones(), key=lambda t: t.nameString()):
    vol = sum(sp.volume() for sp in z.spaces())        # OpenStudio repairs non-closed polyhedra
    z.setVolume(vol)
    area = sum(sp.floorArea() for sp in z.spaces())
    print(f"{z.nameString():<16}{vol:11.0f}{vol/area:14.1f}")
m.save(openstudio.toPath(OSM), True)
print("Saved:", OSM)
