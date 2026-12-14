from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "raw"
OUTPUT_DIR = BASE_DIR / "output"

SOURCE1_CSV = RAW_DIR / "source1_bikemi_stazioni.csv"
SOURCE2_CSV = RAW_DIR / "source2_milan_zones.csv"
REPORT_JSON = OUTPUT_DIR / "validation_report.json"


def validate_csv(path: Path, name: str, required_cols: list[str]) -> dict:
    if not path.exists():
        return {
            "dataset": name,
            "path": str(path),
            "exists": False,
            "status": "missing_file",
            "row_count": 0,
            "missing_columns": required_cols,
            "null_counts": {},
        }

    df = pd.read_csv(path)
    missing_cols = [col for col in required_cols if col not in df.columns]
    null_counts = {col: int(df[col].isna().sum()) for col in df.columns if df[col].isna().any()}

    zone_issues: dict[str, int] = {}
    if "zd_attuale" in df.columns:
        zones_num = pd.to_numeric(df["zd_attuale"], errors="coerce")
        zone_issues["non_numeric_zd_attuale"] = int(zones_num.isna().sum())
        zone_issues["out_of_range_zd_attuale_1_to_9"] = int(
            (~zones_num.between(1, 9, inclusive="both")).sum()
        )

    numeric_checks: dict[str, int] = {}
    for col in ("stalli", "population_2024", "area_km2"):
        if col in df.columns:
            vals = pd.to_numeric(df[col], errors="coerce")
            numeric_checks[f"{col}_negative_or_zero"] = int((vals <= 0).sum())

    status = "ok" if not missing_cols and len(df) > 0 else "warning"
    return {
        "dataset": name,
        "path": str(path),
        "exists": True,
        "status": status,
        "row_count": int(len(df)),
        "columns": list(df.columns),
        "missing_columns": missing_cols,
        "null_counts": null_counts,
        "zone_checks": zone_issues,
        "numeric_checks": numeric_checks,
    }


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    source1_report = validate_csv(
        SOURCE1_CSV,
        "source1_bikemi_stazioni",
        required_cols=["zd_attuale", "stalli"],
    )
    source2_report = validate_csv(
        SOURCE2_CSV,
        "source2_milan_zones",
        required_cols=["zd_attuale", "population_2024", "area_km2"],
    )

    report = {
        "source1": source1_report,
        "source2": source2_report,
    }

    REPORT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Validation report written to: {REPORT_JSON}")
    print(
        f"Source 1 rows: {source1_report['row_count']} ({source1_report['status']}) | "
        f"Source 2 rows: {source2_report['row_count']} ({source2_report['status']})"
    )


if __name__ == "__main__":
    main()