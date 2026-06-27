# [TRACE: ADDED] Created MongoDB click repository using Motor to execute performant async aggregation pipelines.
"""
MongoDB Data Access Object for redirect log event streams.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.click import ClickLog


class ClickRepository:
    """
    Repository class handling ingestion and aggregation of click logging events in MongoDB.
    """

    def __init__(self, mongo_db: AsyncIOMotorDatabase):
        self.collection = mongo_db["click_logs"]

    async def log_click(self, click: ClickLog) -> None:
        """Insert a click log document in the collection and ensure index is set."""
        # Ensure compound index is set up for queries
        await self.collection.create_index([("short_code", 1), ("timestamp", -1)])
        # Store as dict
        await self.collection.insert_one(click.model_dump())

    async def get_total_clicks(self, short_code: str) -> int:
        """Get raw sum of click count documents for a short code."""
        return await self.collection.count_documents({"short_code": short_code})

    async def get_aggregate_analytics(self, short_code: str) -> dict[str, Any]:
        """
        Aggregate analytics metrics using a single multi-stage MongoDB pipeline.

        Returns stats on:
        - total_clicks
        - referrers (grouped by count descending)
        - countries (grouped by count)
        - devices (grouped by count)
        - browsers (grouped by count)
        - daily_trends (clicks per day over the last 30 days)
        """
        thirty_days_ago = datetime.now(UTC) - timedelta(days=30)

        # Match step
        match_stage = {
            "$match": {
                "short_code": short_code,
                "timestamp": {"$gte": thirty_days_ago}
            }
        }

        # Facet stage to perform parallel aggregations
        facet_stage = {
            "$facet": {
                "total_count": [{"$count": "count"}],
                "referrers": [
                    {"$group": {"_id": "$referrer", "count": {"$sum": 1}}},
                    {"$sort": {"count": -1}},
                    {"$limit": 10}
                ],
                "countries": [
                    {"$group": {"_id": "$country", "count": {"$sum": 1}}},
                    {"$sort": {"count": -1}},
                    {"$limit": 10}
                ],
                "devices": [
                    {"$group": {"_id": "$device_platform", "count": {"$sum": 1}}},
                    {"$sort": {"count": -1}}
                ],
                "browsers": [
                    {"$group": {"_id": "$browser", "count": {"$sum": 1}}},
                    {"$sort": {"count": -1}}
                ],
                "daily_trends": [
                    {
                        "$project": {
                            "date": {
                                "$dateToString": {
                                    "format": "%Y-%m-%d",
                                    "date": "$timestamp"
                                }
                            }
                        }
                    },
                    {"$group": {"_id": "$date", "count": {"$sum": 1}}},
                    {"$sort": {"_id": 1}}
                ]
            }
        }

        pipeline = [match_stage, facet_stage]
        cursor = await self.collection.aggregate(pipeline)
        results = await cursor.to_list(length=1)

        # Extract facets
        facets = results[0] if results else {}
        total = facets.get("total_count", [])
        total_clicks = total[0]["count"] if total else 0

        # Format referrers/countries/devices/browsers
        def format_group(group_data):
            return {item["_id"] or "Direct/None": item["count"] for item in group_data}

        daily_trends = {item["_id"]: item["count"] for item in facets.get("daily_trends", [])}

        return {
            "total_clicks": total_clicks,
            "referrers": format_group(facets.get("referrers", [])),
            "countries": format_group(facets.get("countries", [])),
            "devices": format_group(facets.get("devices", [])),
            "browsers": format_group(facets.get("browsers", [])),
            "daily_trends": daily_trends
        }
