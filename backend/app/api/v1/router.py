"""
app/api/v1/router.py
---------------------
Aggregates all v1 route modules into a single APIRouter.
Phases 1-3: auth | complaints | departments | users | analytics
"""

from fastapi import APIRouter

from app.api.v1.routes.auth import router as auth_router
from app.api.v1.routes.complaints import router as complaints_router
from app.api.v1.routes.departments import router as departments_router
from app.api.v1.routes.users import router as users_router
from app.api.v1.routes.analytics import router as analytics_router
from app.api.v1.routes.ai import router as ai_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth_router)
api_router.include_router(complaints_router)
api_router.include_router(departments_router)
api_router.include_router(users_router)
api_router.include_router(analytics_router)
api_router.include_router(ai_router)
