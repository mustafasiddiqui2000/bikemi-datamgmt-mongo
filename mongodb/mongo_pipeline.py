from pathlib import Path
from typing import Any
import pandas as pd
from pymongo import MongoClient


def run_mongo_pipeline(
    zones_summary_df: pd.DataFrame,
    zones_info_df: pd.DataFrame,
    output_csv_path: Path,
    mongo_uri: str = "mongodb://localhost:27017",
    db_name: str = "milan_bikemi_db",
) -> list[dict[str, Any]]:
  client = MongoClient(mongo_uri)
  db = client[db_name]

  summary_col = db["zones_summary"]
  info_col = db["zones_info"]

  # Clean reload for idempotent runs
  summary_col.delete_many({})
  info_col.delete_many({})

  summary_records = zones_summary_df.to_dict(orient="records")
  info_records = zones_info_df.to_dict(orient="records")

  if summary_records:
    summary_col.insert_many(summary_records)
  if info_records:
    info_col.insert_many(info_records)

  # Sample CRUD check (update + read + delete test doc)
  test_doc = {"zd_attuale": 99, "note": "crud_check"}
  info_col.insert_one(test_doc)
  info_col.update_one({"zd_attuale": 99}, {"$set": {"note": "crud_updated"}})
  info_col.delete_one({"zd_attuale": 99})

  # Join zones_info with zones_summary on zd_attuale (1-9)
  pipeline = [
      {"$match": {"zd_attuale": {"$gte": 1, "$lte": 9}}},
      {
          "$lookup": {
              "from": "zones_summary",
              "localField": "zd_attuale",
              "foreignField": "zd_attuale",
              "as": "bike_stats",
          }
      },
      {"$unwind": {"path": "$bike_stats", "preserveNullAndEmptyArrays": True}},
      {
          "$project": {
              "_id": 0,
              "zd_attuale": 1,
              "municipio_name": 1,
              "area_km2": 1,
              "population_2024": 1,
              "pop_density_per_km2": 1,
              "stations_count": {"$ifNull": ["$bike_stats.stations_count", 0]},
              "total_stalli": {"$ifNull": ["$bike_stats.total_stalli", 0]},
              "avg_stalli_per_station": {
                  "$ifNull": ["$bike_stats.avg_stalli_per_station", 0]
              },
              "quartieri": 1,
          }
      },
      {"$sort": {"zd_attuale": 1}},
  ]

  joined_docs = list(info_col.aggregate(pipeline))
  joined_df = pd.DataFrame(joined_docs)

  if not joined_df.empty:
    pop = pd.to_numeric(joined_df["population_2024"], errors="coerce")
    area = pd.to_numeric(joined_df["area_km2"], errors="coerce")
    joined_df["stalli_per_10k_pop"] = (
        (joined_df["total_stalli"] / pop) * 10000
    ).round(2)
    joined_df["stations_per_km2"] = (
        joined_df["stations_count"] / area
    ).round(2)
    joined_df["stalli_per_km2"] = (joined_df["total_stalli"] / area).round(2)

  output_csv_path.parent.mkdir(parents=True, exist_ok=True)
  joined_df.to_csv(output_csv_path, index=False, encoding="utf-8-sig")
  client.close()
  return joined_df.to_dict(orient="records")