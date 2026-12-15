import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request

from weather_risk_lab.application.geocoding import GeocodingProvider
from weather_risk_lab.application.weather_history import WeatherDataProvider

from .errors import ApiError


@dataclass(frozen=True)
class OperationLimits:
    weather_capacity: int = 4
    capacity_timeout: float = 0.25
    weather_deadline: float = 60
    geocoding_deadline: float = 12


def get_weather_provider(request: Request) -> WeatherDataProvider:
    return request.app.state.weather_provider


def get_geocoding_provider(request: Request) -> GeocodingProvider:
    return request.app.state.geocoding_provider


WeatherProvider = Annotated[WeatherDataProvider, Depends(get_weather_provider)]
Geocoding = Annotated[GeocodingProvider, Depends(get_geocoding_provider)]


def reject_repeated_query(request: Request) -> None:
    names = [name for name, _ in request.query_params.multi_items()]
    if len(names) != len(set(names)):
        raise ApiError(
            400, "ambiguous_query", "A query parameter may appear only once."
        )


@asynccontextmanager
async def operation_deadline(seconds: float) -> AsyncIterator[None]:
    loop = asyncio.get_running_loop()
    expires_at = loop.time() + seconds
    deadline = asyncio.timeout_at(expires_at)
    try:
        async with deadline:
            yield
            if loop.time() >= expires_at:
                raise ApiError(
                    504, "operation_timeout", "The operation exceeded its time budget."
                )
    except TimeoutError as error:
        if deadline.expired():
            raise ApiError(
                504, "operation_timeout", "The operation exceeded its time budget."
            ) from error
        raise


@asynccontextmanager
async def weather_operation(request: Request) -> AsyncIterator[None]:
    limits: OperationLimits = request.app.state.operation_limits
    capacity: asyncio.Semaphore = request.app.state.weather_capacity
    try:
        async with asyncio.timeout(limits.capacity_timeout):
            await capacity.acquire()
    except TimeoutError as error:
        raise ApiError(
            503, "service_busy", "All weather and backtesting capacity is in use."
        ) from error

    try:
        async with operation_deadline(limits.weather_deadline):
            yield
    finally:
        capacity.release()
