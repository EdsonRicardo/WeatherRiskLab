# Glossary

| Term | Definition |
| --- | --- |
| Parametric insurance | Coverage with payouts determined by a predefined measured parameter and trigger. |
| Trigger | Condition that qualifies a daily observation for a payout. |
| Binary payout | A fixed gross payout when a trigger is met and zero otherwise. |
| Local civil date | Calendar date at the insured location after any timestamp has been normalized to its timezone. |
| Hour-ending accumulation | Precipitation total for the hour ending at the stated UTC timestamp. |
| ERA5 reanalysis | A gridded reconstruction of historical atmospheric conditions that combines observations and a weather model. |
| Weather provenance | Source and aggregation metadata connecting a weather series or backtest to the data used. |
| Provider grid coordinates | Coordinates returned by the weather provider for the grid cell used to generate the series. |
| Annual coverage state | Local calendar year and the amount already paid for the policy in that year, supplied by the caller. |
| Remaining annual coverage | Annual coverage limit minus the amount already paid for the policy in that year. |
| Daily gross payout | Contractual payout for a single observation before applying the remaining annual coverage. |
| Daily payable amount | Amount payable for a single observation after applying the remaining annual coverage. |
| Annual gross payout | Sum of triggered daily payouts in the calendar year before applying the coverage limit. |
| Annual coverage limit | Maximum amount payable under the policy in one calendar year. |
| Annual capped payout | Annual gross payout after applying the coverage limit. |
| Complete year | Local calendar year with one valid observation for every date. |
| Historical expected annual loss | Mean annual capped payout across complete historical years. |
| Historical burn rate | Historical expected annual loss divided by the annual coverage limit. |
| Annual trigger probability | Share of complete historical years with one or more triggered days. |
| Maximum annual payout | Highest annual capped payout among complete historical years. |
| Positive payment day | Local date whose payable amount is greater than zero after application of the coverage limit. |
| Annual coverage exhaustion frequency | Share of analyzed years whose actual payout equals the annual coverage limit. |
| Empirical return period | Analyzed years divided by the number of years with at least one trigger, expressed in years. |
| Backtesting | Applying policy rules to historical observations to calculate hypothetical payouts. |
