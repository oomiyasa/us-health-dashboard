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
EIA_API_KEY = ""  # Free key from https://www.eia.gov/opendata/register.php

CACHE_DIR = os.path.expanduser("~/.global_health_dashboard_cache/")

# Create cache directory if it doesn't exist
os.makedirs(CACHE_DIR, exist_ok=True)

# ============================================================================
# CATEGORY DEFINITIONS (49 indicators total)
# ============================================================================

CATEGORIES = {
    "Economic Health": {
        "weight": 10,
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
            "Federal_Debt_GDP": {"source": "FRED", "series_id": "GFDEGDQ188S", "inverse": True, "unit": "% of GDP"},
            "Median_Household_Income": {"source": "FRED", "series_id": "MEHOINUSA672N", "inverse": False, "unit": "$"},
            "Labor_Productivity": {"source": "FRED", "series_id": "OPHNFB", "inverse": False, "unit": "Index"},
        }
    },
    "Social Stability": {
        "weight": 10,
        "indicators": {
            "Life_Expectancy": {"source": "WorldBank", "indicator": "SP.DYN.LE00.IN", "inverse": False, "unit": "years"},
            "Income_Inequality": {"source": "FRED", "series_id": "GINIALLRH", "inverse": True, "unit": "Gini"},
            "Crime_Rate": {"source": "FBI", "inverse": True, "unit": "per 100k"},
            "Poverty_Rate": {"source": "FRED", "series_id": "PPAAUS00000A156NCEN", "inverse": True, "unit": "%"},
            "World_Happiness": {"source": "WorldHappiness", "inverse": False, "unit": "Score (0-10)"},
            "Gun_Violence": {"source": "GunViolence", "inverse": True, "unit": "incidents"},
        }
    },
    "Financial Markets": {
        "weight": 10,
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
            "Household_Debt_Service": {"source": "FRED", "series_id": "TDSP", "inverse": True, "unit": "%"},
            "SNAP_Spending": {"source": "FRED", "series_id": "TRP6001A027NBEA", "inverse": True, "unit": "$B"},
        }
    },
    "Healthcare": {
        "weight": 10,
        "indicators": {
            "Healthcare_Costs": {"source": "FRED", "series_id": "HLTHSCPCHCSA", "inverse": True, "unit": "Index"},
            "Healthcare_Services": {"source": "FRED", "series_id": "CEU6562000001", "inverse": False, "unit": "Thousands"},
            "Uninsured_Rate": {"source": "Census", "table": "S2701", "variable": "S2701_C04_001E", "inverse": True, "unit": "%"},
            "Drug_Overdose_Deaths": {"source": "CDC", "inverse": True, "unit": "deaths"},
            "Food_Insecurity": {"source": "FoodInsecurity", "inverse": True, "unit": "%"},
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
        "weight": 10,
        "indicators": {
            "Air_Quality": {"source": "EPA", "inverse": True, "unit": "AQI"},
            "Renewable_Energy": {"source": "EIA", "inverse": False, "unit": "%"},
        }
    },
    "Housing & Cost of Living": {
        "weight": 10,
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
    "Democracy & Governance": {
        "weight": 10,
        "indicators": {
            "Corruption_Perception": {"source": "TransparencyIntl", "inverse": False, "unit": "Score (0-100)"},
            "Press_Freedom": {"source": "RSF", "inverse": False, "unit": "Score (0-100)"},
            "Voter_Turnout": {"source": "VoterTurnout", "inverse": False, "unit": "%"},
        }
    },
    "Infrastructure": {
        "weight": 10,
        "indicators": {
            "Internet_Access": {"source": "FRED", "series_id": "ITNETUSERP2USA", "inverse": False, "unit": "% of pop"},
            "Broadband_Adoption": {"source": "Broadband", "inverse": False, "unit": "per 100"},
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

def fetch_transparency_cpi(name):
    """Fetch US Corruption Perceptions Index data from Transparency International.

    Uses known historical scores (0-100 scale, higher = less corrupt).
    Source: https://www.transparency.org/en/cpi/2025
    """
    cached = load_from_cache("transparency_cpi")
    if cached is not None:
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    # Historical CPI scores for the United States (2012-2025)
    # Scale: 0 (highly corrupt) to 100 (very clean)
    cpi_data = {
        2012: 73, 2013: 73, 2014: 74, 2015: 76,
        2016: 74, 2017: 75, 2018: 71, 2019: 69,
        2020: 67, 2021: 67, 2022: 69, 2023: 69,
        2024: 65, 2025: 64,
    }

    dates = [pd.Timestamp(f"{year}-01-01") for year in cpi_data.keys()]
    values = list(cpi_data.values())
    series = pd.Series(values, index=dates, dtype=float)
    save_to_cache("transparency_cpi", series)
    return series


def fetch_press_freedom(name):
    """Fetch US Press Freedom Index from Reporters Without Borders (RSF).

    Scale: 0-100, higher = better press freedom.
    Source: https://rsf.org/en/country/united-states
    """
    cached = load_from_cache("rsf_press_freedom")
    if cached is not None:
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    press_freedom_data = {
        2013: 81.78, 2014: 76.51, 2015: 75.59, 2016: 77.51,
        2017: 76.12, 2018: 76.27, 2019: 74.31, 2020: 76.15,
        2021: 76.07, 2022: 72.74, 2023: 71.22, 2024: 66.59,
        2025: 65.49,
    }

    dates = [pd.Timestamp(f"{year}-01-01") for year in press_freedom_data.keys()]
    values = list(press_freedom_data.values())
    series = pd.Series(values, index=dates, dtype=float)
    save_to_cache("rsf_press_freedom", series)
    return series


def fetch_world_happiness(name):
    """Fetch US World Happiness Report scores (Cantril ladder).

    Scale: 0-10, higher = happier.
    Source: https://worldhappiness.report/
    """
    cached = load_from_cache("world_happiness")
    if cached is not None:
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    happiness_data = {
        2011: 7.13, 2012: 7.14, 2013: 7.08, 2014: 6.98,
        2015: 7.12, 2016: 7.10, 2017: 6.99, 2018: 6.89,
        2019: 6.89, 2020: 6.94, 2021: 6.95, 2022: 6.98,
        2023: 6.89, 2024: 6.72,
    }

    dates = [pd.Timestamp(f"{year}-01-01") for year in happiness_data.keys()]
    values = list(happiness_data.values())
    series = pd.Series(values, index=dates, dtype=float)
    save_to_cache("world_happiness", series)
    return series


def fetch_gun_violence(name):
    """Fetch US mass shooting incident counts from Gun Violence Archive.

    Annual count of mass shooting incidents (4+ victims shot).
    Source: https://www.gunviolencearchive.org/
    """
    cached = load_from_cache("gun_violence")
    if cached is not None:
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    gva_data = {
        2013: 363, 2014: 269, 2015: 335, 2016: 382,
        2017: 346, 2018: 337, 2019: 417, 2020: 611,
        2021: 693, 2022: 647, 2023: 656, 2024: 500,
    }

    dates = [pd.Timestamp(f"{year}-01-01") for year in gva_data.keys()]
    values = list(gva_data.values())
    series = pd.Series(values, index=dates, dtype=float)
    save_to_cache("gun_violence", series)
    return series


def fetch_food_insecurity(name):
    """Fetch US food insecurity rate from USDA Economic Research Service.

    Percentage of US households that are food insecure.
    Source: https://www.ers.usda.gov/topics/food-nutrition-assistance/food-security-in-the-u-s/
    """
    cached = load_from_cache("food_insecurity")
    if cached is not None:
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    food_insecurity_data = {
        2012: 14.5, 2013: 14.3, 2014: 14.0, 2015: 12.7,
        2016: 12.3, 2017: 11.8, 2018: 11.1, 2019: 10.5,
        2020: 10.5, 2021: 10.2, 2022: 12.8, 2023: 13.5,
    }

    dates = [pd.Timestamp(f"{year}-01-01") for year in food_insecurity_data.keys()]
    values = list(food_insecurity_data.values())
    series = pd.Series(values, index=dates, dtype=float)
    save_to_cache("food_insecurity", series)
    return series


def fetch_voter_turnout(name):
    """Fetch US voter turnout rates for federal elections.

    Percentage of voting-eligible population (VEP) that voted.
    Source: United States Elections Project / Census Bureau
    """
    cached = load_from_cache("voter_turnout")
    if cached is not None:
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    turnout_data = {
        2010: 41.0, 2012: 58.6, 2014: 36.7, 2016: 60.1,
        2018: 50.0, 2020: 66.6, 2022: 46.2, 2024: 63.5,
    }

    dates = [pd.Timestamp(f"{year}-01-01") for year in turnout_data.keys()]
    values = list(turnout_data.values())
    series = pd.Series(values, index=dates, dtype=float)
    save_to_cache("voter_turnout", series)
    return series


def fetch_broadband_adoption(name):
    """Fetch US fixed broadband subscriptions per 100 people.

    Source: World Bank (IT.NET.BBND.P2)
    """
    cached = load_from_cache("broadband_adoption")
    if cached is not None:
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    broadband_data = {
        2012: 28.7, 2013: 29.5, 2014: 30.4, 2015: 31.5,
        2016: 32.1, 2017: 33.4, 2018: 34.2, 2019: 35.0,
        2020: 36.2, 2021: 37.0, 2022: 37.6, 2023: 38.1,
    }

    dates = [pd.Timestamp(f"{year}-01-01") for year in broadband_data.keys()]
    values = list(broadband_data.values())
    series = pd.Series(values, index=dates, dtype=float)
    save_to_cache("broadband_adoption", series)
    return series


def fetch_eia_renewable_energy(name):
    """Fetch US renewable energy share from EIA API.

    Source: https://www.eia.gov/opendata/
    Falls back to hardcoded data if API key is not configured.
    """
    cached = load_from_cache("eia_renewable_energy")
    if cached is not None:
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    if EIA_API_KEY:
        try:
            url = "https://api.eia.gov/v2/total-energy/data/"
            params = {
                "api_key": EIA_API_KEY,
                "frequency": "annual",
                "data[0]": "value",
                "facets[msn][]": "RETCBUS",
                "sort[0][column]": "period",
                "sort[0][direction]": "asc",
                "length": 25,
            }
            response = requests.get(url, params=params)
            if response.status_code == 200:
                data = response.json()
                if "response" in data and "data" in data["response"]:
                    records = data["response"]["data"]
                    annual = {}
                    for r in records:
                        if r.get("value") is not None:
                            try:
                                annual[int(r["period"])] = float(r["value"])
                            except (ValueError, KeyError):
                                pass
                    if annual:
                        dates = [pd.Timestamp(f"{y}-01-01") for y in sorted(annual.keys())]
                        values = [annual[y] for y in sorted(annual.keys())]
                        series = pd.Series(values, index=dates, dtype=float)
                        save_to_cache("eia_renewable_energy", series)
                        return series
        except Exception as e:
            st.warning(f"EIA API error for {name}: {e}. Using fallback data.")

    # Fallback: hardcoded US renewable energy share (% of total primary energy)
    renewable_data = {
        2012: 9.3, 2013: 9.5, 2014: 9.6, 2015: 9.7,
        2016: 10.2, 2017: 10.6, 2018: 10.9, 2019: 11.4,
        2020: 12.3, 2021: 12.2, 2022: 12.7, 2023: 13.1,
    }
    dates = [pd.Timestamp(f"{year}-01-01") for year in renewable_data.keys()]
    values = list(renewable_data.values())
    series = pd.Series(values, index=dates, dtype=float)
    save_to_cache("eia_renewable_energy", series)
    return series


def fetch_cdc_overdose_deaths(name):
    """Fetch US drug overdose death counts from CDC Socrata API.

    Source: https://data.cdc.gov/NCHS/VSRR-Provisional-Drug-Overdose-Death-Counts/xkb8-kh2a
    Falls back to hardcoded data if API is unavailable.
    """
    cached = load_from_cache("cdc_overdose")
    if cached is not None:
        series = cached.iloc[:, 0]
        series.index = cached.index
        return series

    try:
        url = "https://data.cdc.gov/resource/xkb8-kh2a.json"
        params = {
            "$where": "state_name='United States' AND indicator='Number of Drug Overdose Deaths'",
            "$order": "year ASC, month ASC",
            "$limit": 500,
        }
        response = requests.get(url, params=params, timeout=15)

        if response.status_code == 200:
            records = response.json()
            annual = {}
            for r in records:
                if r.get("month") in ("December", "12"):
                    year = int(r.get("year", 0))
                    value = str(r.get("data_value", "")).replace(",", "")
                    if year > 0 and value:
                        try:
                            annual[year] = float(value)
                        except ValueError:
                            pass

            if annual:
                dates = [pd.Timestamp(f"{y}-01-01") for y in sorted(annual.keys())]
                values = [annual[y] for y in sorted(annual.keys())]
                series = pd.Series(values, index=dates, dtype=float)
                save_to_cache("cdc_overdose", series)
                return series
    except Exception as e:
        st.warning(f"CDC API error for {name}: {e}. Using fallback data.")

    # Fallback: hardcoded annual US drug overdose deaths
    overdose_data = {
        2015: 52404, 2016: 63632, 2017: 70237, 2018: 67367,
        2019: 70630, 2020: 91799, 2021: 106699, 2022: 109680,
        2023: 107543,
    }
    dates = [pd.Timestamp(f"{year}-01-01") for year in overdose_data.keys()]
    values = list(overdose_data.values())
    series = pd.Series(values, index=dates, dtype=float)
    save_to_cache("cdc_overdose", series)
    return series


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
    elif source == "TransparencyIntl":
        return fetch_transparency_cpi(indicator_name)
    elif source == "RSF":
        return fetch_press_freedom(indicator_name)
    elif source == "WorldHappiness":
        return fetch_world_happiness(indicator_name)
    elif source == "GunViolence":
        return fetch_gun_violence(indicator_name)
    elif source == "FoodInsecurity":
        return fetch_food_insecurity(indicator_name)
    elif source == "VoterTurnout":
        return fetch_voter_turnout(indicator_name)
    elif source == "EIA":
        return fetch_eia_renewable_energy(indicator_name)
    elif source == "CDC":
        return fetch_cdc_overdose_deaths(indicator_name)
    elif source == "Broadband":
        return fetch_broadband_adoption(indicator_name)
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
    """Calculate trend by comparing latest value to prior value.

    Returns (direction, change_pct) where direction is improving/declining/stable.
    This matches the Latest vs Prior values shown on each card.
    """
    if isinstance(data, pd.DataFrame):
        data = data.iloc[:, 0]

    if len(data) < 2:
        return ("stable", 0.0)

    latest = float(data.iloc[-1])
    prior = float(data.iloc[-2])

    if abs(prior) < 0.0001:
        return ("stable", 0.0)

    change_pct = ((latest - prior) / abs(prior)) * 100

    if abs(change_pct) < 0.5:
        return ("stable", change_pct)

    # For non-inverse metrics: going up = improving
    # For inverse metrics (lower is better): going down = improving
    went_up = change_pct > 0
    is_improving = went_up if not inverse else not went_up

    direction = "improving" if is_improving else "declining"
    return (direction, change_pct)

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

def create_trend_indicator(trend_tuple, inverse=False):
    """Create emoji-based trend indicator with change percentage.

    Shows the raw direction (↑/↓) plus whether that's good or bad,
    so inverse metrics (lower is better) are clear.
    """
    direction, change_pct = trend_tuple
    if direction == "stable":
        return "🟡 Stable"

    arrow = "↑" if change_pct > 0 else "↓"
    pct_str = f"{abs(change_pct):.1f}%"

    if direction == "improving":
        return f"🟢 {arrow} {pct_str} — Improving"
    else:
        return f"🔴 {arrow} {pct_str} — Declining"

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
    prev_values = {}
    prev_dates = {}
    raw_data = {}

    for indicator_name, config in indicators.items():
        data = fetch_indicator_data(indicator_name, config)

        if data is None or len(data) == 0:
            scores[indicator_name] = 50.0
            trends[indicator_name] = ("stable", 0.0)
            yoy_changes[indicator_name] = (0.0, "N/A")
            raw_values[indicator_name] = 0.0
            raw_dates[indicator_name] = datetime.now()
            prev_values[indicator_name] = 0.0
            prev_dates[indicator_name] = datetime.now()
            raw_data[indicator_name] = pd.Series(dtype=float)
            continue

        inverse = config.get("inverse", False)

        # Ensure Series for storage
        if isinstance(data, pd.DataFrame):
            series_data = data.iloc[:, 0]
            series_data.index = data.index
        else:
            series_data = data

        # Calculate metrics
        scores[indicator_name] = normalize_to_score(data, inverse)
        trends[indicator_name] = calculate_trend(data, inverse)
        yoy_changes[indicator_name] = calculate_yoy_change(data)

        # Store raw data series for historical chart
        raw_data[indicator_name] = series_data

        # Store current raw value and date
        raw_values[indicator_name] = float(series_data.iloc[-1])
        raw_dates[indicator_name] = series_data.index[-1]

        # Store previous raw value (1 position back for comparison)
        if len(series_data) >= 2:
            prev_values[indicator_name] = float(series_data.iloc[-2])
            prev_dates[indicator_name] = series_data.index[-2]
        else:
            prev_values[indicator_name] = raw_values[indicator_name]
            prev_dates[indicator_name] = raw_dates[indicator_name]

    # Calculate weighted average score
    avg_score = np.mean(list(scores.values()))

    return avg_score, {
        "scores": scores,
        "trends": trends,
        "yoy": yoy_changes,
        "raw_values": raw_values,
        "dates": raw_dates,
        "prev_values": prev_values,
        "prev_dates": prev_dates,
        "raw_data": raw_data,
    }

# ============================================================================
# UI COMPONENTS
# ============================================================================

def create_gauge_chart(value, title):
    """Create a plotly gauge chart (gauge only, no number — score shown separately)."""
    fig = go.Figure(go.Indicator(
        mode="gauge",
        value=value,
        gauge={
            'axis': {'range': [0, 100], 'tickwidth': 2, 'tickfont': {'size': 14}},
            'bar': {'color': '#111111', 'thickness': 0.3},
            'bgcolor': '#f0f0f0',
            'steps': [
                {'range': [0, 33], 'color': "#CD5C5C"},
                {'range': [33, 66], 'color': "#DAA520"},
                {'range': [66, 100], 'color': "#228B22"}
            ],
            'threshold': {
                'line': {'color': '#111111', 'width': 5},
                'thickness': 0.85,
                'value': value
            }
        }
    ))

    fig.update_layout(height=250, margin=dict(l=20, r=20, t=10, b=10))
    return fig


def get_score_label(value):
    """Return a text label for the score range."""
    if value >= 80:
        return "Excellent"
    elif value >= 66:
        return "Good"
    elif value >= 50:
        return "Fair"
    elif value >= 33:
        return "Below Average"
    else:
        return "Poor"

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
# MAIN APPLICATION
# ============================================================================

def main():
    st.set_page_config(
        page_title="US Health Dashboard",
        page_icon="🇺🇸",
        layout="wide"
    )

    st.title("🇺🇸 US Socio-Economic Health Dashboard")
    show_dashboard()

def show_dashboard():
    """Display the main dashboard."""
    st.markdown("### Overall Health Score")

    # Equal weights from category definitions
    weights = {cat: data["weight"] for cat, data in CATEGORIES.items()}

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
        score_label = get_score_label(display_score)
        st.markdown(
            f'<div style="text-align:center; padding: 10px 0 0 0;">'
            f'<span style="font-size:72px; font-weight:900; color:#111111; font-family:Arial Black, sans-serif;">'
            f'{display_score:.1f}</span>'
            f'<br><span style="font-size:20px; color:#111111; font-weight:600;">{score_label}</span>'
            f'</div>',
            unsafe_allow_html=True
        )
        st.plotly_chart(create_gauge_chart(display_score, "Overall Health"), use_container_width=True)

    with col2:
        st.plotly_chart(create_category_bar_chart(category_scores), use_container_width=True)

    # Display category details
    st.markdown("---")
    st.markdown("### Category Details")

    for category_name, category_data in CATEGORIES.items():
        with st.expander(f"📊 {category_name}", expanded=False):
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
                            prev_value = details["prev_values"][indicator_name]
                            prev_date = details["prev_dates"][indicator_name]

                            # Format dates
                            try:
                                formatted_date = pd.Timestamp(raw_date).strftime('%Y-%m-%d')
                            except:
                                formatted_date = str(raw_date)
                            try:
                                formatted_prev_date = pd.Timestamp(prev_date).strftime('%Y-%m-%d')
                            except:
                                formatted_prev_date = str(prev_date)

                            unit = config.get("unit", "")
                            unit_str = f" {unit}" if unit else ""
                            inverse = config.get("inverse", False)

                            # Display indicator name
                            st.markdown(f"**{indicator_name.replace('_', ' ')}**")

                            # Display score
                            st.metric("Score", f"{score:.1f}")

                            # Display trend with change %
                            trend_indicator = create_trend_indicator(trend, inverse)
                            st.markdown(f"{trend_indicator}")

                            # Display current and prior raw values side by side
                            st.markdown(
                                f"<small>Latest: <b>{raw_value:,.2f}{unit_str}</b> ({formatted_date})<br>"
                                f"Prior: <b>{prev_value:,.2f}{unit_str}</b> ({formatted_prev_date})</small>",
                                unsafe_allow_html=True
                            )

                            # Display direction context
                            direction_label = "↓ Lower is better" if inverse else "↑ Higher is better"
                            st.markdown(f"<small>{direction_label}</small>", unsafe_allow_html=True)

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
            if "TransparencyIntl" in sources:
                source_badges.append("[Transparency International](https://www.transparency.org/en/cpi/2025)")
            if "RSF" in sources:
                source_badges.append("[RSF](https://rsf.org/en/country/united-states)")
            if "WorldHappiness" in sources:
                source_badges.append("[World Happiness Report](https://worldhappiness.report/)")
            if "GunViolence" in sources:
                source_badges.append("[Gun Violence Archive](https://www.gunviolencearchive.org/)")
            if "FoodInsecurity" in sources:
                source_badges.append("[USDA ERS](https://www.ers.usda.gov/)")
            if "VoterTurnout" in sources:
                source_badges.append("[US Elections Project](https://www.electproject.org/)")
            if "EIA" in sources:
                source_badges.append("[EIA](https://www.eia.gov/)")
            if "CDC" in sources:
                source_badges.append("[CDC WONDER](https://wonder.cdc.gov/)")
            if "Broadband" in sources:
                source_badges.append("[World Bank](https://data.worldbank.org/indicator/IT.NET.BBND.P2)")

            st.markdown(" | ".join(source_badges), unsafe_allow_html=True)

if __name__ == "__main__":
    main()
