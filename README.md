# 🇺🇸 US Socio-Economic Health Dashboard

A comprehensive real-time dashboard that tracks the health of the United States across 34 key indicators spanning 8 major categories.

![Dashboard Preview](https://img.shields.io/badge/Status-Active-success)
![Python](https://img.shields.io/badge/Python-3.9+-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-1.50+-red)

## 📊 Overview

This interactive dashboard provides a data-driven view of America's socio-economic health by aggregating real-time data from trusted government and institutional sources. The dashboard calculates weighted scores across multiple categories to produce an overall health metric.

### Categories Tracked

1. **Economic Health** (22% weight)
   - GDP Growth, Unemployment Rate, Inflation, Trade Balance, Federal Interest Expense

2. **Financial Markets** (13% weight)
   - S&P 500 Performance, Market Volatility (VIX)

3. **Social Stability** (18% weight)
   - Life Expectancy, Income Inequality, Crime Rate

4. **Financial Stress** (12% weight)
   - Personal Savings Rate, Consumer Debt, Household Debt Service Ratio

5. **Healthcare** (14% weight)
   - Health Insurance Coverage, Healthcare Costs, Infant Mortality

6. **Education** (9% weight)
   - College Enrollment, Educational Attainment, Student Loan Debt

7. **Environment** (7% weight)
   - Air Quality Index, Carbon Emissions

8. **Housing & Cost of Living** (5% weight)
   - Housing Affordability, Rent Burden, Consumer Sentiment

## 🎯 Features

- **Real-Time Data**: Automatically fetches the latest data from official APIs
- **Interactive Visualizations**: Gauge charts and color-coded bar charts for easy interpretation
- **Detailed Metrics**: View raw values, units, year-over-year changes, and trends for each indicator
- **Data Source Transparency**: All data sources are clearly cited with direct links
- **Customizable Weights**: Admin panel to adjust category importance
- **Smart Caching**: 24-hour cache to improve performance and reduce API calls

## 🔗 Data Sources

All data is sourced from official, authoritative APIs:

- **Federal Reserve Economic Data (FRED)** - Economic indicators, inflation, unemployment, wages
- **Yahoo Finance** - Stock market indices and volatility
- **World Bank Open Data** - Life expectancy, income inequality
- **FBI Crime Data Explorer** - Violent crime rates
- **EPA AirNow** - Air quality measurements
- **US Census Bureau** - Health insurance, education statistics
- **Urban Institute** - College enrollment data

## 🚀 Quick Start

### Prerequisites

- Python 3.9 or higher
- pip package manager

### Installation

1. Clone this repository:
```bash
git clone https://github.com/oomiyasa/us-health-dashboard.git
cd us-health-dashboard
```

2. Install required dependencies:
```bash
pip install streamlit pandas plotly fredapi yfinance requests
```

3. Set up your FRED API key (free from https://fred.stlouisfed.org/docs/api/api_key.html):
```bash
# Option 1: Set environment variable
export FRED_API_KEY='your_api_key_here'

# Option 2: Create a .env file
echo "FRED_API_KEY=your_api_key_here" > .env
```

### Running the Dashboard

```bash
streamlit run global_health_dashboard.py
```

The dashboard will open in your browser at `http://localhost:8501`

## 📦 Dependencies

```
streamlit>=1.50.0
pandas>=2.0.0
plotly>=5.0.0
fredapi>=0.5.0
yfinance>=0.2.0
requests>=2.31.0
```

## 🎨 Dashboard Features

### Overall Health Score
- Composite score (0-100) calculated from weighted category scores
- Visual gauge chart with color zones:
  - 🔴 Red (0-33): Critical
  - 🟡 Gold (33-66): Moderate
  - 🟢 Green (66-100): Healthy

### Category Breakdown
- Horizontal bar chart showing all category scores
- Expandable sections with detailed indicator information
- Raw values with proper units and dates
- Trend indicators (improving/stable/declining)
- Year-over-year percentage changes

### Admin Controls
- Adjust category weights to reflect your priorities
- Real-time recalculation of overall score
- Weight validation to ensure total equals 100%

## 📈 Scoring Methodology

Each indicator is normalized using z-score normalization to create a 0-100 score:
- Historical data is analyzed to determine mean and standard deviation
- Current values are scored relative to historical performance
- Inverse indicators (where lower is better) are automatically adjusted
- Category scores are the average of their indicator scores
- Overall score is the weighted average of category scores

## 🛠️ Customization

You can modify the dashboard by editing `global_health_dashboard.py`:

- **Add new indicators**: Add entries to the `CATEGORIES` dictionary
- **Change weights**: Modify default weights in the `CATEGORIES` structure
- **Adjust scoring**: Customize the `normalize_to_score()` function
- **Change colors**: Update hex colors in `create_gauge_chart()` and `create_category_bar_chart()`

## 📝 License

This project is open source and available for educational and non-commercial use.

## 🤝 Contributing

Contributions are welcome! Feel free to:
- Report bugs or issues
- Suggest new indicators or data sources
- Improve documentation
- Submit pull requests

## ⚠️ Disclaimer

This dashboard is for informational purposes only. The scores and metrics are based on available data and a specific weighting methodology. They should not be used as the sole basis for any decision-making. Always consult multiple sources and experts for comprehensive analysis.

## 👨‍💻 Built With

- [Streamlit](https://streamlit.io/) - Web framework
- [Plotly](https://plotly.com/) - Interactive visualizations
- [Pandas](https://pandas.pydata.org/) - Data manipulation
- [FRED API](https://fred.stlouisfed.org/) - Economic data
- [Yahoo Finance](https://finance.yahoo.com/) - Market data

---

**Note**: Some indicators may require additional API setup or have usage limits. The dashboard includes fallback mechanisms and caching to handle API failures gracefully.
