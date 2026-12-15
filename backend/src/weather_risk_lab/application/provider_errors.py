from enum import Enum, auto


class ProviderFailure(Enum):
    CONNECTION = auto()
    TIMEOUT = auto()
    RATE_LIMIT = auto()
    INVALID_DATA = auto()
    UNAVAILABLE = auto()


class ProviderError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        failure: ProviderFailure | None = None,
        status_code: int | None = None,
        retry_after: str | None = None,
    ) -> None:
        super().__init__(message)
        if failure is None:
            if status_code == 429:
                failure = ProviderFailure.RATE_LIMIT
            elif status_code in {408, 504}:
                failure = ProviderFailure.TIMEOUT
            elif status_code is not None:
                failure = ProviderFailure.UNAVAILABLE
            else:
                failure = ProviderFailure.INVALID_DATA
        self.failure = failure
        self.status_code = status_code
        self.retry_after = retry_after
