import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from email.utils import format_datetime, parsedate_to_datetime

import httpx

from weather_risk_lab.application.provider_errors import ProviderError, ProviderFailure


def safe_retry_after(value: str | None) -> str | None:
    if value is None or len(value) > 64 or not value.isascii():
        return None
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        return None
    value = value.strip()
    if value.isdecimal():
        seconds = value.lstrip("0") or "0"
        if len(seconds) <= 10 and int(seconds) <= 2_147_483_647:
            return seconds
        return None
    try:
        instant = parsedate_to_datetime(value)
        if instant.tzinfo is not None:
            return format_datetime(instant.astimezone(UTC), usegmt=True)
    except (TypeError, ValueError, OverflowError):
        pass
    return None


def _retry_delay(response: httpx.Response) -> float | None:
    if response.status_code == 500:
        return 1
    if response.status_code != 503:
        return None

    raw_header = response.headers.get("Retry-After", "").strip()
    if raw_header.isascii() and raw_header.isdecimal():
        seconds = raw_header.lstrip("0") or "0"
        return float(seconds) if seconds in {"0", "1", "2"} else None
    header = safe_retry_after(raw_header)
    if header is None:
        return 1
    instant = parsedate_to_datetime(header)
    delay = max(0, (instant - datetime.now(UTC)).total_seconds())
    return delay if delay <= 2 else None


def _http_error(
    response: httpx.Response, error_type: type[ProviderError]
) -> ProviderError:
    reason = ""
    try:
        payload = response.json()
        if isinstance(payload, dict) and isinstance(payload.get("reason"), str):
            reason = f" ({payload['reason']})"
    except ValueError:
        pass
    return error_type(
        f"Open-Meteo returned HTTP {response.status_code}{reason}.",
        status_code=response.status_code,
        retry_after=response.headers.get("Retry-After"),
    )


class OpenMeteoHttp:
    def __init__(
        self,
        client: httpx.AsyncClient,
        timeout: httpx.Timeout,
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._client = client
        self._timeout = timeout
        self._sleep = sleep

    async def get(
        self, url: str, params: dict[str, str | float], error_type: type[ProviderError]
    ) -> httpx.Response:
        for attempt in range(2):
            try:
                response = await self._client.get(
                    url, params=params, timeout=self._timeout, follow_redirects=False
                )
            except (httpx.ConnectError, httpx.TimeoutException) as error:
                if attempt == 0:
                    await self._sleep(1)
                    continue
                failure = (
                    ProviderFailure.TIMEOUT
                    if isinstance(error, httpx.TimeoutException)
                    else ProviderFailure.CONNECTION
                )
                raise error_type(
                    f"Open-Meteo request failed ({type(error).__name__}): {error}",
                    failure=failure,
                ) from error
            except httpx.RequestError as error:
                raise error_type(
                    f"Open-Meteo request failed ({type(error).__name__}): {error}",
                    failure=ProviderFailure.CONNECTION,
                ) from error

            if response.is_success:
                return response
            delay = _retry_delay(response) if attempt == 0 else None
            if delay is not None:
                await self._sleep(delay)
                continue
            raise _http_error(response, error_type)

        raise AssertionError("Each final request attempt must return or raise.")
