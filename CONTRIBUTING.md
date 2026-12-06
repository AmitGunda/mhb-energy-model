# Contributing

Contributions are welcome: issues, fixes, new scenarios.

**Good first contributions**
- Fix the storey levels in `scripts/01_geometry.py` (README, known issue 1) and report the new calibration.
- Window-to-wall ratio per façade from photos.
- A Python sensitivity study (vary the `*` parameters, rank their effect on NMBE / CV(RMSE)).
- Scenarios: heat pump + PV on the roof vs the existing district heating (energy, CO₂, peak load, cost).

**How**
1. Open an issue describing the change.
2. Fork, branch, keep each script runnable on its own (`python scripts/0X_*.py`).
3. Every new value needs a source or the label "assumption" in a comment, and a row in `docs/assumptions.md`.
4. Run `python run_all.py` and state in the pull request that EnergyPlus finished with 0 severe errors.

**Never commit** meter data, floor plans, or standards (DIN) texts. They are not ours to publish.
