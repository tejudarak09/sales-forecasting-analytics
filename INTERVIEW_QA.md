# Interview Q&A — Sales Forecasting & Seasonality Analysis

Short, simple, speak-ready answers. Every number matches
`outputs/kpi_summary.json`.

**Q1. What is this project about?**
A. I took two years of real invoice data from a UK online gift retailer and
answered two questions: how seasonal is the business, and how accurately can
I forecast the next six months of revenue with simple methods.

**Q2. Where did the data come from? Is it real?**
A. Yes, real. It is the Online Retail II dataset from the UCI Machine
Learning Repository, by Daqing Chen, licensed CC BY 4.0. It has 1,067,371
invoice lines from 1 December 2009 to 9 December 2011. I combined the two
Excel sheets into one CSV and kept the values unchanged.

**Q3. How did you clean the data?**
A. Three rules: remove cancellations where the invoice number starts with C,
remove quantity less than or equal to zero, and remove price less than or
equal to zero. That removed about 25,700 rows and left 1,041,670 clean rows.
Revenue is quantity times price. I used the same rules in Python and SQL,
and both give the same totals.

**Q4. Why did you use only 24 months when the data covers more?**
A. December 2011 is incomplete — the data ends on 9 December. A partial month
would look like a sales crash, so I excluded it from modelling and used the
24 complete months, December 2009 to November 2011. I still reported the
partial December separately for transparency.

**Q5. What is a seasonal index, and what did you find?**
A. A seasonal index compares a month with an average month. One means
average. November is 1.76, so about 76% above average. February is 0.62, so
about 38% below average. I calculated it with classical decomposition: a
centred 12-month moving average for trend, then revenue divided by trend,
averaged by calendar month.

**Q6. Which models did you compare for forecasting?**
A. Three simple ones. Seasonal naive: same month last year. Trend plus month
OLS: a linear trend plus calendar-month dummy variables, fitted with NumPy
least squares. And Holt linear trend: double exponential smoothing with no
seasonality, as a control to show what happens if you ignore seasonality.

**Q7. How did you test the models honestly?**
A. With a holdout backtest. I trained on the first 18 months and predicted
the last 6 months, June to November 2011, which the models had never seen.
Then I scored them with MAPE, MAE and RMSE.

**Q8. What were the backtest results?**
A. Trend plus month OLS was best: 3.90% MAPE. Seasonal naive was 5.85%.
Holt without seasonality was 23.77% — it completely missed the November
peak. That was my main lesson: in this business, seasonality matters much
more than trend.

**Q9. Why MAPE, MAE and RMSE together?**
A. MAPE is a percentage, so it is easy to explain to business users. MAE is
the average error in pounds. RMSE punishes big misses more, which matters
because one badly missed November costs more than small misses in quiet
months. Reporting all three stops me from cherry-picking one metric.

**Q10. What is your forecast, and how sure are you?**
A. December 2011 to May 2012 totals about £4.80 million, with December at
about £1.12 million and February lowest at about £0.61 million. I show a
rough band of plus or minus about £91,000 per month, based on the backtest
RMSE. I clearly say it is a rough band, not a calibrated prediction interval.

**Q11. What are the biggest limitations?**
A. Only two years of data, so each seasonal index is based on very little
evidence — honestly, one ratio-to-trend value per calendar month. The OLS
model has 13 parameters on 24 months, so there is overfitting risk, which is
why the holdout test matters. Also it is one UK giftware retailer from
2009 to 2011 with many wholesale customers, so I would not generalise the
exact numbers to other businesses today.

**Q12. What would you do next with more time or data?**
A. First, get more years so the seasonal indices are stable. Then I would
try Holt-Winters or SARIMA and compare them on the same holdout — only keep
them if they beat 3.90% MAPE. I would also add drivers like promotions and
holidays, and forecast by product category, because total-revenue forecasts
do not tell the warehouse what to stock.
