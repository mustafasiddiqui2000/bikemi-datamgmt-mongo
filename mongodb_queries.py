from __future__ import annotations

import json
import os
from pathlib import Path
from pymongo import MongoClient
from pymongo.errors import PyMongoError


def get_database():
    mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    db_name = os.getenv("MONGO_DB_NAME", "bikemi_db")
    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=3000)
    client.admin.command("ping")
    return client[db_name]


def query_zone_capacity_summary(collection) -> list[dict]:
    """Aggregate total docks (stalli), station count, and mean stalli per zone."""
    pipeline = [
        {
            "$match": {
                "zd_attuale": {"$ne": None},
                "stalli": {"$type": "number"},
            }
        },
        {
            "$group": {
                "_id": "$zd_attuale",
                "stations_count": {"$sum": 1},
                "total_stalli": {"$sum": "$stalli"},
                "avg_stalli_per_station": {"$avg": "$stalli"},
            }
        },
        {"$sort": {"total_stalli": -1}},
        {
            "$project": {
                "_id": 0,
                "zone_id": "$_id",
                "stations_count": 1,
                "total_stalli": 1,
                "avg_stalli_per_station": {"$round": ["$avg_stalli_per_station", 2]},
            }
        },
    ]
    return list(collection.aggregate(pipeline))


def query_top_zones_by_docks(collection, limit: int = 5) -> list[dict]:
    """Return top N zones ranked by total docking slots (stalli)."""
    pipeline = [
        {
            "$match": {
                "zd_attuale": {"$ne": None},
                "stalli": {"$type": "number"},
            }
        },
        {
            "$group": {
                "_id": "$zd_attuale",
                "total_stalli": {"$sum": "$stalli"},
                "stations_count": {"$sum": 1},
            }
        },
        {"$sort": {"total_stalli": -1}},
        {"$limit": limit},
        {
            "$project": {
                "_id": 0,
                "zone_id": "$_id",
                "total_stalli": 1,
                "stations_count": 1,
            }
        },
    ]
    return list(collection.aggregate(pipeline))


def query_zone_demographics_vs_capacity(
    stations_col, zones_collection_name: str = "zones"
) -> list[dict]:
    """Cross-source aggregation joining stations capacity (stalli) with zone demographics."""
    pipeline = [
        {
            "$match": {
                "zd_attuale": {"$ne": None},
                "stalli": {"$type": "number"},
            }
        },
        {
            "$group": {
                "_id": "$zd_attuale",
                "stations_count": {"$sum": 1},
                "total_stalli": {"$sum": "$stalli"},
            }
        },
        {
            "$lookup": {
                "from": zones_collection_name,
                "localField": "_id",
                "foreignField": "zd_attuale",
                "as": "zone_info",
            }
        },
        {
            "$unwind": {
                "path": "$zone_info",
                "preserveNullAndEmptyArrays": True,
            }
        },
        {
            "$project": {
                "_id": 0,
                "zone_id": "$_id",
                "stations_count": 1,
                "total_stalli": 1,
                "population": "$zone_info.popolazione",
                "area_km2": "$zone_info.area_km2",
                "docks_per_1000_residents": {
                    "$cond": [
                        {
                            "$and": [
                                {"$gt": ["$zone_info.popolazione", 0]},
                                {"$ne": ["$zone_info.popolazione", None]},
                            ]
                        },
                        {
                            "$round": [
                                {
                                    "$multiply": [
                                        {"$divide": ["$total_stalli", "$zone_info.popolazione"]},
                                        1000,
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
    return list(stations_col.aggregate(pipeline))


def main() -> None:
    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)
    collection_name = os.getenv("MONGO_COLLECTION_NAME", "stations")
    zones_col_name = os.getenv("MONGO_ZONES_COLLECTION_NAME", "zones")

    try:
        db = get_database()
        collection = db[collection_name]

        zone_summary = query_zone_capacity_summary(collection)
        top_zones = query_top_zones_by_docks(collection, limit=5)
        cross_source = query_zone_demographics_vs_capacity(collection, zones_col_name)

        results = {
            "status": "ok",
            "collection": collection_name,
            "zones_collection": zones_col_name,
            "zone_capacity_summary": zone_summary,
            "top_5_zones_by_stalli": top_zones,
            "zone_demographics_vs_capacity": cross_source,
        }
        print(f"Fetched {len(zone_summary)} zone summaries from MongoDB.")

    except PyMongoError as exc:
        results = {
            "status": "mongodb_unavailable",
            "error": str(exc),
            "hint": "Start MongoDB (or set MONGO_URI) and ensure 'stations' and 'zones' collections are loaded.",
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