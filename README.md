# Did Abuja Grow Into Risk?
### Urban Growth, Flood and Heat Exposure in the FCT, 1986–2026

*Work in progress. Phase 0 (setup, data inventory, literature check) is done.*

- Plan: [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md)
- Data sources, licences and citations: [docs/sources.md](docs/sources.md)
- Data inventory: [docs/00_data_inventory.md](docs/00_data_inventory.md)
- Literature notes: [docs/literature/notes.md](docs/literature/notes.md)

## Reproduce Phase 0
```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # Windows path; use .venv/bin on Linux/macOS
# run from the repository root so that `src` is importable
.venv/Scripts/python -m src.s01_boundaries      # FCT, area councils, wards, 5 km buffer
.venv/Scripts/python -m src.s02_ghsl            # GHS-BUILT-S + GHS-POP, 1975-2030
.venv/Scripts/python -m src.s03_worldpop        # WorldPop 2020, 2025
.venv/Scripts/python -m src.s04_aqueduct        # Aqueduct riverine (window reads)
.venv/Scripts/python -m src.s05_dem             # Copernicus DEM GLO-30
.venv/Scripts/python -m src.s06_landsat_inventory && .venv/Scripts/python -m src.s06_landsat_inventory all
.venv/Scripts/python -m src.s07_services        # GRID3 health, schools, settlement extents
.venv/Scripts/python -m src.s08_roads           # OSM roads (HOT Raw Data API)
.venv/Scripts/python -m src.s09_inventory       # inventory CSVs + quick-look PNGs
.venv/Scripts/python -m src.s10_sources_table   # refresh file table in docs/sources.md
.venv/Scripts/python -m pytest -q
```
Raw downloads go to `data/raw/` and clipped layers to `data/interim/`. Both are git-ignored. Every download is
logged in `docs/download_log.csv`.

## Framing
The outputs form an exposure index, not a full risk index (see the plan). Eras are by decade, and no administration is scored.
