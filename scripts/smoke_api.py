import json
import sys
from time import perf_counter

import httpx
from pydantic import ValidationError

from weather_risk_lab.api.errors import ErrorResponse
from weather_risk_lab.api.schemas.backtests import LONDON_REQUEST, BacktestResponse

BACKTEST_URL = "http://127.0.0.1:8000/api/v1/backtests"


def main() -> int:
    started = perf_counter()
    try:
        with httpx.Client(
            timeout=80, follow_redirects=False, trust_env=False
        ) as client:
            response = client.post(BACKTEST_URL, json=LONDON_REQUEST)
    except httpx.RequestError as error:
        print(
            f"Request failed after {perf_counter() - started:.2f} seconds. {error}",
            file=sys.stderr,
        )
        return 1

    elapsed = perf_counter() - started
    if response.status_code != 200:
        print(f"HTTP {response.status_code} in {elapsed:.3f} seconds.", file=sys.stderr)
        try:
            error = ErrorResponse.model_validate_json(response.content).error
        except ValidationError:
            print(
                "The response does not match the API error contract.", file=sys.stderr
            )
        else:
            print(
                f"Valid error response. {error.code}: {error.message}", file=sys.stderr
            )
        return 1

    try:
        result = BacktestResponse.model_validate_json(response.content)
    except ValidationError as error:
        print(
            f"HTTP 200 in {elapsed:.3f} seconds. "
            f"The response failed contract validation ({error.error_count()} issues).",
            file=sys.stderr,
        )
        return 1

    years = [item.year for item in result.annual_results]
    if years != list(range(2000, 2025)) or result.metrics.total_observations != 9132:
        print(
            f"HTTP 200 in {elapsed:.3f} seconds. Unexpected London coverage.",
            file=sys.stderr,
        )
        return 1

    print(
        json.dumps(
            {
                "http_status": response.status_code,
                "contract_validation": "passed",
                "elapsed_seconds": elapsed,
                **result.model_dump(mode="json"),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
