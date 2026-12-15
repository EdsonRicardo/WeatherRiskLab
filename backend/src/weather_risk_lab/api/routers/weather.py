from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from weather_risk_lab.domain.weather import Location, WeatherVariable

from ..dependencies import WeatherProvider, reject_repeated_query, weather_operation
from ..errors import responses_for
from ..schemas.weather import WeatherHistoryParams, WeatherHistoryResponse
from ..validation import prepare_weather_query, validate_weather_query

router = APIRouter(prefix="/weather", tags=["Weather"])


@router.get(
    "/history",
    description="Retrieve precipitation for an inclusive range of local dates.",
    dependencies=[Depends(reject_repeated_query)],
    responses=responses_for(400, 422, 500, 502, 503, 504),
)
async def weather_history(
    request: Request,
    params: Annotated[WeatherHistoryParams, Query()],
    provider: WeatherProvider,
) -> WeatherHistoryResponse:
    query = validate_weather_query(
        Location(params.name, params.latitude, params.longitude, params.timezone),
        params.start_date,
        params.end_date,
        WeatherVariable(params.variable),
    )
    async with weather_operation(request):
        query = await prepare_weather_query(query)
        history = await provider.fetch_history(query)
        return WeatherHistoryResponse.from_history(history)
