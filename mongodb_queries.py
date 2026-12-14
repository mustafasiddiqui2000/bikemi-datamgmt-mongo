from __future__ import annotations

import json
import os
from pathlib import Path
from pymongo import MongoClient
from pymongo.errors import PyMongoError


def get_database():
    mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    db_name = os.getenv("MONGO_DB_NAME", "milan_bikemi_db")
    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=3000)
    client.admin.command("ping")
    return client[db_name]


def query_zone_capacity_summary(summary_col) -> list[dict]:
    """Summarize total docks (total_stalli), stations_count, and avg_stalli_per_station per zone."""
    pipeline = [
        {"$match": {"zd_attuale": {"$gte": 1, "$lte": 9}}},
        {
            "$project": {
                "_id": 0,
                "zd_attuale": 1,
                "stations_count": 1,
                "total_stalli": 1,
                "avg_stalli_per_station": {"$round": ["$avg_stalli_per_station", 2]},
            }
        },
        {"$sort": {"total_stalli": -1}},
    ]
    return list(summary_col.aggregate(pipeline))


def query_top_zones_by_docks(summary_col, limit: int = 5) -> list[dict]:
    """Return top N zones ranked by total_stalli."""
    pipeline = [
        {"$match": {"zd_attuale": {"$gte": 1, "$lte": 9}}},
        {
            "$project": {
                "_id": 0,
                "zd_attuale": 1,
                "total_stalli": 1,
                "stations_count": 1,
            }
        },
        {"$sort": {"total_stalli": -1}},
        {"$limit": limit},
    ]
    return list(summary_col.aggregate(pipeline))


def query_zone_demographics_vs_capacity(
    info_col, summary_collection_name: str = "zones_summary"
) -> list[dict]:
    """Cross-source aggregation joining zones_info with zones_summary on zd_attuale."""
    pipeline = [
        {"$match": {"zd_attuale": {"$gte": 1, "$lte": 9}}},
        {
            "$lookup": {
                "from": summary_collection_name,
                "localField": "zd_attuale",
                "foreignField": "zd_attuale",
                "as": "bike_stats",
            }
        },
        {
            "$unwind": {
                "path": "$bike_stats",
                "preserveNullAndEmptyArrays": True,
            }
        },
        {
            "$project": {
                "_id": 0,
                "zd_attuale": 1,
                "municipio_name": 1,
                "population_2024": 1,
                "area_km2": 1,
                "pop_density_per_km2": 1,
                "stations_count": {"$ifNull": ["$bike_stats.stations_count", 0]},
                "total_stalli": {"$ifNull": ["$bike_stats.total_stalli", 0]},
                "docks_per_10k_pop": {
                    "$cond": [
                        {
                            "$and": [
                                {"$gt": ["$population_2024", 0]},
                                {"$ne": ["$population_2024", None]},
                            ]
                        },
                        {
                            "$round": [
                                {
                                    "$multiply": [
                                        {
                                            "$divide": [
                                                {"$ifNull": ["$bike_stats.total_stalli", 0]},
                                                "$population_2024",
                                            ]
                                        },
                                        10000,
                                    ]
                                },
                                2,
                            ]
                        },
                        None,
                    ]
                },
            }
        },
        {"$sort": {"total_stalli": -1}},
    ]
    return list(info_col.aggregate(pipeline))


def main() -> None:
    out_dir = Path("output")
    out_dir.mkdir(exist_ok=True)
    summary_col_name = os.getenv("MONGO_SUMMARY_COLLECTION", "zones_summary")
    info_col_name = os.getenv("MONGO_INFO_COLLECTION", "zones_info")

    try:
        db = get_database()
        summary_col = db[summary_col_name]
        info_col = db[info_col_name]

        zone_summary = query_zone_capacity_summary(summary_col)
        top_zones = query_top_zones_by_docks(summary_col, limit=5)
        cross_source = query_zone_demographics_vs_capacity(info_col, summary_col_name)

        results = {
            "status": "ok",
            "database": db.name,
            "summary_collection": summary_col_name,
            "info_collection": info_col_name,
            "zone_capacity_summary": zone_summary,
            "top_5_zones_by_stalli": top_zones,
            "zone_demographics_vs_capacity": cross_source,
        }
        print(f"Fetched {len(zone_summary)} zone summaries from {db.name}.")

    except PyMongoError as exc:
        results = {
            "status": "mongodb_unavailable",
            "error": str(exc),
            "hint": "Start MongoDB (or set MONGO_URI) and run run_project.py first to populate milan_bikemi_db.",
            "zone_capacity_summary": [],
            "top_5_zones_by_stalli": [],
            "zone_demographics_vs_capacity": [],
        }
        print("Could not connect to MongoDB:", exc)

    out_file = out_dir / "mongodb_query_results.json"
    out_file.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Saved results to: {out_file.resolve()}")


if __name__ == "__main__":
    main()