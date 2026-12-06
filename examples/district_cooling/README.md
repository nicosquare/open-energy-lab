# District-cooling examples

Consumers of `open_energy_lab.district_cooling`. Offline, no data files, no network.

| Consumer | Shows |
| --- | --- |
| `plant_walkthrough.ipynb` | Chiller part-load and weather curves, a three-day replay with a chilled-water tank, `summary` KPIs, and a demand-response window against a no-storage baseline |

Parameters in the notebooks are illustrative, not a calibrated plant.

```bash
uv sync --group notebook
uv run jupyter lab examples/district_cooling/plant_walkthrough.ipynb
uv run pytest -m notebook tests/integration/district_cooling
```
