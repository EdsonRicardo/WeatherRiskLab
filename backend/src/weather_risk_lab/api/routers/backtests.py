from fastapi import APIRouter, Request

from weather_risk_lab.application.backtesting import run_backtest_with_history
from weather_risk_lab.domain.weather import WeatherVariable

from ..dependencies import WeatherProvider, weather_operation
from ..errors import responses_for
from ..schemas.backtests import BacktestRequest, BacktestResponse
from ..validation import validate_weather_query

router = APIRouter(prefix="/backtests", tags=["Backtests"])


@router.post(
    "",
    description="Evaluate the policy over complete historical calendar years.",
    responses=responses_for(400, 413, 422, 500, 502, 503, 504),
)
async def create_backtest(
    request: Request, payload: BacktestRequest, provider: WeatherProvider
) -> BacktestResponse:
    validate_weather_query(
        payload.location.to_domain(),
        payload.coverage_start,
        payload.coverage_end,
        WeatherVariable(payload.trigger.variable),
        backtesting=True,
    )
    policy = payload.to_domain()
    async with weather_operation(request):
        run = await run_backtest_with_history(policy, provider)
        return BacktestResponse.from_run(run)
