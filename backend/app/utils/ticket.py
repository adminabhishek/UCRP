"""
app/utils/ticket.py
--------------------
Atomic ticket number generator for UCRP complaints.

Format:  UCRP-YYYY-NNNNN
Example: UCRP-2024-00001

Uses MongoDB atomic counter (findOneAndUpdate + $inc) —
collision-proof even with multiple Uvicorn workers.
"""

from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorDatabase


async def generate_ticket_number(db: AsyncIOMotorDatabase) -> str:
    """
    Atomically generate the next ticket number for the current year.

    Returns:
        Ticket number string e.g. "UCRP-2026-00042"
    """
    year = datetime.now(timezone.utc).year
    counter_id = f"complaint_ticket_{year}"

    result = await db.counters.find_one_and_update(
        {"_id": counter_id},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=True,
    )

    seq: int = result["seq"]
    return f"UCRP-{year}-{seq:05d}"
