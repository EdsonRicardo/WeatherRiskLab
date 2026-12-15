from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from weather_risk_lab.application.backtesting import BacktestRun
from weather_risk_lab.domain.backtest import AnnualBacktestResult, HistoricalRiskMetrics
from weather_risk_lab.domain.policy import BinaryPayout, InsurancePolicy, Money
from weather_risk_lab.domain.weather import (
    ComparisonOperator,
    WeatherTrigger,
    WeatherVariable,
)

from .common import (
    CivilDate,
    DecimalString,
    EstimatedMoneyResponse,
    ExactMoneyResponse,
    LocationRequest,
    LocationResponse,
    RequestModel,
    WeatherVariableName,
    decimal_text,
)
from .weather import WeatherObservationResponse, WeatherProvenanceResponse

LONDON_REQUEST = {
    "location": {
        "name": "London, United Kingdom",
        "latitude": 51.5074,
        "longitude": -0.1278,
        "timezone": "Europe/London",
    },
    "coverage_start": "2000-01-01",
    "coverage_end": "2024-12-31",
    "trigger": {
        "variable": "daily_precipitation",
        "operator": "greater_than",
        "threshold": 20,
    },
    "payout": {"strategy": "binary", "amount": "10000.00", "currency": "GBP"},
    "annual_coverage_limit": {"amount": "100000.00", "currency": "GBP"},
}


class MoneyRequest(RequestModel):
    amount: Annotated[
        str,
        Field(
            strict=True,
            max_length=13,
            pattern=r"^(0|[1-9][0-9]{0,9})(\.[0-9]{1,2})?$",
            description="Positive GBP amount as a string, up to 1000000000.00.",
        ),
    ]
    currency: Literal["GBP"]

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: str) -> str:
        whole, _, fraction = value.partition(".")
        units = int(whole)
        pence = int(fraction or "0")
        if (units == 0 and pence == 0) or (units, pence) > (1_000_000_000, 0):
            raise ValueError("GBP amount must be between 0.01 and 1000000000.00.")
        return value

    def to_domain(self) -> Money:
        return Money(Decimal(self.amount), self.currency)


class BinaryPayoutRequest(MoneyRequest):
    strategy: Literal["binary"]


class TriggerRequest(RequestModel):
    variable: WeatherVariableName
    operator: Literal["greater_than"]
    threshold: Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]


class BacktestRequest(RequestModel):
    model_config = ConfigDict(json_schema_extra={"examples": [LONDON_REQUEST]})

    location: LocationRequest
    coverage_start: CivilDate
    coverage_end: CivilDate
    trigger: TriggerRequest
    payout: BinaryPayoutRequest
    annual_coverage_limit: MoneyRequest

    def to_domain(self) -> InsurancePolicy:
        return InsurancePolicy(
            location=self.location.to_domain(),
            trigger=WeatherTrigger(
                WeatherVariable(self.trigger.variable),
                ComparisonOperator(self.trigger.operator),
                self.trigger.threshold,
            ),
            payout=BinaryPayout(self.payout.to_domain()),
            annual_limit=self.annual_coverage_limit.to_domain(),
            coverage_start=self.coverage_start,
            coverage_end=self.coverage_end,
        )


class TriggerResponse(TriggerRequest):
    unit: Literal["mm"] = "mm"


class BinaryPayoutResponse(ExactMoneyResponse):
    strategy: Literal["binary"] = "binary"


class PolicyResponse(BaseModel):
    location: LocationResponse
    coverage_start: date
    coverage_end: date
    trigger: TriggerResponse
    payout: BinaryPayoutResponse
    annual_coverage_limit: ExactMoneyResponse

    @classmethod
    def from_policy(cls, policy: InsurancePolicy) -> "PolicyResponse":
        payment = ExactMoneyResponse.from_domain(policy.payout.amount)
        return cls(
            location=LocationResponse.from_domain(policy.location),
            coverage_start=policy.coverage_start,
            coverage_end=policy.coverage_end,
            trigger=TriggerResponse(
                variable=policy.trigger.variable.value,
                operator=policy.trigger.operator.value,
                threshold=policy.trigger.threshold,
            ),
            payout=BinaryPayoutResponse(
                amount=payment.amount, currency=payment.currency
            ),
            annual_coverage_limit=ExactMoneyResponse.from_domain(policy.annual_limit),
        )


class AnnualBacktestResponse(BaseModel):
    year: int
    observed_days: int
    triggered_days: int
    positive_payable_days: int
    gross_payout: ExactMoneyResponse
    actual_payout: ExactMoneyResponse
    annual_coverage_limit: ExactMoneyResponse
    coverage_exhausted: bool

    @classmethod
    def from_result(cls, result: AnnualBacktestResult) -> "AnnualBacktestResponse":
        return cls(
            year=result.year,
            observed_days=result.observed_days,
            triggered_days=result.triggered_days,
            positive_payable_days=result.positive_payable_days,
            gross_payout=ExactMoneyResponse.from_domain(result.gross_payout),
            actual_payout=ExactMoneyResponse.from_domain(result.actual_payout),
            annual_coverage_limit=ExactMoneyResponse.from_domain(
                result.annual_coverage_limit
            ),
            coverage_exhausted=result.coverage_exhausted,
        )


class HistoricalRiskMetricsResponse(BaseModel):
    years_analyzed: int
    total_observations: int
    total_triggered_days: int
    total_positive_payable_days: int
    total_gross_payout: ExactMoneyResponse
    total_actual_payout: ExactMoneyResponse
    expected_annual_loss: EstimatedMoneyResponse
    historical_burn_rate: DecimalString
    annual_trigger_probability: DecimalString
    maximum_annual_payout: ExactMoneyResponse
    years_with_exhausted_coverage: int
    annual_coverage_exhaustion_frequency: DecimalString
    empirical_return_period: Annotated[
        DecimalString | None, Field(description="Return period in years.")
    ]

    @classmethod
    def from_metrics(
        cls, metrics: HistoricalRiskMetrics
    ) -> "HistoricalRiskMetricsResponse":
        return cls(
            years_analyzed=metrics.years_analyzed,
            total_observations=metrics.total_observations,
            total_triggered_days=metrics.total_triggered_days,
            total_positive_payable_days=metrics.total_positive_payable_days,
            total_gross_payout=ExactMoneyResponse.from_domain(
                metrics.total_gross_payout
            ),
            total_actual_payout=ExactMoneyResponse.from_domain(
                metrics.total_actual_payout
            ),
            expected_annual_loss=EstimatedMoneyResponse(
                amount=decimal_text(metrics.expected_annual_loss),
                currency=metrics.currency,
            ),
            historical_burn_rate=decimal_text(metrics.historical_burn_rate),
            annual_trigger_probability=decimal_text(metrics.annual_trigger_probability),
            maximum_annual_payout=ExactMoneyResponse.from_domain(
                metrics.maximum_annual_payout
            ),
            years_with_exhausted_coverage=metrics.years_with_exhausted_coverage,
            annual_coverage_exhaustion_frequency=decimal_text(
                metrics.annual_coverage_exhaustion_frequency
            ),
            empirical_return_period=(
                None
                if metrics.empirical_return_period is None
                else decimal_text(metrics.empirical_return_period)
            ),
        )


class BacktestResponse(BaseModel):
    policy: PolicyResponse
    annual_results: list[AnnualBacktestResponse]
    metrics: HistoricalRiskMetricsResponse
    provenance: WeatherProvenanceResponse

    @classmethod
    def from_run(cls, run: BacktestRun) -> "BacktestResponse":
        return cls(
            policy=PolicyResponse.from_policy(run.policy),
            annual_results=[
                AnnualBacktestResponse.from_result(result)
                for result in run.result.annual_results
            ],
            metrics=HistoricalRiskMetricsResponse.from_metrics(run.result.metrics),
            provenance=WeatherProvenanceResponse.from_history(run.history),
        )


class BacktestParams(RequestModel):
    include_weather_history: Annotated[
        bool,
        Field(description="Include the daily precipitation used in this backtest."),
    ] = False


class BacktestWeatherHistoryResponse(BaseModel):
    unit: Literal["mm"]
    observations: list[WeatherObservationResponse]


class BacktestWithWeatherHistoryResponse(BacktestResponse):
    weather_history: BacktestWeatherHistoryResponse

    @classmethod
    def from_run(cls, run: BacktestRun) -> "BacktestWithWeatherHistoryResponse":
        summary = BacktestResponse.from_run(run)
        return cls(
            policy=summary.policy,
            annual_results=summary.annual_results,
            metrics=summary.metrics,
            provenance=summary.provenance,
            weather_history=BacktestWeatherHistoryResponse(
                unit=run.history.query.variable.unit,
                observations=[
                    WeatherObservationResponse(date=item.date, value=item.value)
                    for item in run.history.observations
                ],
            ),
        )
