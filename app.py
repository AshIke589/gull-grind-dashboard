
import streamlit as st
import pandas as pd

# -----Sets up Dashboard
st.set_page_config(
    page_title="Gull & Grind Sales Dashboard",
    page_icon="☕",
    layout="wide"
)

st.title("☕ Gull & Grind Sales Dashboard")
st.write("Explore historical sales and forecast 2026 performance.")


# -----Loads Data 
sales = pd.read_csv(
    "data/gull_grind_daily_sales.csv",
    parse_dates=["date"]
)

stores = pd.read_csv("data/gull_grind_stores.csv")

calendar = pd.read_csv(
    "data/gull_grind_calendar_2026.csv",
    parse_dates=["date"]
)


# ---- Data Overview 
st.header("Data Overview")

col1, col2, col3 = st.columns(3)

col1.metric("Historical Records", len(sales))
col2.metric("Stores", len(stores))
col3.metric("2026 Calendar Records", len(calendar))

st.subheader("Historical Sales Preview")
st.dataframe(sales.head(10), width="stretch")


# -----Interactive filters 
st.sidebar.header("Filters")

# Can select one or more stores
selected_stores = st.sidebar.multiselect(
    "Select Stores",
    options=stores["store_name"].tolist(),
    default=stores["store_name"].tolist()
)

# Selects a date range
date_range = st.sidebar.date_input(
    "Select Date Range",
    value=(
        sales["date"].min().date(),
        sales["date"].max().date()
    )
)

# Select which measure to analyze
measure_options = {
    "Total Sales ($)": "total_sales",
    "Customers": "customers",
    "Coffee Sales ($)": "coffee_sales",
    "Ice Cream Sales ($)": "ice_cream_sales",
    "Food Sales ($)": "food_sales"
}

selected_measure = st.sidebar.selectbox(
    "Select Measure",
    options=list(measure_options.keys())
)


# ------ Apply Filters 
if len(date_range) == 2:

    start_date, end_date = date_range

    filtered_sales = sales[
        (sales["store_name"].isin(selected_stores)) &
        (sales["date"].dt.date >= start_date) &
        (sales["date"].dt.date <= end_date)
    ].copy()

    measure = measure_options[selected_measure]

    st.header("Filtered Sales Data")
    st.write("Records selected:", len(filtered_sales))

    st.dataframe(
        filtered_sales,
        width="stretch"
    )


    # Overview 
    st.header("Overview")

    def calculate_metrics(data):

        # Used only days when stores were open
        open_data = data[data["open"] == 1]

        total_sales = open_data["total_sales"].sum(min_count=1)
        customers = open_data["customers"].sum(min_count=1)

        # Excludes missing values from efficiency calculations
        valid = open_data.dropna(
            subset=["total_sales", "customers", "staff_hours"]
        )

        valid_customers = valid["customers"].sum()
        valid_hours = valid["staff_hours"].sum()

        sales_per_customer = (
            valid["total_sales"].sum() / valid_customers
            if valid_customers > 0 else None
        )

        customers_per_hour = (
            valid_customers / valid_hours
            if valid_hours > 0 else None
        )

        return [
            total_sales,
            customers,
            sales_per_customer,
            customers_per_hour
        ]


    # This calculates metrics for whatever selected period
    current = calculate_metrics(filtered_sales)

    # Finds the same date range one year earlier
    previous_start = (
        pd.Timestamp(start_date) - pd.DateOffset(years=1)
    )

    previous_end = (
        pd.Timestamp(end_date) - pd.DateOffset(years=1)
    )

    previous_data = sales[
        (sales["store_name"].isin(selected_stores)) &
        (sales["date"].between(previous_start, previous_end))
    ]

    # Checks whether earlier data are available
    comparison_available = bool(selected_stores)

    for store in selected_stores:

        store_dates = sales.loc[
            sales["store_name"] == store,
            "date"
        ]

        if store_dates.empty or previous_start < store_dates.min():
            comparison_available = False

    previous = (
        calculate_metrics(previous_data)
        if comparison_available else [None] * 4
    )


    # Calculates percentage changes
    def percent_delta(current_value, previous_value):

        if (
            current_value is None
            or previous_value is None
            or pd.isna(current_value)
            or pd.isna(previous_value)
            or previous_value == 0
        ):
            return None

        change = (current_value / previous_value - 1) * 100

        return f"{change:+.1f}% vs previous year"


    labels = [
        "Total Sales",
        "Customers",
        "Sales per Customer",
        "Customers per Staff Hour"
    ]

    # Displays four summary metrics
    for i, col in enumerate(st.columns(4)):

        value = current[i]

        if value is None or pd.isna(value):
            display_value = "N/A"

        elif i in (0, 2):
            display_value = f"${value:,.2f}"

        elif i == 1:
            display_value = f"{value:,.0f}"

        else:
            display_value = f"{value:,.2f}"

        col.metric(
            labels[i],
            display_value,
            delta=percent_delta(current[i], previous[i])
        )

    if not comparison_available:
        st.caption(
            "Previous-year comparison is unavailable for part "
            "of the selected date range or selected stores."
        )


    # ----Store Map 
    st.subheader("Store Locations")

    # this will show only stores selected in the sidebar
    map_stores = stores[
        stores["store_name"].isin(selected_stores)
    ].copy()

    if map_stores.empty:
        st.info("Select a store to display its location.")

    else:
        st.map(
            map_stores,
            latitude="latitude",
            longitude="longitude",
            zoom=9,
            height=400
        )

        st.dataframe(
            map_stores[["store_name", "area", "store_type"]],
            hide_index=True,
            width="stretch"
        )

    st.caption(
        "The map shows the locations of the selected "
        "Gull & Grind stores in the Niagara region."
    )


    # ------ Sales Trends 
    st.header("Sales Trends")

    # Choose daily, weekly, or monthly totals
    time_period = st.selectbox(
        "Group data by",
        ["Daily", "Weekly", "Monthly"]
    )

    frequencies = {
        "Daily": "D",
        "Weekly": "W-SUN",
        "Monthly": "MS"
    }

    if filtered_sales.empty:
        st.info("No data available for the selected filters.")

    else:
        # Groups data by store and time period
        trends = (
            filtered_sales.groupby([
                "store_name",
                pd.Grouper(
                    key="date",
                    freq=frequencies[time_period]
                )
            ])[measure]
            .sum(min_count=1)
            .reset_index()
        )

        # Give each store its own chart column
        chart_data = trends.pivot(
            index="date",
            columns="store_name",
            values=measure
        )

        unit = (
            "Customers"
            if measure == "customers"
            else "Sales (CAD)"
        )

        st.subheader(f"{selected_measure} — {time_period}")

        st.line_chart(
            chart_data,
            x_label="Date",
            y_label=unit,
            width="stretch"
        )

        st.caption(
            "Each line shows the selected store's total "
            "for each time period. Missing observations "
            "are not treated as zero."
        )

    # ------ Sales Patterns 
    st.header("Sales Patterns")

    # Only use days when stores were open
    open_sales = filtered_sales[
        filtered_sales["open"] == 1
    ].copy()

    if open_sales.empty:
        st.info("No open-store data for the selected filters.")

    else:
        # Gets the weekday name from each date
        open_sales["weekday"] = open_sales["date"].dt.day_name()

        weekday_order = [
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday"
        ]

        # Calculates average sales by store and weekday
        weekday_avg = (
            open_sales.groupby(
                ["weekday", "store_name"]
            )[measure]
            .mean()
            .unstack("store_name")
            .reindex(weekday_order)
        )

        st.subheader(
            f"Average {selected_measure} by Weekday"
        )

        unit = (
            "Customers per open day"
            if measure == "customers"
            else "CAD per open day"
        )

        st.bar_chart(
            weekday_avg,
            x_label="Day of Week",
            y_label=unit,
            sort=False,
            stack=False,
            width="stretch"
        )

        st.caption(
            "Bars show the average for each weekday "
            "when the store was open. Closed days "
            "are excluded so they do not reduce "
            "the averages."
        )


        # ------ Monthly Sales Patterns 
        month_order = [
            "January", "February", "March",
            "April", "May", "June",
            "July", "August", "September",
            "October", "November", "December"
        ]

        # Extract month names from dates
        open_sales["month"] = open_sales["date"].dt.month_name()

        # Calculates average sales for each store and month
        monthly_avg = (
            open_sales.groupby(
                ["month", "store_name"]
            )[measure]
            .mean()
            .unstack("store_name")
            .reindex(month_order)
        )

        st.subheader(
            f"Average {selected_measure} by Month"
        )

        st.bar_chart(
            monthly_avg,
            x_label="Month",
            y_label=unit,
            sort=False,
            stack=False,
            width="stretch"
        )

        st.caption(
            "Bars show average sales or customers "
            "per open day for each month. "
            "Closed days are excluded."
        )

        # ------ Holiday, Festival, and Brock Patterns 
        st.subheader("Special Events and Academic Calendar")

        # Choose which type of pattern to examine
        pattern_type = st.selectbox(
            "Compare sales by",
            ["Holiday", "Festival", "Brock Session"]
        )

        # Creates a readable category for each day
        if pattern_type == "Holiday":
            open_sales["pattern"] = (
                open_sales["holiday"].fillna("No Holiday")
            )

        elif pattern_type == "Festival":
            open_sales["pattern"] = (
                open_sales["event"].fillna("No Festival")
            )

        else:
            open_sales["pattern"] = (
                open_sales["brock_session"]
            )

        # This will calculate the average for each category and store
        pattern_avg = (
            open_sales.groupby(
                ["pattern", "store_name"]
            )[measure]
            .mean()
            .unstack("store_name")
        )

        # Draws a chart comparing the selected categories
        st.bar_chart(
            pattern_avg,
            x_label=pattern_type,
            y_label=unit,
            stack=False,
            sort=False,
            width="stretch"
        )

        st.caption(
            "Bars show the average per open day for each "
            "category and selected store. These comparisons "
            "describe sales patterns but do not prove "
            "that an event caused a change in sales."
        )


    # ---- Weather Analysis 
    st.header("Weather Analysis")

    st.write(
        "Explore how temperature and rain are associated "
        "with sales at different stores."
    )

    # Keep open days with valid temperature and sales data
    weather_data = filtered_sales[
        filtered_sales["open"] == 1
    ].dropna(
        subset=["temp_high_c", measure]
    ).copy()

    if weather_data.empty:
        st.info("No weather data available for these filters.")

    else:
        # Temperature slider
        min_temp = int(weather_data["temp_high_c"].min()) - 1
        max_temp = int(weather_data["temp_high_c"].max()) + 1

        temp_range = st.slider(
            "Temperature Range (°C)",
            min_value=min_temp,
            max_value=max_temp,
            value=(min_temp, max_temp)
        )

        # Filter observations by temperature
        weather_filtered = weather_data[
            weather_data["temp_high_c"].between(
                temp_range[0], temp_range[1]
            )
        ].copy()

        unit = (
            "Customers per open day"
            if measure == "customers"
            else "Sales (CAD per open day)"
        )

        # ----- Temperature and Sales 
        st.subheader("Temperature vs. Sales")

        if weather_filtered.empty:
            st.info("No observations in this temperature range.")

        else:
            st.scatter_chart(
                weather_filtered,
                x="temp_high_c",
                y=measure,
                color="store_name",
                x_label="Daily High Temperature (°C)",
                y_label=unit,
                width="stretch"
            )

            st.caption(
                "Each dot represents one open store-day. "
                "The chart shows how the selected measure "
                "varies with temperature."
            )

            # ------ Rainy vs Dry Days 
            st.subheader("Rainy vs. Dry Days")

            # Snowy days are kept separate from dry days
            rain_data = weather_filtered.copy()

            rain_data["rain_status"] = rain_data["weather"].map({
                "rain": "Rainy",
                "sunny": "Dry",
                "cloudy": "Dry"
            })

            rain_data = rain_data.dropna(
                subset=["rain_status"]
            )

            if rain_data.empty:
                st.info("No rainy or dry days in this selection.")

            else:
                rain_avg = (
                    rain_data.groupby(
                        ["rain_status", "store_name"]
                    )[measure]
                    .mean()
                    .unstack("store_name")
                    .reindex(["Dry", "Rainy"])
                )

                st.bar_chart(
                    rain_avg,
                    x_label="Weather Condition",
                    y_label=unit,
                    stack=False,
                    sort=False,
                    width="stretch"
                )

                st.caption(
                    "Bars compare average sales or customers "
                    "on rainy and dry open days. Snowy days "
                    "are excluded from this comparison. "
                    "These are associations, not proof "
                    "that weather caused the differences."
                )


    # ----- Efficiency Analysis
    st.header("Efficiency Analysis")

    st.write(
        "Compare customer spending, staff productivity, "
        "and promotion performance across stores."
    )

    # This only uses open days with valid data
    efficiency_data = filtered_sales[
        filtered_sales["open"] == 1
    ].dropna(
        subset=["total_sales", "customers", "staff_hours"]
    ).copy()

    if efficiency_data.empty:
        st.info("No efficiency data for the selected filters.")

    else:
        # Calculates the totals for each store
        efficiency = (
            efficiency_data.groupby("store_name")[
                ["total_sales", "customers", "staff_hours"]
            ]
            .sum()
        )

        # Sales per customer
        efficiency["Sales per Customer ($)"] = (
            efficiency["total_sales"] /
            efficiency["customers"].replace(0, float("nan"))
        )

        # Customers per staff hour
        efficiency["Customers per Staff Hour"] = (
            efficiency["customers"] /
            efficiency["staff_hours"].replace(0, float("nan"))
        )

        st.subheader("Store Efficiency")

        # Shows the calculated efficiency measures
        st.dataframe(
            efficiency[
                [
                    "Sales per Customer ($)",
                    "Customers per Staff Hour"
                ]
            ].round(2),
            width="stretch"
        )

        st.caption(
            "Sales per customer is total revenue divided by "
            "customers. Customers per staff hour measures "
            "customer transactions per paid staff hour. "
            "Only open days with valid data are included."
        )

        # --- Promotion Analysis
        st.subheader("Promotion Performance")

        # Chooses a store to compare
        promo_store = st.selectbox(
            "Select Store for Promotion Analysis",
            options=efficiency_data["store_name"].unique()
        )

        promo_data = efficiency_data[
            efficiency_data["store_name"] == promo_store
        ].copy()

        # Identify the weekday
        promo_data["weekday"] = (
            promo_data["date"].dt.day_name()
        )

        # Gives promotion values readable labels
        promo_data["promotion"] = promo_data["promo"].map({
            0: "Regular Day",
            1: "Promotion Day"
        })

        weekday_order = [
            "Monday", "Tuesday", "Wednesday",
            "Thursday", "Friday", "Saturday", "Sunday"
        ]

        # Averages sales by weekday and promotion status
        promo_avg = (
            promo_data.groupby(
                ["weekday", "promotion"]
            )["total_sales"]
            .mean()
            .unstack("promotion")
            .reindex(weekday_order)
        )

        st.bar_chart(
            promo_avg,
            x_label="Day of Week",
            y_label="Average Daily Sales (CAD)",
            sort=False,
            stack=False,
            width="stretch"
        )

        st.caption(
            "This chart compares average sales on promotion "
            "days and regular days for the same weekday. "
            "The comparison is descriptive and doesn't "
            "prove that promotions caused higher sales."
        )




    # ----- 2026 Sales Forecast
    st.header("2026 Sales Forecast")

    st.write(
        "Compare actual sales from 2025 with predicted "
        "sales for 2026 using typical weather."
    )

    # Loads the forecast generated by forecast.py
    forecast = pd.read_csv(
        "forecast_2026.csv",
        parse_dates=["date"]
    )


    # Load the summer weather scenarios
    weather_scenarios = pd.read_csv(
        "weather_scenarios_2026.csv",
        parse_dates=["date"]
    )

    # Allow users to adjust summer temperature
    summer_adjustment = st.slider(
        "Summer 2026 Temperature Adjustment (°C)",
        min_value=-5,
        max_value=5,
        value=0,
        step=1
    )

    st.caption(
        "Adjusts June, July and August temperatures "
        "relative to typical historical weather. "
        "Zero uses the default forecast."
    )




    if not selected_stores:
        st.info("Select a store to view its forecast.")

    else:
        # Chooses which store to display
        forecast_store = st.selectbox(
            "Select Store for Forecast",
            options=selected_stores
        )

        store_id = stores.loc[
            stores["store_name"] == forecast_store,
            "store_id"
        ].iloc[0]

        # Chooses weekly or monthly results
        forecast_period = st.selectbox(
            "Forecast Time Period",
            ["Weekly", "Monthly"]
        )

        frequency = (
            "W-SUN" if forecast_period == "Weekly" else "MS"
        )

        # Gets actual 2025 sales
        actual_2025 = sales[
            (sales["store_id"] == store_id) &
            (sales["date"].dt.year == 2025)
        ].copy()

        
        # Selects the forecast for the chosen weather scenario
        forecast_store_data = weather_scenarios[
            (weather_scenarios["store_id"] == store_id) &
            (
                weather_scenarios["temperature_change"]
                == summer_adjustment
            )
        ].copy()

        # Uses the column name expected by the existing chart
        forecast_store_data = forecast_store_data.rename(
            columns={"scenario_sales": "forecast_total_sales"}
        )


        # Groups actual sales by week or month
        actual_totals = (
            actual_2025.groupby(
                pd.Grouper(key="date", freq=frequency)
            )
            .agg(
                sales=("total_sales", lambda x: x.sum(min_count=1)),
                incomplete=("total_sales", lambda x: x.isna().any())
            )
            .reset_index()
        )

        # Do not show incomplete actual periods as complete totals
        actual_totals.loc[
            actual_totals["incomplete"], "sales"
        ] = float("nan")

        actual_totals["series"] = "2025 Actual"

        # Group predicted sales by week or month
        forecast_totals = (
            forecast_store_data.groupby(
                pd.Grouper(key="date", freq=frequency)
            )["forecast_total_sales"]
            .sum()
            .reset_index(name="sales")
        )

        forecast_totals["series"] = "2026 Forecast"

        # This combines both years for the chart and table
        comparison = pd.concat(
            [
                actual_totals[["date", "series", "sales"]],
                forecast_totals[["date", "series", "sales"]]
            ],
            ignore_index=True
        ).sort_values("date")

        st.subheader(
            f"{forecast_store} — {forecast_period} Sales"
        )

        st.line_chart(
            comparison,
            x="date",
            y="sales",
            color="series",
            x_label="Date",
            y_label="Sales (CAD)",
            width="stretch"
        )

        st.caption(
            "The chart shows historical sales during 2025 "
            "followed by the predicted sales for 2026. "
            "Weeks run Monday through Sunday. "
            "Periods with missing actual sales are omitted "
            "rather than treated as complete totals."
        )

        # Displays the numbers in a table
        st.subheader("Actual and Forecast Sales Table")

        table = comparison.rename(
            columns={
                "date": "Period",
                "series": "Sales Type",
                "sales": "Sales (CAD)"
            }
        )

        st.dataframe(
            table,
            hide_index=True,
            width="stretch"
        )


else:
    st.info("Select both a start date and an end date.")
