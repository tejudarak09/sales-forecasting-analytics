-- Sales Forecasting & Seasonality Analysis -- SQLite queries
-- Table: invoice_lines (loaded from data/online_retail_ii_raw.csv by
-- sql/load_to_sqlite.py). Columns: invoice, stock_code, description,
-- quantity, invoice_date (ISO text), price, customer_id, country.
-- Cleaning rule used everywhere below, same as analysis.py:
--   invoice NOT LIKE 'C%'  (drop cancellations)
--   quantity > 0 AND price > 0
-- Revenue = quantity * price (GBP).

-- Q1. Row counts: raw vs cleaned (sanity check against kpi_summary.json)
SELECT
    COUNT(*) AS raw_rows,
    SUM(CASE WHEN invoice NOT LIKE 'C%' AND quantity > 0 AND price > 0
             THEN 1 ELSE 0 END) AS clean_rows
FROM invoice_lines;

-- Q2. Monthly revenue for complete months only (Dec 2009 - Nov 2011).
--     December 2011 is partial in the source data, so it is excluded.
SELECT
    strftime('%Y-%m', invoice_date)        AS month,
    ROUND(SUM(quantity * price), 2)        AS revenue_gbp,
    COUNT(DISTINCT invoice)                AS orders,
    SUM(quantity)                          AS units,
    ROUND(SUM(quantity * price) * 1.0
          / COUNT(DISTINCT invoice), 2)    AS avg_order_value_gbp
FROM invoice_lines
WHERE invoice NOT LIKE 'C%'
  AND quantity > 0
  AND price > 0
  AND invoice_date >= '2009-12-01'
  AND invoice_date <  '2011-12-01'
GROUP BY month
ORDER BY month;

-- Q3. Total revenue over the 24 complete months (cross-check vs Python)
SELECT ROUND(SUM(quantity * price), 2) AS revenue_complete_months_gbp
FROM invoice_lines
WHERE invoice NOT LIKE 'C%'
  AND quantity > 0
  AND price > 0
  AND invoice_date >= '2009-12-01'
  AND invoice_date <  '2011-12-01';

-- Q4. Average revenue by calendar month (raw seasonal pattern, 2 years)
SELECT
    CAST(strftime('%m', invoice_date) AS INTEGER) AS calendar_month,
    ROUND(SUM(quantity * price), 2)               AS total_revenue_gbp,
    COUNT(DISTINCT strftime('%Y-%m', invoice_date)) AS months_observed,
    ROUND(SUM(quantity * price) * 1.0
          / COUNT(DISTINCT strftime('%Y-%m', invoice_date)), 2)
                                                  AS avg_monthly_revenue_gbp
FROM invoice_lines
WHERE invoice NOT LIKE 'C%'
  AND quantity > 0
  AND price > 0
  AND invoice_date >= '2009-12-01'
  AND invoice_date <  '2011-12-01'
GROUP BY calendar_month
ORDER BY calendar_month;

-- Q5. Year-over-year revenue by month (second 12 months vs first 12)
WITH monthly AS (
    SELECT strftime('%Y-%m', invoice_date) AS month,
           SUM(quantity * price)           AS revenue_gbp
    FROM invoice_lines
    WHERE invoice NOT LIKE 'C%'
      AND quantity > 0
      AND price > 0
      AND invoice_date >= '2009-12-01'
      AND invoice_date <  '2011-12-01'
    GROUP BY month
)
SELECT
    cur.month,
    ROUND(cur.revenue_gbp, 2)  AS revenue_gbp,
    ROUND(prev.revenue_gbp, 2) AS revenue_same_month_prev_year_gbp,
    ROUND((cur.revenue_gbp / prev.revenue_gbp - 1) * 100, 2) AS yoy_pct
FROM monthly cur
JOIN monthly prev
  ON prev.month = strftime('%Y-%m', date(cur.month || '-01', '-12 months'))
ORDER BY cur.month;

-- Q6. Weekly revenue (weeks starting Monday), complete-month window only
SELECT
    date(invoice_date, 'weekday 0', '-6 days') AS week_start_monday,
    ROUND(SUM(quantity * price), 2)            AS revenue_gbp,
    COUNT(DISTINCT invoice)                    AS orders
FROM invoice_lines
WHERE invoice NOT LIKE 'C%'
  AND quantity > 0
  AND price > 0
  AND invoice_date >= '2009-12-01'
  AND invoice_date <  '2011-12-01'
GROUP BY week_start_monday
ORDER BY week_start_monday;

-- Q7. Revenue share by country, complete months (top 10)
SELECT
    country,
    ROUND(SUM(quantity * price), 2) AS revenue_gbp,
    ROUND(SUM(quantity * price) * 100.0 / SUM(SUM(quantity * price)) OVER (), 2)
                                    AS revenue_share_pct
FROM invoice_lines
WHERE invoice NOT LIKE 'C%'
  AND quantity > 0
  AND price > 0
  AND invoice_date >= '2009-12-01'
  AND invoice_date <  '2011-12-01'
GROUP BY country
ORDER BY revenue_gbp DESC
LIMIT 10;

-- Q8. Best and worst complete months
WITH monthly AS (
    SELECT strftime('%Y-%m', invoice_date) AS month,
           SUM(quantity * price)           AS revenue_gbp
    FROM invoice_lines
    WHERE invoice NOT LIKE 'C%'
      AND quantity > 0
      AND price > 0
      AND invoice_date >= '2009-12-01'
      AND invoice_date <  '2011-12-01'
    GROUP BY month
)
SELECT month, ROUND(revenue_gbp, 2) AS revenue_gbp, 'peak' AS kind
FROM monthly ORDER BY revenue_gbp DESC LIMIT 1;
