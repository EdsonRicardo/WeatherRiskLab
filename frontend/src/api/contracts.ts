export type Location = Readonly<{
  name: string;
  latitude: number;
  longitude: number;
  timezone: string;
}>;

export type LocationMatch = Readonly<{
  location: Location;
  provider_location_id: number;
  country: string | null;
  country_code: string | null;
  admin1: string | null;
  admin2: string | null;
  admin3: string | null;
  admin4: string | null;
}>;

export type Gbp = Readonly<{ amount: string; currency: "GBP" }>;
export type Trigger = Readonly<{
  variable: "daily_precipitation";
  operator: "greater_than";
  threshold: number;
}>;
export type PolicyRequest = Readonly<{
  location: Location;
  coverage_start: string;
  coverage_end: string;
  trigger: Trigger;
  payout: Gbp & Readonly<{ strategy: "binary" }>;
  annual_coverage_limit: Gbp;
}>;
export type EffectivePolicy = PolicyRequest & {
  readonly trigger: Trigger & Readonly<{ unit: "mm" }>;
};

export type AnnualResult = Readonly<{
  year: number;
  observed_days: number;
  triggered_days: number;
  positive_payable_days: number;
  gross_payout: Gbp;
  actual_payout: Gbp;
  annual_coverage_limit: Gbp;
  coverage_exhausted: boolean;
}>;

export type HistoricalMetrics = Readonly<{
  years_analyzed: number;
  total_observations: number;
  total_triggered_days: number;
  total_positive_payable_days: number;
  total_gross_payout: Gbp;
  total_actual_payout: Gbp;
  expected_annual_loss: Gbp;
  historical_burn_rate: string;
  annual_trigger_probability: string;
  maximum_annual_payout: Gbp;
  years_with_exhausted_coverage: number;
  annual_coverage_exhaustion_frequency: string;
  empirical_return_period: string | null;
}>;

export type WeatherSource = Readonly<{
  provider: string;
  endpoint: string;
  requested_model: string;
  confirmed_model: string | null;
  requested_variable: string;
  confirmed_unit: string;
  requested_cell_selection: string;
  requested_timezone: string;
  requested_time_format: string;
  utc_start_date: string;
  utc_end_date: string;
  grid_latitude: number;
  grid_longitude: number;
  response_timezone: string;
  utc_offset_seconds: number;
  timezone_abbreviation: string | null;
  elevation_m: number | null;
  retrieved_at: string;
}>;

export type WeatherProvenance = Readonly<{
  aggregation_method: string;
  hourly_observation_count: number;
  timezone_database_version: string | null;
  sources: readonly WeatherSource[];
}>;

export type DailyObservation = Readonly<{ date: string; value: number }>;
export type DailyWeatherHistory = Readonly<{
  unit: "mm";
  observations: readonly DailyObservation[];
}>;

export type BacktestResponse = Readonly<{
  policy: EffectivePolicy;
  annual_results: readonly AnnualResult[];
  metrics: HistoricalMetrics;
  provenance: WeatherProvenance;
  weather_history?: DailyWeatherHistory;
}>;

export type ApiErrorDetail = Readonly<{
  field: string;
  code: string;
  message: string;
}>;

export const LONDON_REFERENCE_POLICY: PolicyRequest = {
  location: {
    name: "London, United Kingdom",
    latitude: 51.5074,
    longitude: -0.1278,
    timezone: "Europe/London",
  },
  coverage_start: "2000-01-01",
  coverage_end: "2024-12-31",
  trigger: {
    variable: "daily_precipitation",
    operator: "greater_than",
    threshold: 20,
  },
  payout: { strategy: "binary", amount: "10000.00", currency: "GBP" },
  annual_coverage_limit: { amount: "100000.00", currency: "GBP" },
};
