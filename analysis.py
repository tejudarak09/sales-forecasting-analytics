"""
Sales Forecasting & Seasonality Analysis
Dataset: UCI Online Retail II (Chen, 2012), CC BY 4.0.
Source: https://archive.ics.uci.edu/dataset/502/online+retail+ii
DOI: https://doi.org/10.24432/C5CG6D

Method (all explainable, no black box):
  1. Clean invoice lines (drop cancellations, quantity <= 0, price <= 0).
  2. Aggregate revenue to complete calendar months (Dec 2009 - Nov 2011).
     December 2011 is partial (data ends 9 Dec 2011) so it is excluded
     from the monthly series and from model training.
  3. Classical decomposition: centred 12-month moving average = trend,
     ratio-to-moving-average averaged by calendar month = seasonal index.
  4. Backtest on a 6-month holdout (Jun-Nov 2011) comparing three models:
       - Seasonal naive      : same month last year
       - Trend + month OLS   : linear trend + calendar-month dummies (numpy lstsq)
       - Holt linear trend   : double exponential smoothing, alpha/beta grid-searched
                               on the training window only (no seasonality)
     Scored with MAPE / MAE / RMSE. Lowest MAPE wins.
  5. Refit the winning model on all 24 complete months and forecast the
     next 6 months (Dec 2011 - May 2012), with a rough band of
     +/- 1.96 x backtest RMSE.

Run:  python analysis.py
Outputs regenerate into outputs/ and images/. Deterministic: no randomness.
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
DATA_FILE = BASE / "data" / "online_retail_ii_raw.csv"
OUT = BASE / "outputs"
IMG = BASE / "images"

HOLDOUT_MONTHS = 6
FORECAST_MONTHS = 6


# --------------------------------------------------------------------------
# Cleaning
# --------------------------------------------------------------------------
def load_and_clean():
    df = pd.read_csv(
        DATA_FILE,
        dtype={"Invoice": str, "StockCode": str, "Description": str, "Country": str},
        parse_dates=["InvoiceDate"],
    )
    stats = {"raw_rows": int(len(df))}
    stats["date_min"] = str(df["InvoiceDate"].min().date())
    stats["date_max"] = str(df["InvoiceDate"].max().date())
    stats["exact_duplicate_rows"] = int(df.duplicated().sum())

    is_cancel = df["Invoice"].str.startswith("C", na=False)
    stats["cancellation_rows"] = int(is_cancel.sum())
    df = df[~is_cancel].copy()

    bad_qty = df["Quantity"] <= 0
    stats["nonpositive_quantity_rows"] = int(bad_qty.sum())
    df = df[~bad_qty].copy()

    bad_price = df["Price"] <= 0
    stats["nonpositive_price_rows"] = int(bad_price.sum())
    df = df[~bad_price].copy()

    df["Revenue"] = df["Quantity"] * df["Price"]
    stats["clean_rows"] = int(len(df))
    stats["clean_revenue_all_dates_gbp"] = round(float(df["Revenue"].sum()), 2)
    return df, stats


# --------------------------------------------------------------------------
# Aggregation
# --------------------------------------------------------------------------
def monthly_series(df):
    """Complete calendar months only: Dec 2009 .. Nov 2011 (24 months)."""
    start = pd.Timestamp("2009-12-01")
    end = pd.Timestamp("2011-11-30 23:59:59")
    d = df[(df["InvoiceDate"] >= start) & (df["InvoiceDate"] <= end)].copy()
    d["month"] = d["InvoiceDate"].dt.to_period("M").dt.to_timestamp()
    g = d.groupby("month").agg(
        revenue_gbp=("Revenue", "sum"),
        orders=("Invoice", "nunique"),
        units=("Quantity", "sum"),
        customers=("Customer ID", "nunique"),
        lines=("Invoice", "size"),
    ).reset_index()
    g["avg_order_value_gbp"] = g["revenue_gbp"] / g["orders"]
    g["revenue_3m_ma"] = g["revenue_gbp"].rolling(3, center=True).mean()
    g["revenue_mom_pct"] = g["revenue_gbp"].pct_change() * 100
    g["revenue_yoy_pct"] = g["revenue_gbp"].pct_change(12) * 100
    return g


def weekly_series(df):
    # Same complete-month window as the monthly series (first/last weeks
    # are therefore partial weeks at the window edges).
    start = pd.Timestamp("2009-12-01")
    end = pd.Timestamp("2011-11-30 23:59:59")
    d = df[(df["InvoiceDate"] >= start) & (df["InvoiceDate"] <= end)].copy()
    d["week_start"] = d["InvoiceDate"].dt.to_period("W").apply(lambda p: p.start_time)
    g = d.groupby("week_start").agg(
        revenue_gbp=("Revenue", "sum"),
        orders=("Invoice", "nunique"),
        units=("Quantity", "sum"),
    ).reset_index()
    g["revenue_4w_ma"] = g["revenue_gbp"].rolling(4).mean()
    return g


# --------------------------------------------------------------------------
# Decomposition: centred 12-MA trend + ratio-to-MA seasonal indices
# --------------------------------------------------------------------------
def decomposition(monthly):
    y = monthly["revenue_gbp"].to_numpy(dtype=float)
    # 12-month moving average, then centre it by averaging adjacent values.
    ma12 = pd.Series(y).rolling(12).mean().to_numpy()
    trend = np.full(len(y), np.nan)
    # ma12[i] averages months i-11..i (centre i-5.5); averaging ma12[i] with
    # ma12[i+1] centres the trend on month i-5, so trend[6] uses ma12[11],[12].
    trend[6:len(y) - 6] = (ma12[11:len(y) - 1] + ma12[12:len(y)]) / 2.0
    ratio = y / trend
    months = monthly["month"].dt.month.to_numpy()
    seasonal = {}
    for m in range(1, 13):
        vals = ratio[(months == m) & ~np.isnan(ratio)]
        seasonal[m] = float(np.mean(vals)) if len(vals) else 1.0
    # Normalise so the 12 indices average to 1.0.
    mean_idx = np.mean(list(seasonal.values()))
    seasonal = {m: v / mean_idx for m, v in seasonal.items()}

    out = monthly[["month", "revenue_gbp"]].copy()
    out["trend_centred_12m_ma"] = trend
    out["seasonal_index"] = [seasonal[m] for m in months]
    out["deseasonalised_revenue"] = out["revenue_gbp"] / out["seasonal_index"]
    # With 24 months the centred trend exists for exactly 12 months
    # (Jun 2010-May 2011), so each calendar month contributes ONE
    # ratio-to-trend value to its seasonal index. Reported as-is.
    out["ratio_to_trend"] = ratio
    return out, seasonal


# --------------------------------------------------------------------------
# Models
# --------------------------------------------------------------------------
def design_matrix(t, calendar_months):
    """Intercept + linear trend + 11 month dummies (January = baseline)."""
    cols = [np.ones(len(t)), t.astype(float)]
    for m in range(2, 13):
        cols.append((calendar_months == m).astype(float))
    return np.column_stack(cols)


def fit_ols(y, calendar_months):
    t = np.arange(len(y))
    X = design_matrix(t, calendar_months)
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    return coef


def predict_ols(coef, t_values, calendar_months):
    X = design_matrix(np.asarray(t_values), np.asarray(calendar_months))
    return X @ coef


def fit_holt(y):
    """Grid-search alpha/beta on one-step-ahead SSE inside the training window."""
    best = None
    for alpha in np.arange(0.1, 1.0, 0.1):
        for beta in np.arange(0.0, 0.6, 0.1):
            level, trend = y[0], y[1] - y[0]
            sse = 0.0
            for i in range(1, len(y)):
                pred = level + trend
                sse += (y[i] - pred) ** 2
                prev_level = level
                level = alpha * y[i] + (1 - alpha) * (level + trend)
                trend = beta * (level - prev_level) + (1 - beta) * trend
            if best is None or sse < best[0]:
                best = (sse, alpha, beta, level, trend)
    _, alpha, beta, level, trend = best
    return {"alpha": round(float(alpha), 2), "beta": round(float(beta), 2),
            "level": float(level), "trend": float(trend)}


def predict_holt(model, horizon):
    h = np.arange(1, horizon + 1)
    return model["level"] + h * model["trend"]


def metrics(actual, predicted):
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    err = actual - predicted
    return {
        "mape_pct": round(float(np.mean(np.abs(err / actual)) * 100), 2),
        "mae_gbp": round(float(np.mean(np.abs(err))), 2),
        "rmse_gbp": round(float(np.sqrt(np.mean(err ** 2))), 2),
    }


def backtest(monthly):
    y = monthly["revenue_gbp"].to_numpy(dtype=float)
    months = monthly["month"].dt.month.to_numpy()
    split = len(y) - HOLDOUT_MONTHS
    y_train, y_test = y[:split], y[split:]

    preds = {}
    # Seasonal naive: same calendar month, previous year.
    preds["seasonal_naive"] = y[split - 12: len(y) - 12]
    # Trend + month dummies OLS.
    coef = fit_ols(y_train, months[:split])
    preds["trend_month_ols"] = predict_ols(
        coef, np.arange(split, len(y)), months[split:])
    # Holt linear trend (no seasonality).
    holt = fit_holt(y_train)
    preds["holt_linear"] = predict_holt(holt, HOLDOUT_MONTHS)

    scores = {name: metrics(y_test, p) for name, p in preds.items()}
    best = min(scores, key=lambda k: scores[k]["mape_pct"])

    bt = pd.DataFrame({
        "month": monthly["month"].iloc[split:].to_numpy(),
        "actual_revenue_gbp": y_test,
    })
    for name, p in preds.items():
        bt[f"pred_{name}"] = np.round(p, 2)
    bt[f"abs_pct_error_{best}"] = (
        (bt["actual_revenue_gbp"] - bt[f"pred_{best}"]).abs()
        / bt["actual_revenue_gbp"] * 100
    ).round(2)
    return bt, scores, best, holt


def forecast(monthly, best_model, backtest_rmse):
    y = monthly["revenue_gbp"].to_numpy(dtype=float)
    months = monthly["month"].dt.month.to_numpy()
    future_months = pd.date_range(
        monthly["month"].iloc[-1] + pd.offsets.MonthBegin(1),
        periods=FORECAST_MONTHS, freq="MS")
    future_cal = future_months.month.to_numpy()

    if best_model == "seasonal_naive":
        preds = y[-12: -12 + FORECAST_MONTHS]
    elif best_model == "trend_month_ols":
        coef = fit_ols(y, months)
        preds = predict_ols(coef, np.arange(len(y), len(y) + FORECAST_MONTHS),
                            future_cal)
    else:  # holt_linear
        preds = predict_holt(fit_holt(y), FORECAST_MONTHS)

    band = 1.96 * backtest_rmse
    return pd.DataFrame({
        "month": future_months,
        "model": best_model,
        "forecast_revenue_gbp": np.round(preds, 2),
        "lower_band_gbp": np.round(np.maximum(preds - band, 0), 2),
        "upper_band_gbp": np.round(preds + band, 2),
    })


# --------------------------------------------------------------------------
# Charts
# --------------------------------------------------------------------------
def save_charts(monthly, weekly, decomp, seasonal, bt, fc, best_model):
    plt.rcParams.update({"figure.dpi": 150, "axes.titlesize": 12,
                         "axes.labelsize": 10})
    gbp = mticker.FuncFormatter(lambda v, _: f"£{v/1000:,.0f}k")

    # 1. Monthly revenue, 3m moving average, forecast
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.plot(monthly["month"], monthly["revenue_gbp"], marker="o", ms=3,
            label="Monthly revenue (complete months)")
    ax.plot(monthly["month"], monthly["revenue_3m_ma"], lw=2,
            label="3-month moving average")
    ax.plot(fc["month"], fc["forecast_revenue_gbp"], marker="s", ms=4,
            ls="--", color="darkorange",
            label=f"Forecast next {FORECAST_MONTHS} months ({best_model})")
    ax.fill_between(fc["month"], fc["lower_band_gbp"], fc["upper_band_gbp"],
                    color="darkorange", alpha=0.15,
                    label="Rough band (±1.96 × backtest RMSE)")
    ax.yaxis.set_major_formatter(gbp)
    ax.set_title("Monthly revenue and 6-month forecast")
    ax.set_ylabel("Revenue (GBP)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.autofmt_xdate(rotation=30)
    fig.tight_layout()
    fig.savefig(IMG / "01_monthly_revenue_forecast.png")
    plt.close(fig)

    # 2. Seasonal indices
    names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
             "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    vals = [seasonal[m] for m in range(1, 13)]
    fig, ax = plt.subplots(figsize=(9, 4.4))
    colors = ["seagreen" if v >= 1 else "indianred" for v in vals]
    ax.bar(names, vals, color=colors)
    ax.axhline(1.0, color="black", lw=1)
    for i, v in enumerate(vals):
        ax.text(i, v + 0.02, f"{v:.2f}", ha="center", fontsize=8)
    ax.set_ylim(0, max(vals) * 1.18)
    ax.set_title("Seasonal index by calendar month (1.00 = average month)")
    ax.set_ylabel("Seasonal index")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(IMG / "02_seasonal_indices.png")
    plt.close(fig)

    # 3. Backtest: actual vs three models
    fig, ax = plt.subplots(figsize=(9, 4.6))
    ax.plot(bt["month"], bt["actual_revenue_gbp"], marker="o", lw=2.5,
            color="black", label="Actual")
    for col in [c for c in bt.columns if c.startswith("pred_")]:
        ax.plot(bt["month"], bt[col], marker="o", ms=4, ls="--",
                label=col.replace("pred_", ""))
    ax.yaxis.set_major_formatter(gbp)
    ax.set_title(f"Backtest holdout: last {HOLDOUT_MONTHS} complete months")
    ax.set_ylabel("Revenue (GBP)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.autofmt_xdate(rotation=30)
    fig.tight_layout()
    fig.savefig(IMG / "03_backtest_actual_vs_predicted.png")
    plt.close(fig)

    # 4. Weekly revenue + 4-week moving average
    fig, ax = plt.subplots(figsize=(10, 4.4))
    ax.plot(weekly["week_start"], weekly["revenue_gbp"], lw=0.8, alpha=0.6,
            label="Weekly revenue")
    ax.plot(weekly["week_start"], weekly["revenue_4w_ma"], lw=2,
            label="4-week moving average")
    ax.yaxis.set_major_formatter(gbp)
    ax.set_title("Weekly revenue (weeks starting Monday)")
    ax.set_ylabel("Revenue (GBP)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.autofmt_xdate(rotation=30)
    fig.tight_layout()
    fig.savefig(IMG / "04_weekly_revenue.png")
    plt.close(fig)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    OUT.mkdir(exist_ok=True)
    IMG.mkdir(exist_ok=True)

    df, stats = load_and_clean()
    monthly = monthly_series(df)
    weekly = weekly_series(df)
    decomp, seasonal = decomposition(monthly)
    bt, scores, best_model, holt_train = backtest(monthly)
    fc = forecast(monthly, best_model, scores[best_model]["rmse_gbp"])

    # Partial December 2011, reported for transparency, never modelled.
    dec_partial = df[df["InvoiceDate"] >= "2011-12-01"]

    peak = monthly.loc[monthly["revenue_gbp"].idxmax()]
    trough = monthly.loc[monthly["revenue_gbp"].idxmin()]
    first12 = monthly.iloc[:12]["revenue_gbp"].sum()
    second12 = monthly.iloc[12:]["revenue_gbp"].sum()
    best_season_month = max(seasonal, key=seasonal.get)
    worst_season_month = min(seasonal, key=seasonal.get)
    month_names = {1: "January", 2: "February", 3: "March", 4: "April",
                   5: "May", 6: "June", 7: "July", 8: "August",
                   9: "September", 10: "October", 11: "November", 12: "December"}

    kpi = {
        "dataset": "UCI Online Retail II (Chen, 2012), CC BY 4.0",
        "source_url": "https://archive.ics.uci.edu/dataset/502/online+retail+ii",
        "doi": "https://doi.org/10.24432/C5CG6D",
        **stats,
        "complete_months": int(len(monthly)),
        "complete_months_range": (
            f"{monthly['month'].min().date()} to {monthly['month'].max().date()}"),
        "revenue_complete_months_gbp": round(float(monthly["revenue_gbp"].sum()), 2),
        "orders_complete_months": int(monthly["orders"].sum()),
        "units_complete_months": int(monthly["units"].sum()),
        "avg_monthly_revenue_gbp": round(float(monthly["revenue_gbp"].mean()), 2),
        "peak_month": str(peak["month"].date()),
        "peak_month_revenue_gbp": round(float(peak["revenue_gbp"]), 2),
        "trough_month": str(trough["month"].date()),
        "trough_month_revenue_gbp": round(float(trough["revenue_gbp"]), 2),
        "first_12m_revenue_gbp": round(float(first12), 2),
        "second_12m_revenue_gbp": round(float(second12), 2),
        "second_vs_first_12m_pct": round(float((second12 / first12 - 1) * 100), 2),
        "seasonal_indices": {month_names[m]: round(seasonal[m], 4)
                             for m in range(1, 13)},
        "strongest_seasonal_month": month_names[best_season_month],
        "strongest_seasonal_index": round(seasonal[best_season_month], 4),
        "weakest_seasonal_month": month_names[worst_season_month],
        "weakest_seasonal_index": round(seasonal[worst_season_month], 4),
        "partial_dec_2011_clean_rows": int(len(dec_partial)),
        "partial_dec_2011_revenue_gbp": round(float(dec_partial["Revenue"].sum()), 2),
        "backtest_holdout_months": HOLDOUT_MONTHS,
        "backtest_scores": scores,
        "holt_train_params": {"alpha": holt_train["alpha"],
                              "beta": holt_train["beta"]},
        "selected_model": best_model,
        "forecast": [
            {"month": str(r.month.date()),
             "forecast_revenue_gbp": float(r.forecast_revenue_gbp),
             "lower_band_gbp": float(r.lower_band_gbp),
             "upper_band_gbp": float(r.upper_band_gbp)}
            for r in fc.itertuples()
        ],
        "forecast_total_6m_gbp": round(float(fc["forecast_revenue_gbp"].sum()), 2),
    }

    monthly_out = monthly.copy()
    monthly_out["month"] = monthly_out["month"].dt.date
    monthly_out.to_csv(OUT / "monthly_sales.csv", index=False, float_format="%.2f")

    weekly_out = weekly.copy()
    weekly_out["week_start"] = weekly_out["week_start"].dt.date
    weekly_out.to_csv(OUT / "weekly_sales.csv", index=False, float_format="%.2f")

    decomp_out = decomp.copy()
    decomp_out["month"] = decomp_out["month"].dt.date
    decomp_out.to_csv(OUT / "decomposition.csv", index=False, float_format="%.4f")

    pd.DataFrame(
        [{"calendar_month": m, "month_name": month_names[m],
          "seasonal_index": round(seasonal[m], 4)} for m in range(1, 13)]
    ).to_csv(OUT / "seasonal_indices.csv", index=False)

    bt_out = bt.copy()
    bt_out["month"] = pd.to_datetime(bt_out["month"]).dt.date
    bt_out.to_csv(OUT / "backtest_predictions.csv", index=False, float_format="%.2f")

    pd.DataFrame(
        [{"model": name, **scores[name]} for name in scores]
    ).sort_values("mape_pct").to_csv(OUT / "model_scores.csv", index=False)

    fc_out = fc.copy()
    fc_out["month"] = fc_out["month"].dt.date
    fc_out.to_csv(OUT / "forecast_next_6_months.csv", index=False)

    with open(OUT / "kpi_summary.json", "w", encoding="utf-8") as f:
        json.dump(kpi, f, indent=2)

    save_charts(monthly, weekly, decomp, seasonal, bt, fc, best_model)

    print(json.dumps(kpi, indent=2))
    print("\nWrote outputs/ and images/ under", BASE)


if __name__ == "__main__":
    main()
