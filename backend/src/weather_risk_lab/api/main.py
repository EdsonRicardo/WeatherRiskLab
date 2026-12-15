import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from weather_risk_lab.infrastructure.open_meteo import OpenMeteoWeatherProvider
from weather_risk_lab.infrastructure.open_meteo_geocoding import (
    OpenMeteoGeocodingProvider,
)

from .dependencies import OperationLimits
from .errors import ApiBoundaryMiddleware, register_error_handlers
from .routers import backtests, health, locations, weather


def _http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        limits=httpx.Limits(max_connections=8, max_keepalive_connections=4)
    )


def create_app(
    *,
    client_factory: Callable[[], httpx.AsyncClient] = _http_client,
    limits: OperationLimits = OperationLimits(),
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        async with client_factory() as client:
            application.state.weather_provider = OpenMeteoWeatherProvider(client)
            application.state.geocoding_provider = OpenMeteoGeocodingProvider(client)
            application.state.operation_limits = limits
            application.state.weather_capacity = asyncio.Semaphore(
                limits.weather_capacity
            )
            yield

    application = FastAPI(
        title="Weather Risk Lab",
        version="0.1.0",
        description="Weather risk analysis and historical insurance backtesting.",
        lifespan=lifespan,
    )
    register_error_handlers(application)
    application.add_middleware(ApiBoundaryMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=["Retry-After"],
    )
    for router in (health.router, locations.router, weather.router, backtests.router):
        application.include_router(router, prefix="/api/v1")
    return application


app = create_app()
