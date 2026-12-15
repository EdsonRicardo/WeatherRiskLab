from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from weather_risk_lab.application.geocoding import GeocodingQuery

from ..dependencies import Geocoding, operation_deadline, reject_repeated_query
from ..errors import responses_for
from ..schemas.locations import (
    LocationMatchResponse,
    LocationSearchParams,
    LocationSearchResponse,
)

router = APIRouter(prefix="/locations", tags=["Locations"])


@router.get(
    "/search",
    description="Find matching locations by place name or postal code.",
    dependencies=[Depends(reject_repeated_query)],
    responses=responses_for(400, 422, 500, 502, 503, 504),
)
async def search_locations(
    request: Request,
    params: Annotated[LocationSearchParams, Query()],
    provider: Geocoding,
) -> LocationSearchResponse:
    query = GeocodingQuery(params.q, params.limit, params.country_code)
    async with operation_deadline(
        request.app.state.operation_limits.geocoding_deadline
    ):
        matches = await provider.search(query)
        return LocationSearchResponse(
            results=[LocationMatchResponse.from_match(match) for match in matches]
        )
