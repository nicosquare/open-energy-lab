# District-cooling examples

Consumers of `open_energy_lab.district_cooling`. Offline, no data files, no network.

| Consumer | Shows |
| --- | --- |
| `plant_walkthrough.ipynb` | Chiller part-load and weather curves, a three-day replay with a chilled-water tank, `summary` KPIs, and a demand-response window against a no-storage baseline |
| `controllers_walkthrough.ipynb` | Rule-based controllers and the perfect-forecast MILP on three days, a time-of-use ratio sweep against the $1/\eta$ break-even, and a demand-response cap |
| `mpc_walkthrough.ipynb` | Load-forecast error model, MPC (hourly re-planning with the MILP) against the perfect forecast and RB-TS at 0/10/20 % error, and the planning margin needed to hold a demand-response cap |

Parameters in the notebooks are illustrative, not a calibrated plant.

```bash
uv sync --group notebook
uv run jupyter lab examples/district_cooling/plant_walkthrough.ipynb
uv run jupyter lab examples/district_cooling/controllers_walkthrough.ipynb
uv run jupyter lab examples/district_cooling/mpc_walkthrough.ipynb
uv run pytest -m notebook tests/integration/district_cooling
```
