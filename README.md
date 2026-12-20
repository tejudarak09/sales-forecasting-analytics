# Sales Forecasting & Seasonality Analysis

A Data Analyst project that answers one business question with real
transaction data: **how strong is this retailer's seasonal pattern, and how
accurately can next-6-months revenue be forecast with simple, explainable
methods?**

Every headline number below comes from actually running `analysis.py` on the
included data. The machine-readable copy is `outputs/kpi_summary.json`, and
the same totals are reproduced independently in SQL (`sql/queries.sql`).

## Dataset

| Item | Detail |
|---|---|
| Name | Online Retail II |
| Source | UCI Machine Learning Repository, dataset 502 |
| URL | https://archive.ics.uci.edu/dataset/502/online+retail+ii |
| Download | https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip |
| DOI | https://doi.org/10.24432/C5CG6D |
| Creator / citation | Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. |
| Licence | Creative Commons Attribution 4.0 International (CC BY 4.0) — https://creativecommons.org/licenses/by/4.0/ |
| What it is | All invoice lines of a UK-based, non-store online retailer selling all-occasion giftware; many customers are wholesalers |
| Period | 1 Dec 2009 – 9 Dec 2011 |
| Raw rows | 1,067,371 invoice lines, 8 columns (Invoice, StockCode, Description, Quantity, InvoiceDate, Price, Customer ID, Country) |
| File in this repo | `data/online_retail_ii_raw.csv` in the project zip — the two workbook sheets ("Year 2009-2010", "Year 2010-2011") combined into one CSV, values unchanged. The ~91 MB raw file is not stored in the GitHub repo; see `data/README.md` to recreate it from UCI |

This is **real data, not synthetic**. No login or Kaggle account is needed to
download it from UCI.

## Cleaning rules (applied identically in Python and SQL)

1. Drop cancellations: `Invoice` starting with `C` — 19,494 rows removed.
2. Drop `Quantity <= 0` — 3,457 further rows removed.
3. Drop `Price <= 0` — 2,750 further rows removed.
4. Revenue per line = `Quantity × Price` (GBP).

Result: **1,041,670 clean rows**, £20,972,594.57 clean revenue across all dates.
Exact duplicate rows (34,335) were **kept**, because identical invoice lines
can be genuine split lines; this is listed as a limitation below.

**Complete months only for modelling.** December 2011 is partial (data ends
9 Dec 2011; 25,112 clean rows, £638,810.68). It is reported for transparency
but excluded from the monthly series, so the model uses exactly **24 complete
months: Dec 2009 – Nov 2011**.

## Methods

1. **Aggregation** — revenue, orders, units, customers and average order value
   by calendar month (`outputs/monthly_sales.csv`) and by week starting Monday
   (`outputs/weekly_sales.csv`, 103 weeks; the Christmas week of 28 Dec 2009
   has no transactions and is absent).
2. **Decomposition** — classical multiplicative decomposition: a centred
   12-month moving average estimates trend; revenue ÷ trend, averaged by
   calendar month and normalised to average 1.00, gives the seasonal index
   (`outputs/decomposition.csv`, `outputs/seasonal_indices.csv`).
3. **Backtest (honest holdout)** — train on the first 18 complete months,
   predict the last 6 (Jun–Nov 2011), compare three explainable models:
   - *Seasonal naive*: same month last year.
   - *Trend + month OLS*: linear trend + calendar-month dummy variables,
     fitted by ordinary least squares (`numpy.linalg.lstsq`).
   - *Holt linear trend*: double exponential smoothing with no seasonality;
     alpha/beta grid-searched on the training window only
     (chosen alpha = 0.9, beta = 0.2).
   Scored with MAPE, MAE and RMSE (`outputs/model_scores.csv`,
   `outputs/backtest_predictions.csv`).
4. **Forecast** — the winning model is refitted on all 24 complete months and
   forecast 6 months ahead (Dec 2011 – May 2012), with a rough band of
   ±1.96 × backtest RMSE (`outputs/forecast_next_6_months.csv`).

No statsmodels, no black-box ML: pandas + NumPy + Matplotlib only, fully
deterministic.

## Findings (from the actual run)

- **Scale:** £20,333,783.89 revenue over the 24 complete months, from 39,258
  orders and 11,106,056 units. Average month = **£847,241.00**.
- **Growth is modest:** first 12 months £9,867,039.37 vs second 12 months
  £10,466,744.51, i.e. **+6.08%** year over year. Seasonality is far bigger
  than trend.
- **Peak and trough:** peak month **Nov 2011, £1,509,496.33**; trough month
  **Feb 2011, £523,631.89**. November was the top month in both years
  (Nov 2010: £1,470,272.48) — wholesalers stock up before Christmas.
- **Seasonal indices** (1.00 = average month): November **1.76**, December
  **1.50**, October **1.39**, September **1.09**; weakest are February
  **0.62**, April **0.62**, July **0.76**, January **0.82**. In plain words,
  a typical November is about 76% above an average month, and February about
  38% below.
- **December shape:** Dec 2010 revenue was £1,262,598.79 from only 1,559
  orders — average order value **£809.88**, the highest of any month. Fewer,
  much larger wholesale orders, not more customers.
- **Geography (SQL Q7):** the United Kingdom is **84.97%** of complete-month
  revenue (£17,278,355.69); next are EIRE (3.23%) and Netherlands (2.67%).
- **Backtest, Jun–Nov 2011 holdout:**

  | Model | MAPE | MAE (GBP) | RMSE (GBP) |
  |---|---:|---:|---:|
  | **Trend + month OLS (selected)** | **3.90%** | **37,739.98** | **46,559.53** |
  | Seasonal naive | 5.85% | 53,971.18 | 68,658.56 |
  | Holt linear trend (no seasonality) | 23.77% | 294,345.56 | 421,848.74 |

  Lesson: ignoring seasonality (Holt) is catastrophic here — it predicts a
  flat ~£670k–£730k while actual November revenue is £1,509,496.33. Even the
  simplest seasonal method (same month last year) gets 5.85% MAPE.
- **Forecast, Dec 2011 – May 2012 (trend + month OLS refit on 24 months):**

  | Month | Forecast revenue (GBP) |
  |---|---:|
  | Dec 2011 | 1,119,105.42 |
  | Jan 2012 | 746,999.67 |
  | Feb 2012 | 613,448.96 |
  | Mar 2012 | 850,567.89 |
  | Apr 2012 | 684,631.95 |
  | May 2012 | 790,160.58 |
  | **6-month total** | **4,804,914.47** |

  Rough band: ±£91,256.68 per month (±1.96 × backtest RMSE £46,559.53).
  Note the Dec 2011 forecast is for a **full** December; the partial actual
  in the data (1–9 Dec, £638,810.68) must not be compared with it directly.

## Recommendations

1. **Plan stock, staffing and cash flow around the Sep–Dec ramp**, not the
   annual average: October–November run 39–76% above an average month.
   Ordering to the £847,241 average would stock out in November.
2. **Use the seasonal forecast, not a trend-only forecast**, for budgeting.
   On the holdout, trend-only error (23.77% MAPE) was about 6× the
   trend + month model (3.90%).
3. **Treat February–April as the promotional / maintenance window**: demand
   is structurally 11–38% below average, so discounts and system changes
   cost least then.
4. **Protect the wholesale December order flow**: December revenue depends on
   a small number of very large orders (AOV £809.88 in Dec 2010), so account
   management for top wholesale buyers matters more than broad marketing.
5. **Re-forecast monthly and track MAPE** as each new month lands; if MAPE
   drifts above ~6% (the seasonal-naive level), the model is no longer
   beating the simplest baseline and should be refitted or replaced.

## Limitations (say these out loud in an interview)

- **Only 24 complete months = 2 seasonal cycles.** Each seasonal index rests
  on very little evidence: the centred trend exists for exactly 12 months
  (Jun 2010 – May 2011), so each calendar month contributes **one**
  ratio-to-trend value to its index. Indices are indicative, not precise.
- **OLS has 13 parameters** (intercept, trend, 11 month dummies) fitted on
  18 training months in the backtest and 24 in the final fit — real
  overfitting risk, which is exactly why the holdout comparison against
  seasonal naive matters.
- **One retailer, 2009–2011, UK giftware, many wholesalers.** The pattern
  (November peak) fits that business; do not generalise the numbers to
  today's market or other sectors.
- **Exact duplicates kept** (34,335 rows). If some are data errors rather
  than split lines, revenue is slightly overstated.
- **No external drivers** (price changes, promotions, marketing, holidays,
  stock-outs) are in the data, so the model cannot explain *why* a month
  moved — e.g. April 2011 was 21.09% below April 2010.
- **Forecast band is rough**: ±1.96 × backtest RMSE assumes future errors
  look like holdout errors; it is not a calibrated prediction interval.
- Cancellations/returns are excluded, so this is **gross invoiced sales**,
  not net revenue after returns.

## How to run

Windows 11, no Docker: see `RUN_ON_WINDOWS.md` for exact commands.
Short version (any OS):

```bash
pip install -r requirements.txt
python analysis.py            # regenerates outputs/ and images/
python sql/load_to_sqlite.py  # loads CSV into SQLite, runs sql/queries.sql
```

`analysis.py` reads the 91 MB raw CSV, so a run takes roughly a minute.
SQL Q1/Q3 must match `raw_rows` (1,067,371), `clean_rows` (1,041,670) and
`revenue_complete_months_gbp` (20,333,783.89) in `outputs/kpi_summary.json`.

## Project structure

```
sales-forecasting-analytics/
├── README.md                  <- this file
├── analysis.py                <- cleaning, aggregation, decomposition,
│                                 backtest, forecast, charts
├── requirements.txt
├── RUN_ON_WINDOWS.md          <- exact Windows 11 commands
├── INTERVIEW_QA.md            <- 12 interview Q&A, short speak-ready answers
├── data/
│   ├── README.md                  <- how to recreate the raw CSV from UCI
│   └── online_retail_ii_raw.csv   <- real UCI data (CC BY 4.0), in zip, not in GitHub repo (~91 MB)
├── sql/
│   ├── queries.sql            <- 8 SQLite queries
│   └── load_to_sqlite.py      <- load CSV -> SQLite, run + check queries
├── outputs/
│   ├── kpi_summary.json       <- every headline number, machine-readable
│   ├── monthly_sales.csv
│   ├── weekly_sales.csv
│   ├── decomposition.csv
│   ├── seasonal_indices.csv
│   ├── backtest_predictions.csv
│   ├── model_scores.csv
│   ├── forecast_next_6_months.csv
│   └── sql_check_results.csv  <- written by sql/load_to_sqlite.py
├── images/
│   ├── 01_monthly_revenue_forecast.png
│   ├── 02_seasonal_indices.png
│   ├── 03_backtest_actual_vs_predicted.png
│   └── 04_weekly_revenue.png
└── powerbi/
    ├── DAX_MEASURES.md        <- measures to paste into Power BI Desktop
    └── PBIX_BUILD_GUIDE.md    <- click-by-click build steps (no fake .pbix)
```

## Attribution

Data: Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning
Repository. https://doi.org/10.24432/C5CG6D — licensed CC BY 4.0.
Changes made here: the two workbook sheets were combined into one CSV;
cleaning, aggregation and modelling were applied as documented above.
The original author and UCI do not endorse this project.
