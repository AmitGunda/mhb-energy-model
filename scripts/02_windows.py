# MHB – add windows to geometry v3 -> v4
import sys, os
from collections import defaultdict
import openstudio
M = openstudio.model

OSM_IN  = sys.argv[1] if len(sys.argv) > 1 else "output/mhb_v3_geometry.osm"
OSM_OUT = sys.argv[2] if len(sys.argv) > 2 else "output/mhb_v4_windows.osm"

# ---- Window assumptions (documented)
# Site observation: highly glazed, 3 of 4 sides without solid walls.
# Glazed sides ~0.75, solid side ~0.15 -> orientation-averaged WWR = (3*0.75+0.15)/4 = 0.60
WWR_DEFAULT = 0.60
WWR_SPACE = {"Hoersaal_EG_7": 0.10,   # raked lecture halls H7-H9: assumed mostly solid
             "Mensa_Technik_14": 0.0} # ventilation plant room: no windows
SILL = 0.8          # m, sill height above floor
MIN_WALL = 2.0      # m2, skip tiny wall pieces

m = M.Model.load(openstudio.toPath(OSM_IN)).get()
stat = defaultdict(lambda: [0.0, 0.0])      # zone -> [wall area, window area]
failed = 0
for s in m.getSurfaces():
    if s.surfaceType() != "Wall" or s.outsideBoundaryCondition() != "Outdoors":
        continue
    sp = s.space().get().nameString()
    zn = s.space().get().thermalZone().get().nameString()
    wwr = WWR_SPACE.get(sp, WWR_DEFAULT)
    stat[zn][0] += s.grossArea()
    if wwr <= 0 or s.grossArea() < MIN_WALL:
        continue
    win = s.setWindowToWallRatio(wwr, SILL, True)
    if win.is_initialized():
        stat[zn][1] += win.get().grossArea()
    else:
        failed += 1

print(f"{'Zone':<18}{'ext. wall m2':>13}{'window m2':>11}{'WWR':>6}")
tw = tg = 0
for zn in sorted(stat):
    w, g = stat[zn]; tw += w; tg += g
    print(f"{zn:<18}{w:13.0f}{g:11.0f}{(g/w if w else 0):6.2f}")
print(f"{'TOTAL':<18}{tw:13.0f}{tg:11.0f}{tg/tw:6.2f}")
print("Walls where no window could be placed:", failed)
m.save(openstudio.toPath(OSM_OUT), True)
print("Saved:", OSM_OUT)
