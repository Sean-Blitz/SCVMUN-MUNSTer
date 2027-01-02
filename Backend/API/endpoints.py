"""
Router aggregation for the SCVMUN Platform API.

Each module under Endpoints/ owns one URL namespace (/auth, /delegate, /advisor,
/chair, /admin). They are collected here so main.py only has to import one object,
and so the full route surface can be read in one place.
"""

from fastapi import APIRouter

from API.Endpoints import (
    admin,
    advisors,
    announcements,
    authorization,
    chairs,
    conference,
    delegates,
    program,
    status,
    telemetry,
    waivers,
)

api_router = APIRouter()

api_router.include_router(authorization.router)
api_router.include_router(delegates.router)
api_router.include_router(advisors.router)
api_router.include_router(chairs.router)
api_router.include_router(admin.router)
api_router.include_router(conference.router)
api_router.include_router(program.router)
api_router.include_router(program.admin_router)
api_router.include_router(status.router)
api_router.include_router(announcements.router)
api_router.include_router(announcements.admin_router)
api_router.include_router(waivers.router)
api_router.include_router(waivers.admin_router)
api_router.include_router(telemetry.router)
