from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import pandas as pd


def find_column(df: pd.DataFrame, candidates: list[str]) -> str | None:
    """Return the first matching column name (exact first, then case-insensitive substring)."""
    for col in candidates:
        if col in df.columns:
            return col
    lower_map = {c.lower(): c for c in df.columns}
    for cand in candidates:
        c_low = cand.lower()
        if c_low in lower_map:
            return lower_map[c_low]
        for col_low, orig_col in lower_map.items():
            if c_low in col_low:
                return orig_col
    return None


def validate_stations_csv(path: Path) -> dict:
    df = pd.read_csv(path)
    zone_col = find_column(df, ["zd_attuale", "zone_id", "zona", "municipio"])
    stalli_col = find_column(df, ["stalli", "total_stalli", "docks", "capacity"])
    id_col = find_column(df, ["id_amat", "station_id", "id", "codice"])

    report: dict = {
        "file": str(path),
        "rows_count": int(len(df)),
        "columns_found": {
            "zone_col": zone_col,
            "stalli_col": stalli_col,
            "id_col": id_col,
        },
        "missing_values_per_column": {
            col: int(cnt) for col, cnt in df.isna().sum().items() if cnt > 0
        },
        "duplicate_ids": 0,
        "invalid_zones": [],
        "negative_stalli_rows": 0,
    }

    if id_col:
        report["duplicate_ids"] = int(df[id_col].duplicated().sum())

    if zone_col:
        zones_numeric = pd.to_numeric(df[zone_col], errors="coerce")
        valid_mask = zones_numeric.isin(range(1, 10))
        invalid_vals = sorted(
            df.loc[~valid_mask, zone_col].dropna().astype(str).unique().tolist()
        )
        report["invalid_zones"] = invalid_vals

    if stalli_col:
        stalli_numeric = pd.to_numeric(df[stalli_col], errors="coerce")
        report["negative_stalli_rows"] = int((stalli_numeric < 0).sum())

    return report


def validate_zones_csv(path: Path) -> dict:
    df = pd.read_csv(path)
    zone_col = find_column(df, ["zd_attuale", "zone_id", "zona", "municipio"])
    pop_col = find_column(df, ["popolazione", "population", "pop", "abitanti"])
    area_col = find_column(df, ["area_km2", "area", "superficie"])

    report: dict = {
        "file": str(path),
        "rows_count": int(len(df)),
        "columns_found": {
            "zone_col": zone_col,
            "pop_col": pop_col,
            "area_col": area_col,
        },
        "missing_values_per_column": {
            col: int(cnt) for col, cnt in df.isna().sum().items() if cnt > 0
        },
        "duplicate_zones": 0,
        "missing_milan_zones_1_to_9": [],
    }

    if zone_col:
        zones_numeric = pd.to_numeric(df[zone_col], errors="coerce").dropna().astype(int)
        report["duplicate_zones"] = int(zones_numeric.duplicated().sum())
        present_set = set(zones_numeric.tolist())
        report["missing_milan_zones_1_to_9"] = [
            z for z in range(1, 10) if z not in present_set
        ]

    return report


def main() -> None:
    data_dir = Path("data")
    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)

    # Adjust filenames if your raw files in data/ have different names
    stations_candidates = [
        data_dir / "bikemi_stazioni.csv",
        data_dir / "stazioni_bikemi.csv",
    ]
    zones_candidates = [
        data_dir / "milan_zones_demographics.csv",
        data_dir / "zones_population.csv",
        data_dir / "bikemi_zones_enriched.csv",
    ]

    summary: dict = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "stations_validation": None,
        "zones_validation": None,
    }

    stations_file = next((p for p in stations_candidates if p.exists()), None)
    if stations_file:
        summary["stations_validation"] = validate_stations_csv(stations_file)
    else:
        summary["stations_validation"] = {
            "status": "skipped",
            "reason": "No stations CSV found in data/ (checked bikemi_stazioni.csv)",
        }

    zones_file = next((p for p in zones_candidates if p.exists()), None)
    if zones_file:
        summary["zones_validation"] = validate_zones_csv(zones_file)
    else:
        summary["zones_validation"] = {
            "status": "skipped",
            "reason": "No zones CSV found in data/",
        }

    out_path = out_dir / "validation_report.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Validation report written to: {out_path.resolve()}")


if __name__ == "__main__":
    main()