from dataclasses import replace
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from weather_risk_lab.application.weather_history import WeatherHistoryQuery
from weather_risk_lab.domain.weather import Location, WeatherVariable
from weather_risk_lab.infrastructure.local_precipitation import (
    prepare_civil_days,
)
from weather_risk_lab.infrastructure.open_meteo import FIRST_DATA_DATE

from .errors import ApiError

MAX_WEATHER_DAYS = 9_150
MAX_BACKTEST_YEARS = 25


def validate_weather_query(
    location: Location,
    start: date,
    end: date,
    variable: WeatherVariable,
    *,
    backtesting: bool = False,
) -> WeatherHistoryQuery:
    if start > end:
        raise ApiError(
            422, "invalid_period", "Start date must be on or before end date."
        )

    if backtesting:
        if (start.month, start.day) != (1, 1) or (end.month, end.day) != (12, 31):
            raise ApiError(
                422,
                "invalid_backtest_period",
                "Backtesting requires complete calendar years.",
            )
        if end.year - start.year + 1 > MAX_BACKTEST_YEARS:
            raise ApiError(
                422, "period_too_long", "Backtests may span at most 25 calendar years."
            )
    elif (end - start).days + 1 > MAX_WEATHER_DAYS:
        raise ApiError(
            422, "period_too_long", "Weather history may span at most 9150 days."
        )

    try:
        timezone = ZoneInfo(location.timezone)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ApiError(
            422, "invalid_timezone", "Use a supported IANA timezone."
        ) from error

    if end >= datetime.now(UTC).astimezone(timezone).date():
        raise ApiError(
            422, "invalid_period", "End date must precede the current local date."
        )
    return WeatherHistoryQuery(location, start, end, variable)


async def prepare_weather_query(query: WeatherHistoryQuery) -> WeatherHistoryQuery:
    plan = await prepare_civil_days(query, ZoneInfo(query.location.timezone))
    if plan.first_hour_end.date() < FIRST_DATA_DATE:
        raise ApiError(
            422, "invalid_period", "Requested UTC hours precede the ERA5 archive."
        )
    return replace(query, civil_day_plan=plan)
