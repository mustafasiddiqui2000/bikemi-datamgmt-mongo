# Milan BikeMi & Zone Demographics Pipeline (MongoDB)

Data Management project pipeline that ingests Comune di Milano BikeMi station data and demographic/territorial data for Milan's 9 Municipi (`1`–`9`), transforms and aggregates metrics by zone (`zd_attuale`), loads collections into MongoDB (`milan_bikemi_db`), runs a `$lookup` join, and exports an enriched zone dataset.

## Data Sources
1. **Source 1:** Comune di Milano Open Data (`dati.comune.milano.it`) — BikeMi stations/stalli dataset (`raw/source1_bikemi_stazioni.csv`).
2. **Source 2:** External demographic & territorial reference for Milan's 9 Municipi (`raw/source2_milan_zones.csv`), fetched via `fetch_source2.py`.

## Project Structure
- `fetch_source2.py` — Fetches and parses zone-level demographic/area data (`1`–`9`) into `raw/source2_milan_zones.csv`.
- `transformation/transform_data.py` — Cleans both sources, aggregates BikeMi stations/stalli by `zd_attuale` (`1`–`9`), and computes per-capita/area ratios.
- `mongodb/mongo_pipeline.py` — Reloads `zones_summary` and `zones_info` in MongoDB (`milan_bikemi_db`), runs CRUD verification and `$lookup` aggregation, and writes the joined CSV.
- `run_project.py` — End-to-end runner that produces `output/bikemi_zones_enriched.csv`.

## How to Run
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
## Team Modules (Validation & MongoDB Queries)
* **Data Validation (`validate_data.py`):** Validates input CSV files (missing values, duplicate IDs, zone codes `1`–`9`, and dock counts `stalli`), generating `outputs/validation_report.json`.
* **MongoDB Aggregations (`mongodb_queries.py`):** Runs aggregation pipelines on the `stations` collection to summarize docks (`stalli`) and stations per zone, saving results to `outputs/mongodb_query_results.json`.
## Environment Variables & Cross-Source Aggregation
* `MONGO_URI` (default: `mongodb://localhost:27017`)
* `MONGO_DB_NAME` (default: `bikemi_db`)
* `MONGO_COLLECTION_NAME` (default: `stations`)
* `MONGO_ZONES_COLLECTION_NAME` (default: `zones`)

`mongodb_queries.py` now includes `query_zone_demographics_vs_capacity`, joining station capacity (`stalli`) with zone demographics (`popolazione`, `area_km2`) by `zd_attuale` and computing `docks_per_1000_residents`.