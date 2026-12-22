from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(page_title="About the Data", layout="wide")

# The pages folder is one level below the main project folder.
ROOT = Path(__file__).resolve().parent.parent
sales = pd.read_csv(ROOT / "data/gull_grind_daily_sales.csv", parse_dates=["date"])
calendar = pd.read_csv(ROOT / "data/gull_grind_calendar_2026.csv")

st.title("About the Data")
st.write(
    "Gull & Grind is a fictional café and ice cream chain with five locations "
    "in Niagara. I used simulated data to compare how the stores did from "
    "2022 to 2025 and estimate what each one might sell in 2026."
)

st.header("1. Where the numbers come from")
st.markdown("""
I used three files from the course repository.

- **Daily sales** shows what each store sold, how many customers it served
  and how many hours staff worked. It also includes weather, promotions and events.
- **Store information** gives each store's location and opening date.
  I used it for the map and to check how much history each store had.
- **The 2026 calendar** lists planned openings, promotions, holidays, events
  and Brock's academic schedule. It doesn't include actual 2026 sales or weather.
""")

st.header("2. What I checked before comparing stores")
st.write(
    "Each row represents one store on one day. I checked which stores were "
    "closed and whether any sales or temperature readings were missing."
)

quality = sales.assign(
    closed=sales["open"].eq(0),
    missing_sales=sales["total_sales"].isna(),
    missing_temp=sales["temp_high_c"].isna()
)

a, b, c, d = st.columns(4)
a.metric("Historical rows", f"{len(quality):,}")
b.metric("Closed store-days", f"{quality['closed'].sum():,}")
c.metric("Missing sales", int(quality["missing_sales"].sum()))
d.metric("Missing temperatures", int(quality["missing_temp"].sum()))

summary = quality.groupby("store_name").agg(
    records=("date", "size"),
    closed_days=("closed", "sum"),
    missing_sales=("missing_sales", "sum"),
    missing_temperatures=("missing_temp", "sum")
).reset_index()
summary.columns = ["Store", "Rows", "Closed days", "Missing sales", "Missing temperatures"]
st.dataframe(summary, hide_index=True)
st.caption(
    "These counts cover the full history, regardless of the dashboard filters. "
    "The 30 missing temperature entries come from just 7 dates because stores "
    "share the same regional weather readings."
)

st.header("3. Why I kept closed days")
st.markdown("""
Port Dalhousie was closed on January 19, 2025. Its sales were **$0** that day.
That matters for the year's total, but including winter closures in its daily
average would make a typical day at the waterfront look slower than it was.

I kept closed days in the calendar and left them out of open-day averages,
efficiency comparisons and regression training. If a store is scheduled to
close for the day in 2026, its forecast is zero.
""")

st.header("4. What I did with missing values")
st.markdown("""
On August 19, 2025, that same store was **open**, but its sales total was
blank. I left it blank because we don't know how much the store sold.

- **On the dashboard**, I left missing values out of averages for that
  measure. For efficiency comparisons, I used records with sales, customer
  counts and staff hours.
- **For the forecast**, I skipped days missing sales or customer counts.
  If the daily high was missing, I used the regional average for that month
  from the history available at the time.
- **When checking weekly predictions**, I left out a store's week if any
  sales were missing. I also skipped weeks with zero sales because the
  percentage calculation would divide by zero.
""")

st.header("5. Why I looked at each store separately")
st.markdown("""
A warm Saturday in July might mean a busy day at the waterfront. At Brock,
whether students are in class might matter more. I fitted a separate
regression for each store so the same conditions could have different
effects on predicted sales.

- **Downtown St. Catharines** saw fewer visits starting in fall 2024.
  I included that shift in its model.
- **Port Dalhousie Waterfront** only opens from April through October.
- **Niagara-on-the-Lake** gets tourist traffic, so the time of year and
  local festivals are worth looking at.
- **Brock University Campus** follows the academic calendar. Its model
  accounts for classes, exams and breaks.
- **Niagara Falls Clifton Hill** opened in May 2024. Its model allows for
  an opening period that gradually wears off.
""")

st.header("6. How I estimated sales for 2026")
training = sales.loc[
    sales["date"].ge("2022-07-01") & sales["open"].eq(1)
    & sales["total_sales"].notna() & sales["customers"].notna()
]
st.write(
    f"I used {len(training):,} open store-days from July 2022 through December 2025. "
    "Sales were unusually low in early 2022, so I left those first six months "
    "out of the regressions to avoid treating the rebound as normal growth."
)
st.markdown("""
I used **ordinary least squares (OLS)** to estimate how daily sales varied
with the day of the week, month, promotions, holidays, events and weather.
These relationships help make predictions, but they don't prove what caused
a change in sales.

**Weather.** I used each month's average daily high and how often it rained
or snowed from 2022 through 2025. Try setting the slider to +2°C to see
what sales might look like if June, July and August were two degrees warmer
than usual. Rain and snow stay the same.

**Prices and visits.** Sales can rise because more people visit or because
prices go up. I used a separate regression to estimate growth in customer
visits, then applied the planned 3% menu price increase once, starting
April 1, 2026. That way I didn't carry past price increases forward too.
""")
with st.expander("Why I used the log of sales"):
    st.write(
        "A 10% increase adds more dollars on a busy day than on a slow one. "
        "Using the natural log of sales lets the regression work with changes "
        "in percentage terms. I converted the predictions back to Canadian "
        "dollars and used the model's past errors (residuals) to correct for "
        "the tendency to underestimate average sales during that conversion."
    )

st.header("7. How close were the predictions?")
st.write(
    "I fitted the models using only data available before 2025, then compared "
    "their predictions with what each store actually sold in 2025. I also ran "
    "the same check for 2024. Niagara Falls had no earlier sales to learn from, "
    "so that check covered four stores."
)
a, b = st.columns(2)
a.metric("2025 average weekly error", "7.02%")
a.caption("238 store-weeks across 5 stores")
b.metric("2024 average weekly error", "8.04%")
b.caption("187 store-weeks across 4 stores")

st.markdown("""
I added up sales for each store by week, Monday to Sunday. If a store sold
**10,000 dollars** and I predicted **9,300 dollars**, the forecast was off by
700 dollars, or **7%**. Predicting 700 dollars too much would count the same.
I averaged those percentages, giving each eligible store-week equal weight.
""")

# From python3 forecast.py --check. Update these results if the model changes.
results = pd.DataFrame({
    "Store": ["Downtown St. Catharines", "Port Dalhousie Waterfront",
              "Niagara-on-the-Lake", "Brock University Campus", "Niagara Falls Clifton Hill"],
    "Historical R² (sales in dollars)": [0.786, 0.937, 0.932, 0.927, 0.951],
    "2025 weekly error": ["4.05%", "11.55%", "6.73%", "6.10%", "8.52%"]
})
st.dataframe(results, hide_index=True)
st.caption(
    "R² measures how well the final models fit past daily sales in dollars "
    "through December 2025. Weekly error comes from the separate 2025 test."
)
st.markdown("""
**Port Dalhousie is a good example of why I checked both numbers.** Its model
explained about 94% of the variation in past daily sales, yet it had the
highest weekly error in the 2025 test at 11.55%. A high R² doesn't guarantee
a good forecast.

I used the 2025 results to help choose the model, so the 7.02% average
isn't a guarantee for 2026. An unusually wet summer could change sales at
the waterfront, and Niagara Falls has fewer years of sales to go on.
""")

st.header("8. What's in the forecast file?")
a, b, c = st.columns(3)
a.metric("Forecast rows", f"{len(calendar):,}")
b.metric("Stores", int(calendar["store_id"].nunique()))
c.metric("Planned closed days", int(calendar["open"].eq(0).sum()))
st.write(
    "The forecast includes one sales estimate for each store on every day of "
    "2026, including zero sales on planned closures. The file uses typical "
    "weather. Moving the slider lets you compare other summers without "
    "changing the saved forecast."
)
