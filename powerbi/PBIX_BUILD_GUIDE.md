# Power BI — PBIX build guide

Build the dashboard yourself in Power BI Desktop (free, Windows 11).
This repo deliberately contains **no .pbix file** — a dashboard you built
click by click is one you can explain in an interview; a downloaded one is
not. Allow about 30–45 minutes the first time.

Before you start: run `python analysis.py` once (see `RUN_ON_WINDOWS.md`)
so `outputs/` contains fresh CSVs.

## 1. Import the data

1. Open Power BI Desktop → **Get data → Text/CSV**.
2. Import each of these from the project's `outputs` folder, one at a time:
   `monthly_sales.csv`, `weekly_sales.csv`, `seasonal_indices.csv`,
   `forecast_next_6_months.csv`, `backtest_predictions.csv`,
   `model_scores.csv`.
3. In the Navigator, click **Transform Data** for the first file and check
   types in Power Query:
   - `month`, `week_start` → **Date**
   - `revenue_gbp`, `avg_order_value_gbp`, forecast/backtest money columns
     → **Decimal Number**
   - `orders`, `units`, `customers`, `lines`, `calendar_month`
     → **Whole Number**
   - `seasonal_index`, `mape_pct`, `mae_gbp`, `rmse_gbp` → **Decimal Number**
4. Click **Close & Apply**.
5. Rename two tables in the Fields pane (right-click → Rename):
   `forecast_next_6_months` → `forecast`,
   `backtest_predictions` → `backtest`.
   The DAX in `DAX_MEASURES.md` expects these names.

## 2. Calendar table and relationships

1. **Modeling → New table**, paste the `Calendar` DAX from
   `DAX_MEASURES.md`, press Enter.
2. **Table tools → Mark as date table**, choose `Date`.
3. Select `Calendar[Month Name]` → **Column tools → Sort by column →
   Month Number**. Do the same for `seasonal_indices[month_name]`
   sorted by `calendar_month`.
4. Open **Model view** and drag to create relationships (single direction,
   Calendar on the "one" side):
   - `Calendar[Date]` → `monthly_sales[month]`
   - `Calendar[Date]` → `forecast[month]`
   - `Calendar[Date]` → `backtest[month]`
5. Leave `weekly_sales`, `seasonal_indices` and `model_scores`
   unconnected — they are standalone summary tables.

## 3. Add the measures

1. Right-click `monthly_sales` in the Fields pane → **New measure**.
2. Paste each measure from `DAX_MEASURES.md` one at a time
   (core, time-intelligence, seasonality, forecast, backtest sections).
3. Format as you go: revenue measures as currency `£#,##0`,
   `Revenue MoM %` / `Revenue YoY %` as Percentage (1 decimal).
   MAPE measures are already in percent units — see the warning in
   `DAX_MEASURES.md`.

## 4. Page 1 — "Seasonality & Forecast" (main page)

Add these visuals (Insert → visual type, then drag fields):

1. **Cards row** (Card visual × 4): `Total Revenue`, `Avg Monthly Revenue`,
   `Peak Month Revenue`, `Best Model MAPE %`.
   Check: £20,333,783.89 · £847,241.00 · £1,509,496.33 · 3.90.
2. **Line chart — monthly revenue + forecast.**
   - Axis: `Calendar[Year Month]` (or `monthly_sales[month]`, continuous).
   - Values: `Total Revenue` and `Forecast Revenue`.
   - Title: "Monthly revenue (Dec 2009–Nov 2011) and 6-month forecast".
   - The forecast line starts Dec 2011; add a text box noting
     "Dec 2011 forecast is for a full month; source data ends 9 Dec 2011."
3. **Bar chart — seasonal index by month.**
   - Axis: `seasonal_indices[month_name]` (Jan → Dec after sorting).
   - Values: `Seasonal Index`.
   - Add a constant line at 1.0 (Analytics pane → Constant line → 1).
   - Title: "Seasonal index (1.00 = average month)".
   - November bar must read about 1.76, February about 0.62.
4. **Table — forecast detail.**
   - Columns: `forecast[month]`, `Forecast Revenue`,
     `Forecast Lower Band`, `Forecast Upper Band`.
   - Grand total of Forecast Revenue must be £4,804,914.47.
5. **Slicer**: `Calendar[Year]` (list style) so a viewer can isolate
   2010 vs 2011 on the line chart.

## 5. Page 2 — "Backtest: can we trust the forecast?"

1. **Line chart — actual vs predicted, Jun–Nov 2011.**
   - Axis: `backtest[month]`.
   - Values: `Backtest Actual`, `Backtest Predicted (Selected Model)`,
     plus `SUM(backtest[pred_seasonal_naive])` and
     `SUM(backtest[pred_holt_linear])` as extra lines if you want the
     full comparison (rename them in the visual to "Seasonal naive"
     and "Holt (no seasonality)").
   - The Holt line staying flat near £670k–£730k while actual November
     hits £1,509,496.33 is the story of this page — say so in a text box.
2. **Table — model scores.** Columns: `model_scores[model]`,
   `mape_pct`, `mae_gbp`, `rmse_gbp`, sorted by `mape_pct` ascending.
   Expected order: trend_month_ols 3.90, seasonal_naive 5.85,
   holt_linear 23.77.
3. **Text box — method in 3 lines:** "Trained on first 18 complete months,
   tested on last 6 (Jun–Nov 2011). Lowest MAPE wins. Winner refitted on
   all 24 months for the forecast."

## 6. Page 3 (optional) — "Weekly view"

1. **Line chart**: axis `weekly_sales[week_start]`,
   values `SUM(weekly_sales[revenue_gbp])` and
   `AVERAGE(weekly_sales[revenue_4w_ma])`.
2. Note in a text box that the Christmas week of 28 Dec 2009 has no
   transactions, and the first/last weeks are partial at the window edges.

## 7. Polish and save

1. Page titles, axis titles with units (GBP), data labels only where they
   help (seasonal bars yes, monthly line no).
2. One accent colour for actuals, a contrasting dashed-look colour for
   forecast; keep it consistent across pages.
3. **File → Save as** → `sales-forecasting-analytics.pbix` in the project
   folder. That file is yours; it is not committed to this repo.
4. Final check against `outputs/kpi_summary.json`: total revenue, peak
   month, seasonal indices, MAPEs and forecast total on your pages must
   match the JSON exactly. If a card disagrees, the usual cause is a
   slicer left active or a column summarised as Average instead of Sum.

## Interview tip

Be ready to answer: "Why is there no .pbix in the repo?" — "Because I
wanted the repo to contain only reproducible inputs: the data, the Python
that generates every number, the SQL that cross-checks it, and the DAX.
The .pbix is a presentation layer I can rebuild from the guide in
30 minutes, and every number in it traces back to kpi_summary.json."
