"""
seed.py
-------
Initial data seeder for UCRP.

Seeds:
  - States: Delhi, Uttar Pradesh
  - Cities: Delhi Region, Lucknow, Noida
  - Departments: One per category per city (6 categories x 3 cities = 18 departments)

Run once after creating the database:
    python seed.py

Safe to re-run. Uses upsert (update_one with upsert=True).
"""

import asyncio
from datetime import datetime, timezone

from bson import ObjectId

from app.core.enums import ComplaintCategory, DepartmentStatus
from app.db.database import db_manager


def utcnow():
    return datetime.now(timezone.utc)


STATES = [
    {"code": "delhi", "name": "Delhi"},
    {"code": "uttar_pradesh", "name": "Uttar Pradesh"},
]

CITIES = [
    {"code": "delhi_region", "name": "Delhi Region", "state_code": "delhi"},
    {"code": "lucknow", "name": "Lucknow", "state_code": "uttar_pradesh"},
    {"code": "noida", "name": "Noida", "state_code": "uttar_pradesh"},
]

DEPARTMENT_TEMPLATES = {
    ComplaintCategory.GARBAGE_SANITATION: {
        "name_tpl": "{city} Municipal Corporation - Sanitation",
        "description": "Handles garbage collection, waste disposal, and sanitation issues.",
        "sla_hours": 48,
    },
    ComplaintCategory.WATER_LEAKAGE: {
        "name_tpl": "{city} Jal Board - Water Supply",
        "description": "Responsible for water supply, pipelines, and leakage complaints.",
        "sla_hours": 24,
    },
    ComplaintCategory.ELECTRICITY_STREETLIGHT: {
        "name_tpl": "{city} Electricity Distribution - DISCOM/PVVNL",
        "description": "Handles power outages, transformer issues, and streetlight failures.",
        "sla_hours": 24,
    },
    ComplaintCategory.ROAD_POTHOLE: {
        "name_tpl": "{city} Public Works Department - Roads",
        "description": "Manages road construction, pothole repairs, and traffic infrastructure.",
        "sla_hours": 72,
    },
    ComplaintCategory.SEWER_BLOCKAGE: {
        "name_tpl": "{city} Sewerage and Drainage Board",
        "description": "Manages sewer lines, drainage, and blockage complaints.",
        "sla_hours": 24,
    },
    ComplaintCategory.POLICE_SAFETY: {
        "name_tpl": "{city} Police - Public Safety",
        "description": "Handles public safety, law enforcement, and emergency concerns.",
        "sla_hours": 12,
    },
}


async def seed_states(db) -> dict:
    """Upsert all states. Returns {code: ObjectId} mapping."""
    state_ids = {}
    for state_data in STATES:
        result = await db.states.find_one_and_update(
            {"code": state_data["code"]},
            {
                "$set": {**state_data, "is_active": True, "updated_at": utcnow()},
                "$setOnInsert": {"_id": ObjectId(), "created_at": utcnow()},
            },
            upsert=True,
            return_document=True,
        )
        state_ids[state_data["code"]] = result["_id"]
        print(f"  [OK] State: {state_data['name']}")
    return state_ids


async def seed_cities(db, state_ids: dict) -> dict:
    """Upsert all cities. Returns {code: ObjectId} mapping."""
    city_ids = {}
    for city_data in CITIES:
        state_id = state_ids[city_data["state_code"]]
        result = await db.cities.find_one_and_update(
            {"code": city_data["code"]},
            {
                "$set": {
                    "code": city_data["code"],
                    "name": city_data["name"],
                    "state_id": state_id,
                    "is_active": True,
                    "updated_at": utcnow(),
                },
                "$setOnInsert": {"_id": ObjectId(), "created_at": utcnow()},
            },
            upsert=True,
            return_document=True,
        )
        city_ids[city_data["code"]] = result["_id"]
        print(f"  [OK] City: {city_data['name']}")
    return city_ids


async def seed_departments(db, city_ids: dict) -> None:
    """Upsert one department per category per city."""
    for city_data in CITIES:
        city_id = city_ids[city_data["code"]]
        city_name = city_data["name"]

        city_doc = await db.cities.find_one({"_id": city_id})
        state_id = city_doc["state_id"]

        for category, template in DEPARTMENT_TEMPLATES.items():
            dept_name = template["name_tpl"].format(city=city_name)
            await db.departments.find_one_and_update(
                {"city_id": city_id, "category": category.value},
                {
                    "$set": {
                        "name": dept_name,
                        "description": template["description"],
                        "sla_hours": template["sla_hours"],
                        "state_id": state_id,
                        "city_id": city_id,
                        "category": category.value,
                        "status": DepartmentStatus.ACTIVE.value,
                        "contact_email": None,
                        "contact_phone": None,
                        "updated_at": utcnow(),
                    },
                    "$setOnInsert": {"_id": ObjectId(), "created_at": utcnow()},
                },
                upsert=True,
            )
            print(f"    [OK] Dept [{city_name}]: {dept_name}")


async def run_seed():
    """Entry point: connect, seed, disconnect."""
    print("\nStarting UCRP database seed...\n")

    await db_manager.connect()
    db = db_manager.db

    print("Seeding states...")
    state_ids = await seed_states(db)

    print("\nSeeding cities...")
    city_ids = await seed_cities(db, state_ids)

    print("\nSeeding departments...")
    await seed_departments(db, city_ids)

    await db_manager.disconnect()
    print("\nSeed complete.\n")


if __name__ == "__main__":
    asyncio.run(run_seed())
