import {
  LONDON_REFERENCE_POLICY,
  type BacktestResponse,
  type Gbp,
} from "../api/contracts";

// Synthetic data for frontend tests.
function gbp(amount: string): Gbp {
  return { amount, currency: "GBP" };
}

export const SYNTHETIC_BACKTEST: BacktestResponse = {
  policy: {
    ...LONDON_REFERENCE_POLICY,
    trigger: { ...LONDON_REFERENCE_POLICY.trigger, unit: "mm" },
  },
  annual_results: [
    {
      year: 2000,
      observed_days: 366,
      triggered_days: 2,
      positive_payable_days: 1,
      gross_payout: gbp("20000.00"),
      actual_payout: gbp("10000.01"),
      annual_coverage_limit: gbp("100000.00"),
      coverage_exhausted: false,
    },
    {
      year: 2001,
      observed_days: 365,
      triggered_days: 300,
      positive_payable_days: 10,
      gross_payout: gbp("3000000.00"),
      actual_payout: gbp("100000.00"),
      annual_coverage_limit: gbp("100000.00"),
      coverage_exhausted: true,
    },
  ],
  metrics: {
    years_analyzed: 2,
    total_observations: 731,
    total_triggered_days: 302,
    total_positive_payable_days: 11,
    total_gross_payout: gbp("3020000.00"),
    total_actual_payout: gbp("110000.01"),
    expected_annual_loss: gbp("55000.005"),
    historical_burn_rate: "0.55000005",
    annual_trigger_probability: "1",
    maximum_annual_payout: gbp("100000.00"),
    years_with_exhausted_coverage: 1,
    annual_coverage_exhaustion_frequency: "0.5",
    empirical_return_period: "1",
  },
  provenance: {
    hourly_observation_count: 17544,
    timezone_database_version: "2026f",
    aggregation_method: "local_civil_day_from_utc_hour_ending_precipitation",
    sources: [
      {
        provider: "Open-Meteo",
        endpoint: "https://archive-api.open-meteo.com/v1/archive",
        requested_model: "era5",
        confirmed_model: null,
        requested_variable: "precipitation",
        confirmed_unit: "mm",
        requested_cell_selection: "land",
        requested_timezone: "GMT",
        requested_time_format: "iso8601",
        utc_start_date: "2000-01-01",
        utc_end_date: "2001-12-31",
        grid_latitude: 51.5,
        grid_longitude: -0.25,
        response_timezone: "GMT",
        utc_offset_seconds: 0,
        timezone_abbreviation: "GMT",
        elevation_m: null,
        retrieved_at: "2025-01-01T10:00:00Z",
      },
    ],
  },
  weather_history: {
    unit: "mm",
    observations: [
      { date: "2000-01-01", value: 20 },
      { date: "2000-01-02", value: 20.01 },
      { date: "2000-01-03", value: 182.3 },
    ],
  },
};
