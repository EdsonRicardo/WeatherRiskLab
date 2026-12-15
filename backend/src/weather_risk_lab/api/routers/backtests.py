from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from weather_risk_lab.application.backtesting import run_backtest_with_history
from weather_risk_lab.domain.weather import WeatherVariable

from ..dependencies import WeatherProvider, reject_repeated_query, weather_operation
from ..errors import responses_for
from ..schemas.backtests import (
    BacktestParams,
    BacktestRequest,
    BacktestResponse,
    BacktestWithWeatherHistoryResponse,
)
from ..validation import prepare_weather_query, validate_weather_query

router = APIRouter(prefix="/backtests", tags=["Backtests"])


@router.post(
    "",
    description="Evaluate the policy over complete historical calendar years.",
    dependencies=[Depends(reject_repeated_query)],
    responses=responses_for(400, 413, 422, 500, 502, 503, 504),
)
async def create_backtest(
    request: Request,
    payload: BacktestRequest,
    params: Annotated[BacktestParams, Query()],
    provider: WeatherProvider,
) -> BacktestWithWeatherHistoryResponse | BacktestResponse:
    query = validate_weather_query(
        payload.location.to_domain(),
        payload.coverage_start,
        payload.coverage_end,
        WeatherVariable(payload.trigger.variable),
        backtesting=True,
    )
    policy = payload.to_domain()
    async with weather_operation(request):
        query = await prepare_weather_query(query)
        run = await run_backtest_with_history(policy, provider, query=query)
        if params.include_weather_history:
            return BacktestWithWeatherHistoryResponse.from_run(run)
        return BacktestResponse.from_run(run)
