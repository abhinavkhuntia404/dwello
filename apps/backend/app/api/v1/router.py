from fastapi import APIRouter

from app.api.v1.agents import router as agents_router
from app.api.v1.automation import router as automation_router
from app.api.v1.health import router as health_router
from app.api.v1.research import router as research_router
from app.api.v1.simulations import router as simulations_router
from app.api.v1.twin import router as twin_router
from app.api.v1.weather import router as weather_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(simulations_router)
api_router.include_router(twin_router)
api_router.include_router(agents_router)
api_router.include_router(automation_router)
api_router.include_router(research_router)
api_router.include_router(weather_router)
