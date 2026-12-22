"""Gull & Grind – daily sales by store. Run from the repository root.

python3 forecast.py --check     Run all checks without changing either CSV.
python3 forecast.py             Check, then save both dashboard CSVs.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm


ROOT = Path(__file__).resolve().parent
KEY = ["date", "store_id"]
PLAN = KEY + ["open", "holiday", "event", "brock_session", "promo"]
PRICE_DATE = pd.Timestamp("2026-04-01")
MODEL_START = pd.Timestamp("2022-07-01")


def monthly_weather(history):
    """Count each regional weather observation once, not once per store."""
    daily = history.drop_duplicates("date").copy()
    daily["rain"] = daily["weather"].eq("rain").astype(float)
    daily["snow"] = daily["weather"].eq("snow").astype(float)
    return daily.groupby(daily["date"].dt.month).agg(
        temperature=("temp_high_c", "mean"),
        rain=("rain", "mean"),
        snow=("snow", "mean"),
    )


def predictors(rows, normals, store, opened, last_year, short_history,
               *, training=False, summer_change=0):
    """Build the explanatory variables for one location."""
    date = rows["date"]
    month = date.dt.month
    x = pd.DataFrame(index=rows.index)
    x["constant"] = 1.0
    x["promotion"] = rows["promo"]
    x["holiday"] = rows["holiday"].notna().astype(float)

    # Use the average high and the frequency of rain/snow for the month.
    for col in ["temperature", "rain", "snow"]:
        x[col] = month.map(normals[col])

    if training:
        x["temperature"] = rows["temp_high_c"].fillna(x["temperature"])
        x["rain"] = rows["weather"].eq("rain").astype(float)
        x["snow"] = rows["weather"].eq("snow").astype(float)
    else:
        x.loc[month.isin([6, 7, 8]), "temperature"] += summer_change

    groups = pd.DataFrame(index=rows.index)
    groups["weekday"] = date.dt.day_of_week
    # Blank means no festival. A festival not seen during training gets
    # no adjustment, rather than the effect of a different event.
    festivals = pd.get_dummies(rows["event"], prefix="festival", dtype=float)

    if short_history:
        # In the 2025 test, Niagara Falls has no Jan-Apr observations.
        # Group tourist seasons rather than estimating unseen month effects.
        x["peak"] = month.isin([7, 8]).astype(float)
        x["shoulder"] = month.isin([5, 6, 9, 10]).astype(float)
        x["december"] = month.eq(12).astype(float)
        # Too few wintry days to estimate a separate snow effect.
        x = x.drop(columns="snow")
    else:
        groups["month"] = month
        x["warm_degrees"] = (x["temperature"] - 15).clip(lower=0)
        # Predict first at the last historical year's level. Growth comes later.
        x["year"] = date.dt.year - last_year if training else 0.0

    if store == "S01":
        # The Downtown location saw a persistent drop in visits in fall 2024.
        x["since_fall_2024"] = date.ge("2024-09-01").astype(float)
    if store == "S04":
        groups["session"] = rows["brock_session"].fillna("break")
    if store == "S05":
        # Opening effects fade over the first few months.
        days = (date - opened).dt.days.clip(lower=0)
        x["opening_effect"] = np.exp(-days / 60)

    # Keep one reference level per category when fitting. At prediction time
    # keep all levels here, then match the exact columns used for training.
    dummy = pd.get_dummies(groups, columns=list(groups), drop_first=training,
                           dtype=float)
    return pd.concat([x, dummy, festivals], axis=1).astype(float)


def fit_store(history, normals, store, opened, last_year):
    """Fit a log-sales regression and estimate growth in customer visits."""
    train = history.loc[
        history["store_id"].eq(store)
        & history["date"].ge(MODEL_START)
        & history["open"].eq(1)
        & history["total_sales"].notna()
        & history["customers"].notna()
    ].copy()
    if train.empty or (train[["total_sales", "customers"]] <= 0).any().any():
        raise ValueError(f"{store} requires positive sales and visits on training days.")

    short_history = train["date"].dt.year.nunique() < 2
    x = predictors(train, normals, store, opened, last_year,
                   short_history, training=True)
    # For example, Brock is never open on a holiday in the supplied history.
    x = x.loc[:, x.ne(0).any()]
    if np.linalg.matrix_rank(x.to_numpy()) != x.shape[1]:
        raise ValueError(f"Redundant regression columns for {store}.")

    sales = sm.OLS(np.log(train["total_sales"]), x).fit()
    # Correct for the gap between average log sales and average dollar sales.
    correction = np.exp(sales.resid).mean()

    # Carry forward only estimated growth in visits, not past menu inflation.
    visit_factor = 1.0
    if not short_history:
        visits = sm.OLS(np.log(train["customers"]), x).fit()
        visit_factor = np.exp(visits.params["year"])

    fitted_dollars = np.exp(sales.fittedvalues) * correction
    actual = train["total_sales"]
    squared_errors = ((actual - fitted_dollars) ** 2).sum()
    dollar_r2 = 1 - squared_errors / ((actual - actual.mean()) ** 2).sum()
    return {
        "sales": sales, "columns": x.columns, "correction": correction,
        "visit_factor": visit_factor, "short": short_history,
        "opened": opened, "last_year": last_year, "dollar_r2": dollar_r2,
    }


def fit_stores(history, stores):
    # Typical weather uses all prior years, including early 2022. The sales
    # trend starts in July 2022 to avoid extrapolating the weak first half.
    normals = monthly_weather(history)
    last_year = history["date"].dt.year.max()
    models = {}
    for row in stores.itertuples():
        models[row.store_id] = fit_store(
            history, normals, row.store_id, row.opened, last_year
        )
    return models, normals


def predict(plan, models, normals, summer_change=0):
    """Use only planned fields and estimated weather, never future actuals."""
    out = plan[PLAN].copy()
    out["forecast_total_sales"] = np.nan
    for store, model in models.items():
        mask = out["store_id"].eq(store)
        days = out.loc[mask]
        x = predictors(days, normals, store, model["opened"], model["last_year"],
                       model["short"], summer_change=summer_change)
        x = x.reindex(columns=model["columns"], fill_value=0.0)
        dollars = np.exp(model["sales"].predict(x)) * model["correction"]
        out.loc[mask, "forecast_total_sales"] = dollars * model["visit_factor"]

    # The price change is applied once, not built into a second sales trend.
    out.loc[out["date"].ge(PRICE_DATE), "forecast_total_sales"] *= 1.03
    out.loc[out["open"].eq(0), "forecast_total_sales"] = 0.0
    out["forecast_total_sales"] = out["forecast_total_sales"].round(2)
    values = out["forecast_total_sales"]
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Invalid forecast. Check the calendar and model inputs.")
    return out[KEY + ["forecast_total_sales"]].sort_values(KEY).reset_index(drop=True)


def weekly_errors(actual, forecast):
    """Give every eligible store-week equal weight, regardless of its revenue."""
    days = actual[KEY + ["total_sales"]].merge(
        forecast, on=KEY, how="outer", validate="one_to_one", indicator=True
    )
    if not days["_merge"].eq("both").all():
        raise ValueError("Actual and predicted store-days do not match.")
    days["week"] = days["date"].dt.to_period("W-SUN").dt.start_time
    weekly = days.groupby(["store_id", "week"]).agg(
        actual=("total_sales", "sum"),
        predicted=("forecast_total_sales", "sum"),
        observations=("total_sales", "count"),
        days=("date", "size"),
    )
    # Missing sales are unknown, not zeros. Keep partial calendar boundary weeks.
    valid = weekly["actual"].gt(0) & weekly["observations"].eq(weekly["days"])
    weekly = weekly.loc[valid].copy()
    difference = (weekly["actual"] - weekly["predicted"]).abs()
    weekly["error_pct"] = 100 * difference / weekly["actual"]
    return weekly


def report_fit(models):
    print("Store   Training days   Log-sales R²   Dollar-scale R²")
    for store, model in models.items():
        fit = model["sales"]
        print(f"{store:5} {int(fit.nobs):15} {fit.rsquared:14.3f} {model['dollar_r2']:17.3f}")


def backtest(sales, stores, year):
    """Fit on earlier years. Exclude locations with no history at the cutoff."""
    past = sales.loc[sales["date"].dt.year < year]
    known = stores.loc[stores["store_id"].isin(past["store_id"])]
    actual = sales.loc[
        sales["date"].dt.year.eq(year) & sales["store_id"].isin(known["store_id"])
    ]
    models, normals = fit_stores(past, known)
    prediction = predict(actual[PLAN], models, normals)
    weekly = weekly_errors(actual, prediction)
    error = weekly["error_pct"].mean()
    print(f"{year} weekly error: {error:.2f}% ({len(weekly)} store-weeks, {len(known)} stores)")
    print(weekly.groupby("store_id")["error_pct"].agg(["mean", "count"]).round(2))


def check_outputs(plan, forecast, scenarios):
    expected = pd.MultiIndex.from_product(
        [pd.date_range("2026-01-01", "2026-12-31"), sorted(plan["store_id"].unique())],
        names=KEY,
    )
    if len(forecast) != 1825 or not forecast.set_index(KEY).index.equals(expected):
        raise ValueError("The forecast must cover all five stores on all 365 days.")
    if len(scenarios) != 20075 or scenarios.isna().any().any():
        raise ValueError("Incomplete weather scenarios.")
    wide = scenarios.pivot(index=KEY, columns="temperature_change", values="scenario_sales")
    base = forecast.set_index(KEY)["forecast_total_sales"]
    if not wide[0].equals(base):
        raise ValueError("The default weather scenario must equal the forecast.")
    closed = plan.set_index(KEY).loc[expected, "open"].eq(0)
    if wide.loc[closed].ne(0).any().any():
        raise ValueError("Closed days must have zero sales.")
    summer = wide.index.get_level_values("date").month.isin([6, 7, 8])
    if wide.loc[~summer].nunique(axis=1).gt(1).any():
        raise ValueError("The slider must only change June through August.")


def main(check_only=False):
    sales = pd.read_csv(ROOT / "data/gull_grind_daily_sales.csv", parse_dates=["date"])
    stores = pd.read_csv(ROOT / "data/gull_grind_stores.csv", parse_dates=["opened"])
    calendar = pd.read_csv(ROOT / "data/gull_grind_calendar_2026.csv", parse_dates=["date"])

    if check_only:
        print("Earlier check — Niagara Falls had no sales history before 2024.")
        backtest(sales, stores, 2024)
    print("Main check — fitted using pre-2025 history only")
    backtest(sales, stores, 2025)

    print("\n2026 forecast — refitted through December 2025")
    models, normals = fit_stores(sales, stores)
    report_fit(models)
    forecast = predict(calendar, models, normals)
    frames = []
    for change in range(-5, 6):
        frame = predict(calendar, models, normals, change)
        frame["temperature_change"] = change
        frame["scenario_sales"] = frame.pop("forecast_total_sales")
        frames.append(frame)
    scenarios = pd.concat(frames, ignore_index=True)
    check_outputs(calendar, forecast, scenarios)
    print(f"Verified {len(forecast):,} forecast rows and {len(scenarios):,} scenario rows.")
    print(f"2026 forecast for all five stores: CAD ${forecast['forecast_total_sales'].sum():,.2f}")
    if check_only:
        print("Check only. No files were changed.")
        return

    forecast.to_csv(ROOT / "forecast_2026.csv", index=False, float_format="%.2f")
    scenarios.to_csv(ROOT / "weather_scenarios_2026.csv", index=False, float_format="%.2f")
    print("Saved forecast_2026.csv and weather_scenarios_2026.csv.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate without writing CSVs")
    main(check_only=parser.parse_args().check)
