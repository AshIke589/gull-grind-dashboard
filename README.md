# gull-grind-dashboard
# Gull & Grind Sales Dashboard

## What the app does

This dashboard was created to help Gull & Grind compare sales and customer traffic across its five Niagara locations from 2022 to 2025. It also provides a sales forecast for 2026 and allows users to see how changes in summer temperatures could affect predicted sales.

Gull & Grind is a fictional business, and all three datasets were provided through the ECON 2P36 course repository.

## How to use each page

### Main Dashboard

Using the sidebar, select one or more stores, a date range and the measure you want to explore. You can choose between total sales, coffee sales, ice cream sales, food sales and customer counts.

- **Overview:** Displays total sales, customers, sales per customer and customers per staff hour, along with comparisons to the previous year and a map of store locations.
- **Trends:** Allows you to compare stores using daily, weekly or monthly totals.
- **Sales Patterns:** Shows how average open-day sales or customer counts vary by weekday, month, holiday, festival and Brock's academic calendar.
- **Weather:** Shows the relationship between temperature and sales or customer counts, along with comparisons between rainy and dry days.
- **Efficiency:** Compares sales per customer and customers per staff hour. It also compares promotion days with regular days on the same weekday.
- **2026 Forecast:** Compares actual 2025 sales with predicted 2026 sales using a chart and table. The temperature slider allows you to explore how a warmer or cooler summer could affect sales.

With all five stores selected and the temperature adjustment set to 0°C, the total predicted sales for 2026 are **$3,990,776.36 CAD**.

### About the Data

This page explains where the data came from, how closed days and missing values were handled, and how the regression models were used to forecast sales. It also includes the model fit, forecast errors and limitations.

### Running the Dashboard

Open the repository in GitHub Codespaces and run the following commands in the terminal:

```bash
pip install -r requirements.txt
streamlit run app.py
```

Once Streamlit starts, open the forwarded port in your browser to access the dashboard.

## Forecast Method and Model Fit

I used a separate Ordinary Least Squares (OLS) regression model for each store. I chose this approach because the five stores operate differently. For example, a warm summer weekend at Port Dalhousie may have a different effect on sales than it would at Brock University.

The regression models take the following factors into account:

- Day of the week and month
- Seasonal sales patterns
- Promotions
- Holidays and local events
- Temperature, rain and snow
- Brock University's academic calendar
- Changes in customer traffic
- The opening period of the Niagara Falls location

The final models used 4,742 open store-days from July 2022 through December 2025. I excluded the first six months of 2022 because sales were unusually low, and including that period could have caused the models to overestimate future growth.

I used the natural logarithm of daily sales to account for percentage changes in sales. The predictions were then converted back into Canadian dollars, with an adjustment based on the regression residuals.

### Weather Assumptions

Since actual weather data for 2026 was not provided, I used historical monthly average high temperatures and the frequency of rain and snow from 2022 to 2025.

The temperature slider allows users to adjust temperatures between -5°C and +5°C for June, July and August without changing the assumptions for the remaining months.

### Menu Price Increase

To avoid counting price increases twice, I used a separate regression to estimate growth in customer visits instead of simply carrying forward historical sales growth.

The planned 3% menu price increase was then applied once, starting April 1, 2026.

### Model Fit and Forecast Accuracy

| Store | Historical R² (Dollar Scale) | 2025 Weekly Error |
|---|---:|---:|
| Downtown St. Catharines | 0.786 | 4.05% |
| Port Dalhousie Waterfront | 0.937 | 11.55% |
| Niagara-on-the-Lake | 0.932 | 6.73% |
| Brock University Campus | 0.927 | 6.10% |
| Niagara Falls Clifton Hill | 0.951 | 8.52% |

R² tells us how much of the variation in historical daily sales is explained by the model. For example, the Brock University Campus model explains approximately 93% of the variation in its historical daily sales.

However, a high R² does not necessarily mean that future predictions will be accurate.

To test the models, I used historical data available before 2025 to predict sales for 2025. I then compared predicted and actual weekly sales for each store.

The results were:

- **2025 average weekly forecast error:** 7.02% across 238 store-weeks.
- **2024 average weekly forecast error:** 8.04% across 187 store-weeks.

Niagara Falls was excluded from the 2024 test because it had no sales history before that year.

The weekly error was calculated by dividing the absolute difference between actual and predicted weekly sales by actual weekly sales and multiplying by 100. Each eligible store-week was given equal weight.

These results helped me choose the forecasting method. However, actual 2026 sales may differ due to unexpected weather, changes in customer behaviour, competition and economic conditions.

## Closed Days and Missing Values

The historical dataset contains:

- 6,438 historical records
- 1,111 closed store-days
- 8 missing total sales values
- 8 missing customer counts
- 30 missing temperature values

I treated closed days and missing values differently because a closed store earning $0 is not the same as an open store with missing sales information.

### Closed Days

- Closed days were excluded from open-day averages, efficiency comparisons and regression training.
- Closed days were kept in the calendar.
- All 276 planned closed store-days in 2026 were assigned a forecast of $0.

### Missing Values

- Missing historical sales were not replaced with zero.
- Missing sales and customer counts were excluded from regression training.
- Missing temperatures were replaced with historical monthly average temperatures for forecasting.
- Store-weeks with missing actual sales or zero total sales were excluded from the forecast error calculation.

The final forecast file contains 1,825 predictions, covering all five stores for every day of 2026, with no missing values.

## AI-Use Statement

I used OpenAI ChatGPT (GPT 6.2 sol) throughout this project to help write and debug Python code. Mainly used it to help improve the regression models and calculate forecast errors.

