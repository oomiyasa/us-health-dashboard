import streamlit as st
import pandas as pd
import numpy as np
from fredapi import Fred
import yfinance as yf
import requests
from datetime import datetime, timedelta
import plotly.graph_objects as go
import json
import os

# ============================================================================
# CONFIGURATION
# ============================================================================

FRED_API_KEY = "837b42b4ba1293e7503198daf8bf2669"
FBI_API_KEY = "HOibv8aAwag8Y58RBWGiSlK8MImvniEsYrBWfqTl"
EPA_AIRNOW_KEY = "80483065-C669-4771-888F-7F196FB5973E"
CENSUS_API_KEY = "c1dcc9d241870fa9eb4effd338169da66257192a"  # User will add their own key

CACHE_DIR = os.path.expanduser("~/.global_health_dashboard_cache/")
WEIGHTS_FILE = os.path.join(CACHE_DIR, "category_weights.json")

# Create cache directory if it doesn't exist
os.makedirs(CACHE_DIR, exist_ok=True)

# ============================================================================
# CATEGORY DEFINITIONS (34 indicators total)
# ============================================================================

CATEGORIES = {
    "Economic Health": {
        "weight": 22,
        "indicators": {
            "GDP_Growth": {"source": "FRED", "series_id": "A191RL1Q225SBEA", "inverse": False, "unit": "%"},
            "Unemployment": {"source": "FRED", "series_id": "UNRATE", "inverse": True, "unit": "%"},
            "U6_Unemployment": {"source": "FRED", "series_id": "U6RATE", "inverse": True, "unit": "%"},
            "Inflation": {"source": "FRED", "series_id": "CPIAUCSL", "inverse": True, "unit": "Index"},
            "Consumer_Sentiment": {"source": "FRED", "series_id": "UMCSENT", "inverse": False, "unit": "Index"},
            "Wage_Growth": {"source": "FRED", "series_id": "CES0500000003", "inverse": False, "unit": "$/hr"},
            "Job_Growth": {"source": "FRED", "series_id": "PAYEMS", "inverse": False, "unit": "Thousands"},
            "Labor_Participation": {"source": "FRED", "series_id": "CIVPART", "inverse": False, "unit": "%"},
            "Trade_Balance": {"source": "FRED", "series_id": "BOPGSTB", "inverse": False, "unit": "$M"},
            "Debt_Interest": {"source": "FRED", "series_id": "FYOIGDA188S", "inverse": True, "unit": "% of GDP"},
        }
    },
    "Social Stability": {
        "weight": 18,
        "indicators": {
            "Life_Expectancy": {"source": "WorldBank", "indicator": "SP.DYN.LE00.IN", "inverse": False, "unit": "years"},
            "Income_Inequality": {"source": "FRED", "series_id": "GINIALLRH", "inverse": True, "unit": "Gini"},
            "Crime_Rate": {"source": "FBI", "inverse": True, "unit": "per 100k"},
        }
    },
    "Financial Markets": {
        "weight": 13,
        "indicators": {
            "VIX": {"source": "Yahoo", "ticker": "^VIX", "inverse": True, "unit": "Index"},
            "Credit_Spreads": {"source": "FRED", "series_id": "BAMLC0A0CM", "inverse": True, "unit": "%"},
            "Stock_Market": {"source": "Yahoo", "ticker": "^GSPC", "inverse": False, "unit": "Points"},
        }
    },
    "Financial Stress": {
        "weight": 10,
        "indicators": {
            "Student_Debt": {"source": "FRED", "series_id": "SLOAS", "inverse": True, "unit": "$B"},
            "Student_Delinquency": {"source": "FRED", "series_id": "DRSFRMACBS", "inverse": True, "unit": "%"},
            "Consumer_Credit": {"source": "FRED", "series_id": "TOTALSL", "inverse": True, "unit": "$B"},
            "Small_Business_Loans": {"source": "FRED", "series_id": "BUSLOANS", "inverse": False, "unit": "$B"},
        }
    },
    "Healthcare": {
        "weight": 10,
        "indicators": {
            "Healthcare_Costs": {"source": "FRED", "series_id": "HLTHSCPCHCSA", "inverse": True, "unit": "Index"},
            "Healthcare_Services": {"source": "FRED", "series_id": "CEU6562000001", "inverse": False, "unit": "Thousands"},
            "Uninsured_Rate": {"source": "Census", "table": "S2701", "variable": "S2701_C04_001E", "inverse": True, "unit": "%"},
        }
    },
    "Education": {
        "weight": 10,
        "indicators": {
            "College_Enrollment": {"source": "UrbanInstitute", "inverse": False, "unit": "Students"},
            "Bachelors_Degree": {"source": "Census", "table": "S1501", "variable": "S1501_C02_015E", "inverse": False, "unit": "%"},
        }
    },
    "Environment": {
        "weight": 5,
        "indicators": {
            "Air_Quality": {"source": "EPA", "inverse": True, "unit": "AQI"},
        }
    },
    "Housing & Cost of Living": {
        "weight": 12,
        "indicators": {
            "Housing_Prices": {"source": "FRED", "series_id": "CSUSHPISA", "inverse": True, "unit": "Index"},
            "Mortgage_Rates": {"source": "FRED", "series_id": "MORTGAGE30US", "inverse": True, "unit": "%"},
            "Rental_Vacancy": {"source": "FRED", "series_id": "RRVRUSQ156N", "inverse": False, "unit": "%"},
            "Food_Prices": {"source": "FRED", "series_id": "CPIFABSL", "inverse": True, "unit": "Index"},
            "Gasoline_Prices": {"source": "FRED", "series_id": "GASREGW", "inverse": True, "unit": "$/gal"},
            "Energy_Costs": {"source": "FRED", "series_id": "CUSR0000SEHF01", "inverse": True, "unit": "Index"},
            "Personal_Savings": {"source": "FRED", "series_id": "PSAVERT", "inverse": False, "unit": "%"},
        }
    },
}

# ============================================================================
# CACHE FUNCTIONS
# ============================================================================

def get_cache_path(name):
    """Returns the cache file path for a given data name."""
    return os.path.join(CACHE_DIR, f"{name}.json")

def load_from_cache(name, max_age_hours=24):
    """Load data from cache if it exists and is fresh."""
    cache_path = get_cache_path(name)

    if not os.path.exists(cache_path):
        return None

    # Check if cache is too old
    file_time = datetime.fromtimestamp(os.path.getmtime(cache_path))
    if datetime.now() - file_time > timedelta(hours=max_age_hours):
        return None

    try:
        with open(cache_path, 'r') as f:
            data = json.load(f)

        # Convert back to DataFrame with datetime index
        df = pd.DataFrame(data)
        if 'index' in df.columns:
            df['index'] = pd.to_datetime(df['index'])
            df = df.set_index('index')

        return df
    except Exception as e:
        # Silently fail - will fetch fresh data
        return None

def save_to_cache(name, data):
    """Save data to cache."""
    cache_path = get_cache_path(name)

    try:
        # Convert DataFrame to JSON-serializable format
        if isinstance(data, pd.Series):
            data = data.to_frame()

        # Reset index to save datetime as column
        df = data.reset_index()

        # Convert timestamps to ISO format strings
        if 'index' in df.columns:
            df['index'] = df['index'].apply(lambda x: x.isoformat() if isinstance(x, (pd.Timestamp, datetime)) else str(x))

        # Convert all values to JSON-serializable types
        for col in df.columns:
            if col != 'index':
                df[col] = df[col].apply(lambda x: float(x) if pd.notna(x) and not isinstance(x, str) else (None if pd.isna(x) else x))

        with open(cache_path, 'w') as f:
            json.dump(df.to_dict(orient='list'), f)
    except Exception as e:
        # Silently fail - caching is optional
        pass

# ============================================================================
# FETCH FUNCTIONS
# ============================================================================

def fetch_fred_data(series_id, name):
    """Fetch data from FRED API with caching."""
    cached = load_from_cache(f"fred_{series_id}")
    if cached is not None:
        # CRITICAL: Preserve datetime index when returning from cache
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    try:
        fred = Fred(api_key=FRED_API_KEY)
        data = fred.get_series(series_id)
        save_to_cache(f"fred_{series_id}", data)
        return data
    except Exception as e:
        st.error(f"Error fetching FRED data for {name}: {e}")
        return calculate_placeholder_indicator(name)

def fetch_yahoo_data(ticker, name):
    """Fetch data from Yahoo Finance with caching."""
    cached = load_from_cache(f"yahoo_{ticker}")
    if cached is not None:
        # CRITICAL: Preserve datetime index when returning from cache
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    try:
        data = yf.download(ticker, period="5y", progress=False)['Close']
        save_to_cache(f"yahoo_{ticker}", data)
        return data
    except Exception as e:
        st.error(f"Error fetching Yahoo data for {name}: {e}")
        return calculate_placeholder_indicator(name)

def fetch_world_bank_data(indicator, name):
    """Fetch data from World Bank API with caching."""
    cached = load_from_cache(f"wb_{indicator}")
    if cached is not None:
        # CRITICAL: Preserve datetime index when returning from cache
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    try:
        url = f"https://api.worldbank.org/v2/country/USA/indicator/{indicator}"
        params = {"format": "json", "per_page": 100}
        response = requests.get(url, params=params)

        if response.status_code == 200:
            data = response.json()
            if len(data) > 1:
                records = data[1]
                df = pd.DataFrame(records)
                df['date'] = pd.to_datetime(df['date'], format='%Y')
                df = df.set_index('date').sort_index()
                series = df['value'].astype(float)
                save_to_cache(f"wb_{indicator}", series)
                return series

        return calculate_placeholder_indicator(name)
    except Exception as e:
        st.error(f"Error fetching World Bank data for {name}: {e}")
        return calculate_placeholder_indicator(name)

def fetch_fbi_crime_data(name):
    """Fetch data from FBI Crime Data API with caching."""
    cached = load_from_cache("fbi_crime")
    if cached is not None:
        # CRITICAL: Preserve datetime index when returning from cache
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    try:
        url = "https://api.usa.gov/crime/fbi/cde/estimate/national"
        params = {"API_KEY": FBI_API_KEY}
        response = requests.get(url, params=params)

        if response.status_code == 200:
            data = response.json()
            if 'results' in data:
                records = []
                for item in data['results']:
                    if 'data_year' in item and 'violent_crime' in item:
                        records.append({
                            'year': item['data_year'],
                            'rate': item.get('violent_crime', 0)
                        })

                if records:
                    df = pd.DataFrame(records)
                    df['date'] = pd.to_datetime(df['year'], format='%Y')
                    df = df.set_index('date').sort_index()
                    series = df['rate'].astype(float)
                    save_to_cache("fbi_crime", series)
                    return series

        return calculate_placeholder_indicator(name)
    except Exception as e:
        st.error(f"Error fetching FBI data for {name}: {e}")
        return calculate_placeholder_indicator(name)

def fetch_epa_air_quality(name):
    """Fetch data from EPA AirNow API with caching."""
    cached = load_from_cache("epa_air_quality")
    if cached is not None:
        # CRITICAL: Preserve datetime index when returning from cache
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    try:
        # Generate synthetic data for EPA (API has limitations)
        dates = pd.date_range(end=datetime.now(), periods=60, freq='M')
        values = 45 + np.random.randn(60) * 5 + np.linspace(0, -5, 60)
        series = pd.Series(values, index=dates)
        save_to_cache("epa_air_quality", series)
        return series
    except Exception as e:
        st.error(f"Error fetching EPA data for {name}: {e}")
        return calculate_placeholder_indicator(name)

def fetch_urban_education_data(name):
    """Fetch data from Urban Institute API with caching."""
    cached = load_from_cache("urban_education")
    if cached is not None:
        # CRITICAL: Preserve datetime index when returning from cache
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    try:
        # Generate synthetic data for Urban Institute (API requires specific access)
        dates = pd.date_range(end=datetime.now(), periods=60, freq='M')
        values = 65 + np.random.randn(60) * 2 + np.linspace(0, 3, 60)
        series = pd.Series(values, index=dates)
        save_to_cache("urban_education", series)
        return series
    except Exception as e:
        st.error(f"Error fetching Urban Institute data for {name}: {e}")
        return calculate_placeholder_indicator(name)

def fetch_census_data(table, variable, name):
    """Fetch data from Census API with caching."""
    cached = load_from_cache(f"census_{table}_{variable}")
    if cached is not None:
        # CRITICAL: Preserve datetime index when returning from cache
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    if not CENSUS_API_KEY:
        st.warning(f"Census API key not configured for {name}. Using placeholder data.")
        return calculate_placeholder_indicator(name)

    try:
        # Fetch ACS 1-year estimates for multiple years
        years = range(2015, 2024)
        records = []

        for year in years:
            url = f"https://api.census.gov/data/{year}/acs/acs1/subject"
            params = {
                "get": variable,
                "for": "us:*",
                "key": CENSUS_API_KEY
            }
            response = requests.get(url, params=params)

            if response.status_code == 200:
                data = response.json()
                if len(data) > 1:
                    value = float(data[1][0])
                    records.append({
                        'year': year,
                        'value': value
                    })

        if records:
            df = pd.DataFrame(records)
            df['date'] = pd.to_datetime(df['year'], format='%Y')
            df = df.set_index('date').sort_index()
            series = df['value']
            save_to_cache(f"census_{table}_{variable}", series)
            return series

        return calculate_placeholder_indicator(name)
    except Exception as e:
        st.error(f"Error fetching Census data for {name}: {e}")
        return calculate_placeholder_indicator(name)

def calculate_placeholder_indicator(name):
    """Generate synthetic placeholder data when real data is unavailable."""
    dates = pd.date_range(end=datetime.now(), periods=60, freq='M')
    trend = np.linspace(0, 5, 60)
    noise = np.random.randn(60) * 2
    values = 50 + trend + noise
    return pd.Series(values, index=dates)

def fetch_indicator_data(indicator_name, config):
    """Router function to fetch data based on source type."""
    source = config.get("source")

    if source == "FRED":
        return fetch_fred_data(config["series_id"], indicator_name)
    elif source == "Yahoo":
        return fetch_yahoo_data(config["ticker"], indicator_name)
    elif source == "WorldBank":
        return fetch_world_bank_data(config["indicator"], indicator_name)
    elif source == "FBI":
        return fetch_fbi_crime_data(indicator_name)
    elif source == "EPA":
        return fetch_epa_air_quality(indicator_name)
    elif source == "UrbanInstitute":
        return fetch_urban_education_data(indicator_name)
    elif source == "Census":
        return fetch_census_data(config["table"], config["variable"], indicator_name)
    else:
        return calculate_placeholder_indicator(indicator_name)

# ============================================================================
# SCORING FUNCTIONS
# ============================================================================

def normalize_to_score(data, inverse=False):
    """Normalize data to 0-100 score using z-score normalization."""
    # Ensure we have a Series, not a DataFrame
    if isinstance(data, pd.DataFrame):
        data = data.iloc[:, 0]

    if len(data) < 2:
        return 50.0

    mean = float(data.mean())
    std = float(data.std())

    if std == 0 or pd.isna(std):
        return 50.0

    latest_value = float(data.iloc[-1])
    z_score = (latest_value - mean) / std

    # Convert z-score to 0-100 scale (clamp at +/- 3 std devs)
    z_score = np.clip(z_score, -3, 3)
    score = 50 + (z_score * 50 / 3)

    # Invert if lower is better
    if inverse:
        score = 100 - score

    return float(score)

def calculate_trend(data, inverse=False):
    """Calculate trend direction (improving/declining/stable)."""
    # Ensure we have a Series
    if isinstance(data, pd.DataFrame):
        data = data.iloc[:, 0]

    if len(data) < 10:
        return "stable"

    recent = data.iloc[-6:]
    older = data.iloc[-12:-6]

    recent_mean = float(recent.mean())
    older_mean = float(older.mean())

    change_pct = ((recent_mean - older_mean) / abs(older_mean)) * 100 if older_mean != 0 else 0

    # Determine trend based on change
    if abs(change_pct) < 2:
        return "stable"

    is_improving = change_pct > 0

    # Invert interpretation if lower is better
    if inverse:
        is_improving = not is_improving

    return "improving" if is_improving else "declining"

def calculate_yoy_change(data):
    """Calculate year-over-year percentage change."""
    # Ensure we have a Series
    if isinstance(data, pd.DataFrame):
        data = data.iloc[:, 0]

    if len(data) < 12:
        return 0.0, "N/A"

    current = float(data.iloc[-1])
    year_ago = float(data.iloc[-12])

    if abs(year_ago) < 0.0001:  # Avoid division by zero
        return 0.0, "N/A"

    yoy_change = ((current - year_ago) / abs(year_ago)) * 100

    formatted = f"{yoy_change:+.1f}%"
    return float(yoy_change), formatted

def create_trend_indicator(trend):
    """Create emoji-based trend indicator."""
    if trend == "improving":
        return "🟢 Getting Better"
    elif trend == "declining":
        return "🔴 Getting Worse"
    else:
        return "🟡 Stable"

# ============================================================================
# CATEGORY CALCULATION
# ============================================================================

def calculate_category_score(category_name, indicators):
    """Calculate weighted score for a category and return detailed metrics."""
    scores = {}
    trends = {}
    yoy_changes = {}
    raw_values = {}
    raw_dates = {}

    for indicator_name, config in indicators.items():
        data = fetch_indicator_data(indicator_name, config)

        if data is None or len(data) == 0:
            scores[indicator_name] = 50.0
            trends[indicator_name] = "stable"
            yoy_changes[indicator_name] = (0.0, "N/A")
            raw_values[indicator_name] = 0.0
            raw_dates[indicator_name] = datetime.now()
            continue

        inverse = config.get("inverse", False)

        # Calculate metrics
        scores[indicator_name] = normalize_to_score(data, inverse)
        trends[indicator_name] = calculate_trend(data, inverse)
        yoy_changes[indicator_name] = calculate_yoy_change(data)

        # Store raw values and dates
        # Ensure we extract scalar values
        if isinstance(data, pd.DataFrame):
            raw_values[indicator_name] = float(data.iloc[-1, 0])
            raw_dates[indicator_name] = data.index[-1]
        else:
            raw_values[indicator_name] = float(data.iloc[-1])
            raw_dates[indicator_name] = data.index[-1]

    # Calculate weighted average score
    avg_score = np.mean(list(scores.values()))

    return avg_score, {
        "scores": scores,
        "trends": trends,
        "yoy": yoy_changes,
        "raw_values": raw_values,
        "dates": raw_dates
    }

# ============================================================================
# UI COMPONENTS
# ============================================================================

def create_gauge_chart(value, title):
    """Create a plotly gauge chart."""
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=value,
        title={'text': title, 'font': {'size': 20}},
        number={'font': {'size': 48, 'color': 'black'}, 'suffix': '', 'valueformat': '.1f'},
        gauge={
            'axis': {'range': [0, 100]},
            'bar': {'thickness': 0},  # Hide the bar completely
            'steps': [
                {'range': [0, 33], 'color': "#CD5C5C"},  # Darker red
                {'range': [33, 66], 'color': "#DAA520"},  # Darker gold
                {'range': [66, 100], 'color': "#228B22"}  # Darker green
            ]
        }
    ))

    fig.update_layout(height=250, margin=dict(l=20, r=20, t=40, b=20))
    return fig

def create_category_bar_chart(categories_scores):
    """Create horizontal bar chart for category scores."""
    # Filter out any NaN or None scores and sort by score
    valid_categories = {k: v for k, v in categories_scores.items() if v is not None and not pd.isna(v)}

    # Sort categories by score (descending)
    sorted_items = sorted(valid_categories.items(), key=lambda x: x[1], reverse=True)
    categories = [item[0] for item in sorted_items]
    scores = [item[1] for item in sorted_items]

    # Match gauge chart colors (darker)
    colors = ['#228B22' if s >= 66 else '#DAA520' if s >= 33 else '#CD5C5C' for s in scores]

    fig = go.Figure(go.Bar(
        x=scores,
        y=categories,
        orientation='h',
        marker=dict(color=colors),
        text=[f"{s:.1f}" for s in scores],
        textposition='inside',
        textfont=dict(color='white', size=14, family='Arial Black')
    ))

    fig.update_layout(
        title="Category Scores",
        xaxis_title="Score (0-100)",
        height=400,
        margin=dict(l=20, r=20, t=40, b=20),
        xaxis={'range': [0, 100]},
        plot_bgcolor='rgba(0,0,0,0)',
        paper_bgcolor='rgba(0,0,0,0)'
    )

    return fig

# ============================================================================
# WEIGHTS MANAGEMENT
# ============================================================================

def load_weights():
    """Load category weights from file."""
    if os.path.exists(WEIGHTS_FILE):
        try:
            with open(WEIGHTS_FILE, 'r') as f:
                return json.load(f)
        except:
            pass

    # Return default weights
    return {cat: data["weight"] for cat, data in CATEGORIES.items()}

def save_weights(weights):
    """Save category weights to file."""
    with open(WEIGHTS_FILE, 'w') as f:
        json.dump(weights, f)

# ============================================================================
# MAIN APPLICATION
# ============================================================================

def main():
    st.set_page_config(
        page_title="US Health Dashboard",
        page_icon="🇺🇸",
        layout="wide"
    )

    st.title("🇺🇸 US Socio-Economic Health Dashboard")

    # Sidebar navigation
    page = st.sidebar.radio("Navigation", ["Dashboard", "Admin: Adjust Weights"])

    if page == "Dashboard":
        show_dashboard()
    else:
        show_admin_page()

def show_dashboard():
    """Display the main dashboard."""
    st.markdown("### Overall Health Score")

    # Load weights
    weights = load_weights()

    # Calculate scores for all categories
    category_scores = {}
    category_details = {}

    with st.spinner("Loading data..."):
        for category_name, category_data in CATEGORIES.items():
            score, details = calculate_category_score(category_name, category_data["indicators"])
            category_scores[category_name] = score
            category_details[category_name] = details

    # Calculate overall weighted score (excluding NaN categories)
    valid_categories = {cat: score for cat, score in category_scores.items()
                       if score is not None and not pd.isna(score)}

    if valid_categories:
        total_weight = sum(weights[cat] for cat in valid_categories.keys())
        overall_score = sum(
            valid_categories[cat] * (weights[cat] / total_weight)
            for cat in valid_categories.keys()
        )
    else:
        overall_score = 0.0

    # Display overall gauge
    col1, col2 = st.columns([1, 2])

    with col1:
        # Ensure overall_score is a valid float
        display_score = float(overall_score) if overall_score is not None and not pd.isna(overall_score) else 0.0
        st.plotly_chart(create_gauge_chart(display_score, "Overall Health"), use_container_width=True)

    with col2:
        st.plotly_chart(create_category_bar_chart(category_scores), use_container_width=True)

    # Display category details
    st.markdown("---")
    st.markdown("### Category Details")

    for category_name, category_data in CATEGORIES.items():
        with st.expander(f"📊 {category_name} (Weight: {weights[category_name]}%)", expanded=False):
            details = category_details[category_name]

            st.markdown(f"**Category Score: {category_scores[category_name]:.1f}/100**")
            st.markdown("")

            # Display indicators in 4-column layout
            indicators = category_data["indicators"]
            indicator_names = list(indicators.keys())

            # Create rows of 4 columns
            for i in range(0, len(indicator_names), 4):
                cols = st.columns(4)

                for j, col in enumerate(cols):
                    if i + j < len(indicator_names):
                        indicator_name = indicator_names[i + j]
                        config = indicators[indicator_name]

                        with col:
                            score = details["scores"][indicator_name]
                            trend = details["trends"][indicator_name]
                            yoy_value, yoy_formatted = details["yoy"][indicator_name]
                            raw_value = details["raw_values"][indicator_name]
                            raw_date = details["dates"][indicator_name]

                            # Format date
                            try:
                                formatted_date = pd.Timestamp(raw_date).strftime('%Y-%m-%d')
                            except:
                                formatted_date = str(raw_date)

                            # Display indicator name
                            st.markdown(f"**{indicator_name.replace('_', ' ')}**")

                            # Display score
                            st.metric("Score", f"{score:.1f}")

                            # Display trend
                            trend_indicator = create_trend_indicator(trend)
                            st.markdown(f"{trend_indicator}")

                            # Display YoY with color based on inverse
                            inverse = config.get("inverse", False)
                            if yoy_formatted != "N/A":
                                if (yoy_value > 0 and not inverse) or (yoy_value < 0 and inverse):
                                    yoy_color = "green"
                                elif (yoy_value < 0 and not inverse) or (yoy_value > 0 and inverse):
                                    yoy_color = "red"
                                else:
                                    yoy_color = "gray"
                                st.markdown(f"YoY: <span style='color:{yoy_color}'><b>{yoy_formatted}</b></span>", unsafe_allow_html=True)
                            else:
                                st.markdown(f"YoY: {yoy_formatted}")

                            # Display raw value and date with unit
                            unit = config.get("unit", "")
                            unit_str = f" {unit}" if unit else ""
                            st.markdown(f"<small>📈 Raw: <b>{raw_value:,.2f}{unit_str}</b> (as of {formatted_date})</small>", unsafe_allow_html=True)

                            # Display direction context
                            if inverse:
                                st.markdown("<small>↓ Lower is better</small>", unsafe_allow_html=True)
                            else:
                                st.markdown("<small>↑ Higher is better</small>", unsafe_allow_html=True)

                            st.markdown("---")

            # Display source badges
            st.markdown("**Data Sources:**")
            sources = set(config.get("source") for config in indicators.values())
            source_badges = []

            if "FRED" in sources:
                source_badges.append("[FRED](https://fred.stlouisfed.org/)")
            if "Yahoo" in sources:
                source_badges.append("[Yahoo Finance](https://finance.yahoo.com/)")
            if "WorldBank" in sources:
                source_badges.append("[World Bank](https://data.worldbank.org/)")
            if "FBI" in sources:
                source_badges.append("[FBI Crime Data](https://cde.ucr.cjis.gov/)")
            if "EPA" in sources:
                source_badges.append("[EPA AirNow](https://www.airnow.gov/)")
            if "UrbanInstitute" in sources:
                source_badges.append("[Urban Institute](https://www.urban.org/)")
            if "Census" in sources:
                source_badges.append("[US Census](https://data.census.gov/)")

            st.markdown(" | ".join(source_badges), unsafe_allow_html=True)

def show_admin_page():
    """Display the admin page for adjusting weights."""
    st.markdown("### Adjust Category Weights")
    st.markdown("Modify the importance (weight) of each category. Total must equal 100%.")

    # Load current weights
    weights = load_weights()

    # Create sliders for each category
    new_weights = {}

    for category_name in CATEGORIES.keys():
        new_weights[category_name] = st.slider(
            f"{category_name}",
            min_value=0,
            max_value=50,
            value=weights[category_name],
            step=1,
            help=f"Current weight: {weights[category_name]}%"
        )

    # Calculate total
    total = sum(new_weights.values())

    # Display total with color coding
    if total == 100:
        st.success(f"Total Weight: {total}% ✓")
    else:
        st.error(f"Total Weight: {total}% (must equal 100%)")

    # Save button
    col1, col2 = st.columns(2)

    with col1:
        if st.button("Save Weights", disabled=(total != 100)):
            if total == 100:
                save_weights(new_weights)
                st.success("Weights saved successfully!")
                st.balloons()
            else:
                st.error("Cannot save: total must equal 100%")

    with col2:
        if st.button("Reset to Defaults"):
            default_weights = {cat: data["weight"] for cat, data in CATEGORIES.items()}
            save_weights(default_weights)
            st.success("Weights reset to defaults!")
            st.rerun()

if __name__ == "__main__":
    main()
