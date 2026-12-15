from datetime import date
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, Field

from weather_risk_lab.application.weather_history import (
    WeatherHistory,
    WeatherHistoryQuery,
)

from .common import (
    CivilDate,
    LocationName,
    LocationResponse,
    RequestModel,
    TimezoneName,
    WeatherVariableName,
)


class WeatherHistoryParams(RequestModel):
    name: LocationName
    latitude: Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
    longitude: Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
    timezone: TimezoneName
    start_date: CivilDate
    end_date: CivilDate
    variable: WeatherVariableName = "daily_precipitation"


class WeatherQueryResponse(BaseModel):
    location: LocationResponse
    start_date: date
    end_date: date
    variable: WeatherVariableName

    @classmethod
    def from_query(cls, query: WeatherHistoryQuery) -> "WeatherQueryResponse":
        return cls(
            location=LocationResponse.from_domain(query.location),
            start_date=query.start_date,
            end_date=query.end_date,
            variable=query.variable.value,
        )


class WeatherObservationResponse(BaseModel):
    date: date
    value: Annotated[float, Field(ge=0, allow_inf_nan=False)]


class WeatherSourceResponse(BaseModel):
    provider: str
    endpoint: str
    requested_model: str
    confirmed_model: str | None
    requested_variable: str
    confirmed_unit: str
    requested_cell_selection: str
    requested_timezone: str
    requested_time_format: str
    utc_start_date: date
    utc_end_date: date
    grid_latitude: float
    grid_longitude: float
    response_timezone: str
    utc_offset_seconds: int
    timezone_abbreviation: str | None
    elevation_m: float | None
    retrieved_at: AwareDatetime


class WeatherProvenanceResponse(BaseModel):
    aggregation_method: str
    hourly_observation_count: int
    timezone_database_version: str | None
    sources: list[WeatherSourceResponse]

    @classmethod
    def from_history(cls, history: WeatherHistory) -> "WeatherProvenanceResponse":
        return cls(
            aggregation_method=history.aggregation_method,
            hourly_observation_count=history.hourly_observation_count,
            timezone_database_version=history.timezone_database_version,
            sources=[
                WeatherSourceResponse.model_validate(source, from_attributes=True)
                for source in history.sources
            ],
        )


class WeatherHistoryResponse(BaseModel):
    query: WeatherQueryResponse
    unit: str
    observations: list[WeatherObservationResponse]
    provenance: WeatherProvenanceResponse

    @classmethod
    def from_history(cls, history: WeatherHistory) -> "WeatherHistoryResponse":
        return cls(
            query=WeatherQueryResponse.from_query(history.query),
            unit=history.query.variable.unit,
            observations=[
                WeatherObservationResponse(date=item.date, value=item.value)
                for item in history.observations
            ],
            provenance=WeatherProvenanceResponse.from_history(history),
        )
