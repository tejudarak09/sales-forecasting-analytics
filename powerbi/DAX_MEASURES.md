# Power BI — DAX measures

Paste these into Power BI Desktop after importing the CSVs in `outputs/`
(see `PBIX_BUILD_GUIDE.md` for the full click-by-click build).
There is intentionally **no .pbix file in this repo** — you build it
yourself from these measures so every visual is yours to explain.

## Tables expected in the model

| Table (rename the imported CSV to this) | Source file |
|---|---|
| `monthly_sales` | `outputs/monthly_sales.csv` |
| `weekly_sales` | `outputs/weekly_sales.csv` |
| `seasonal_indices` | `outputs/seasonal_indices.csv` |
| `forecast` | `outputs/forecast_next_6_months.csv` |
| `backtest` | `outputs/backtest_predictions.csv` |
| `model_scores` | `outputs/model_scores.csv` |
| `Calendar` | created with the DAX below |

Column names below match the CSV headers exactly. Set `monthly_sales[month]`,
`weekly_sales[week_start]`, `forecast[month]` and `backtest[month]` to
**Date** type, and money columns to **Decimal number**.

## Calendar table (Modeling → New table)

```dax
Calendar =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2009, 12, 1 ), DATE ( 2012, 5, 31 ) ),
    "Year", YEAR ( [Date] ),
    "Month Number", MONTH ( [Date] ),
    "Month Name", FORMAT ( [Date], "mmm" ),
    "Year Month", FORMAT ( [Date], "yyyy-mm" )
)
```

Then create relationships: `Calendar[Date]` → `monthly_sales[month]`,
`Calendar[Date]` → `forecast[month]`, `Calendar[Date]` → `backtest[month]`
(single direction, Calendar filters the others). Mark `Calendar` as the
date table (Table tools → Mark as date table → `Date`).
Sort `Calendar[Month Name]` by `Calendar[Month Number]`.

## Core measures (on monthly_sales unless stated)

```dax
Total Revenue =
SUM ( monthly_sales[revenue_gbp] )

Total Orders =
SUM ( monthly_sales[orders] )

Total Units =
SUM ( monthly_sales[units] )

Avg Monthly Revenue =
AVERAGEX ( monthly_sales, monthly_sales[revenue_gbp] )

Avg Order Value =
DIVIDE ( [Total Revenue], [Total Orders] )

Peak Month Revenue =
MAX ( monthly_sales[revenue_gbp] )

Trough Month Revenue =
MIN ( monthly_sales[revenue_gbp] )
```

Expected check values (24 complete months, Dec 2009 – Nov 2011):
Total Revenue = £20,333,783.89 · Total Orders = 39,258 ·
Avg Monthly Revenue = £847,241.00 · Peak = £1,509,496.33 (Nov 2011) ·
Trough = £523,631.89 (Feb 2011).

## Time intelligence

```dax
Revenue Prev Month =
CALCULATE ( [Total Revenue], DATEADD ( Calendar[Date], -1, MONTH ) )

Revenue MoM % =
DIVIDE ( [Total Revenue] - [Revenue Prev Month], [Revenue Prev Month] )

Revenue Same Month Prev Year =
CALCULATE ( [Total Revenue], DATEADD ( Calendar[Date], -12, MONTH ) )

Revenue YoY % =
DIVIDE (
    [Total Revenue] - [Revenue Same Month Prev Year],
    [Revenue Same Month Prev Year]
)

Revenue 3M Moving Avg =
CALCULATE (
    [Avg Monthly Revenue],
    DATESINPERIOD ( Calendar[Date], MAX ( Calendar[Date] ), -3, MONTH )
)
```

Format the `%` measures as Percentage with 1 decimal place.
Sanity check: Nov 2011 YoY should read about **+2.7%**; Dec 2010 YoY about
**+52.9%** (matches `revenue_yoy_pct` in `monthly_sales.csv`).

## Seasonality measures (on seasonal_indices)

```dax
Seasonal Index =
AVERAGE ( seasonal_indices[seasonal_index] )

Seasonal Uplift % =
[Seasonal Index] - 1

Strongest Seasonal Index =
MAX ( seasonal_indices[seasonal_index] )

Weakest Seasonal Index =
MIN ( seasonal_indices[seasonal_index] )
```

Expected: strongest = **1.7573** (November), weakest = **0.6159** (February).
Sort `seasonal_indices[month_name]` by `seasonal_indices[calendar_month]`
so the bar chart runs Jan → Dec.

## Forecast measures (on forecast)

```dax
Forecast Revenue =
SUM ( forecast[forecast_revenue_gbp] )

Forecast Lower Band =
SUM ( forecast[lower_band_gbp] )

Forecast Upper Band =
SUM ( forecast[upper_band_gbp] )

Forecast Band Width =
[Forecast Upper Band] - [Forecast Lower Band]
```

Expected: Forecast Revenue over Dec 2011 – May 2012 = **£4,804,914.47**.
The band is ±£91,256.68 per month (±1.96 × backtest RMSE) — label it
"rough band" on the visual, not "confidence interval".

## Backtest / model-quality measures

```dax
Best Model MAPE % =
MIN ( model_scores[mape_pct] )

Seasonal Naive MAPE % =
CALCULATE (
    MIN ( model_scores[mape_pct] ),
    model_scores[model] = "seasonal_naive"
)

Holt MAPE % =
CALCULATE (
    MIN ( model_scores[mape_pct] ),
    model_scores[model] = "holt_linear"
)

Backtest Actual =
SUM ( backtest[actual_revenue_gbp] )

Backtest Predicted (Selected Model) =
SUM ( backtest[pred_trend_month_ols] )

Backtest Abs % Error =
AVERAGE ( backtest[abs_pct_error_trend_month_ols] )
```

Expected: Best Model MAPE = **3.90** (trend + month OLS),
Seasonal Naive MAPE = **5.85**, Holt MAPE = **23.77**.
These are already percentages (3.90 means 3.90%) — format as a number with
2 decimals and put "%" in the visual title, or divide by 100 and format as
Percentage. Do not do both.

## Formatting notes

- Currency: format revenue measures as `£#,##0` (whole pounds on cards,
  2 decimals in tables if you want to match the CSVs exactly).
- Never summarise `month` columns (set "Don't summarize").
- Hide the raw ID-like columns (`calendar_month`, `lines`) from report view
  if they clutter the field list, but keep them for sorting.
