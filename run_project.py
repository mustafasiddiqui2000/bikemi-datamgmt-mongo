from pathlib import Path
from mongodb.mongo_pipeline import run_mongo_pipeline
from transformation.transform_data import (
    build_enriched_zones,
    load_and_transform_source1,
    load_and_transform_source2,
)

BASE_DIR = Path(__file__).resolve().parent
SOURCE1_CSV = BASE_DIR / "raw" / "source1_bikemi_stazioni.csv"
SOURCE2_CSV = BASE_DIR / "raw" / "source2_milan_zones.csv"
OUTPUT_CSV = BASE_DIR / "output" / "bikemi_zones_enriched.csv"


def main() -> None:
  if not SOURCE1_CSV.exists():
    raise FileNotFoundError(
        f"Missing Source 1 CSV at {SOURCE1_CSV}. Place your Comune di Milano"
        " BikeMi file there."
    )
  if not SOURCE2_CSV.exists():
    raise FileNotFoundError(
        f"Missing Source 2 CSV at {SOURCE2_CSV}. Run fetch_source2.py first."
    )

  zones_summary_df = load_and_transform_source1(SOURCE1_CSV)
  zones_info_df = load_and_transform_source2(SOURCE2_CSV)

  # Also compute local enriched preview
  preview_df = build_enriched_zones(zones_summary_df, zones_info_df)
  print("Local preview (rows):", len(preview_df))

  # Load into MongoDB, run $lookup aggregation, and save final CSV
  enriched_records = run_mongo_pipeline(
      zones_summary_df=zones_summary_df,
      zones_info_df=zones_info_df,
      output_csv_path=OUTPUT_CSV,
  )
  print(f"Saved {len(enriched_records)} joined zone records to {OUTPUT_CSV}")


if __name__ == "__main__":
  main()