import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from weather_risk_lab.application.provider_errors import ProviderError, ProviderFailure
from weather_risk_lab.application.weather_history import WeatherHistoryInputError
from weather_risk_lab.infrastructure.open_meteo_http import safe_retry_after

logger = logging.getLogger(__name__)
MAX_BACKTEST_BODY = 16 * 1024


class ErrorDetail(BaseModel):
    field: str
    code: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail]


class ErrorResponse(BaseModel):
    error: ErrorBody


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code


def error_response(
    status: int,
    code: str,
    message: str,
    *,
    details: list[ErrorDetail] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorBody(code=code, message=message, details=details or [])
    )
    return JSONResponse(body.model_dump(), status_code=status, headers=headers)


PROVIDER_ERRORS = {
    ProviderFailure.CONNECTION: (
        502,
        "upstream_connection",
        "Could not connect to the data provider.",
    ),
    ProviderFailure.TIMEOUT: (504, "upstream_timeout", "The data provider timed out."),
    ProviderFailure.RATE_LIMIT: (
        503,
        "upstream_rate_limited",
        "The data provider is rate limited.",
    ),
    ProviderFailure.INVALID_DATA: (
        502,
        "upstream_invalid_data",
        "The data provider returned invalid or incomplete data.",
    ),
    ProviderFailure.UNAVAILABLE: (
        502,
        "upstream_unavailable",
        "The data provider could not complete the request.",
    ),
}

ERROR_DESCRIPTIONS = {
    400: "Malformed JSON or ambiguous query parameters",
    413: "Request body exceeds 16 KiB",
    422: "Invalid or unsupported request parameters",
    500: "Unexpected internal failure",
    502: "Upstream connection failure, invalid data or unavailable response",
    503: "Provider rate limit or local capacity exhaustion",
    504: "Provider timeout or operation deadline",
}


def responses_for(*statuses: int) -> dict:
    return {
        status: {"model": ErrorResponse, "description": ERROR_DESCRIPTIONS[status]}
        for status in statuses
    }


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def request_validation(
        _: Request, error: RequestValidationError
    ) -> JSONResponse:
        errors = error.errors()
        if any(item["type"] == "json_invalid" for item in errors):
            return error_response(
                400, "malformed_json", "Request body must contain valid JSON."
            )
        details = [
            ErrorDetail(
                field=".".join(str(part) for part in item["loc"]),
                code=item["type"],
                message=item["msg"],
            )
            for item in errors
        ]
        code = (
            "unsupported_parameter"
            if any(item["type"] == "literal_error" for item in errors)
            else "validation_error"
        )
        return error_response(422, code, "Request validation failed.", details=details)

    @app.exception_handler(ApiError)
    async def api_error(_: Request, error: ApiError) -> JSONResponse:
        return error_response(error.status, error.code, str(error))

    @app.exception_handler(WeatherHistoryInputError)
    async def history_input_error(
        _: Request, error: WeatherHistoryInputError
    ) -> JSONResponse:
        return error_response(422, "invalid_weather_period", str(error))

    @app.exception_handler(ProviderError)
    async def provider_error(request: Request, error: ProviderError) -> JSONResponse:
        status, code, message = PROVIDER_ERRORS[error.failure]
        logger.warning(
            "%s for %s (provider status %s)", code, request.url.path, error.status_code
        )
        retry_after = safe_retry_after(error.retry_after)
        headers = (
            {"Retry-After": retry_after}
            if error.status_code in {429, 503} and retry_after is not None
            else None
        )
        return error_response(status, code, message, headers=headers)

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, error: HTTPException) -> JSONResponse:
        code, message = {
            400: ("malformed_json", "Request body must contain valid JSON."),
            404: ("not_found", "The requested resource was not found."),
            405: ("method_not_allowed", "The method is not allowed for this resource."),
        }.get(error.status_code, ("http_error", "The request could not be completed."))
        return error_response(error.status_code, code, message, headers=error.headers)


class ApiBoundaryMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith("/api/v1/"):
            await self.app(scope, receive, send)
            return

        response_started = False

        async def track_response(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            if (
                scope["method"] == "POST"
                and scope["path"].rstrip("/") == "/api/v1/backtests"
            ):
                limited_receive = await self._bounded_body(receive)
                if limited_receive is None:
                    response = error_response(
                        413, "body_too_large", "Request body exceeds 16 KiB."
                    )
                    await response(scope, receive, track_response)
                    return
                receive = limited_receive
            await self.app(scope, receive, track_response)
        except Exception:
            if response_started:
                raise
            logger.exception("Unexpected API failure in %s", scope["path"])
            response = error_response(
                500, "internal_error", "An unexpected internal error occurred."
            )
            await response(scope, receive, track_response)

    @staticmethod
    async def _bounded_body(receive: Receive) -> Receive | None:
        body = bytearray()
        disconnected = False
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                disconnected = True
                break
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > MAX_BACKTEST_BODY:
                return None
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        first = True

        async def replay() -> Message:
            nonlocal first
            if disconnected:
                return {"type": "http.disconnect"}
            if first:
                first = False
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        return replay
