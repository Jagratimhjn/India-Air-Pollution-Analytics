
import os
from pathlib import Path

import mysql.connector
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="India Air Pollution Analytics",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 India Air Pollution Analytics Dashboard")
st.caption(
    "Air quality estimates and forecasts for selected Indian cities"
)


# --------------------------------------------------
# DATABASE CONFIGURATION
# No config module import required
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent

load_dotenv(PROJECT_ROOT / ".env")


def get_db_connection():

    # Streamlit Cloud database credentials
    if "DB_HOST" in st.secrets:
        db_config = {
            "host": st.secrets["DB_HOST"],
            "port": int(st.secrets.get("DB_PORT", 3306)),
            "user": st.secrets["DB_USER"],
            "password": st.secrets["DB_PASSWORD"],
            "database": st.secrets["DB_NAME"]
        }

    # Local database credentials
    else:
        db_config = {
            "host": os.getenv("DB_HOST", "localhost"),
            "port": int(os.getenv("DB_PORT", 3306)),
            "user": os.getenv("DB_USER", "root"),
            "password": os.getenv("DB_PASSWORD"),
            "database": os.getenv(
                "DB_NAME",
                "india_air_pollution_analytics_db"
            )
        }

    return mysql.connector.connect(**db_config)


# --------------------------------------------------
# LOAD DATA FROM MYSQL
# --------------------------------------------------

@st.cache_data(ttl=300)
def load_data():

    connection = get_db_connection()

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                city,
                state,
                latitude,
                longitude,
                observed_at,
                pm25,
                pm10,
                no2,
                so2,
                co,
                o3,
                source,
                fetched_at,
                data_type,
                date,
                hour,
                day
            FROM city_air_quality_readings
            ORDER BY observed_at
        """)

        rows = cursor.fetchall()

        return pd.DataFrame(rows)

    finally:
        if "cursor" in locals():
            cursor.close()

        connection.close()


try:
    df = load_data()

except Exception as error:
    st.error("Unable to connect to the database or load data.")
    st.exception(error)
    st.stop()


if df.empty:
    st.warning("No air quality data found in the database.")
    st.stop()


# --------------------------------------------------
# DATA PREPARATION
# --------------------------------------------------

df["observed_at"] = pd.to_datetime(
    df["observed_at"],
    errors="coerce"
)

df["date"] = pd.to_datetime(
    df["date"],
    errors="coerce"
)

pollutants = [
    "pm25",
    "pm10",
    "no2",
    "so2",
    "co",
    "o3"
]

for pollutant in pollutants:
    df[pollutant] = pd.to_numeric(
        df[pollutant],
        errors="coerce"
    )


# --------------------------------------------------
# SIDEBAR FILTERS
# --------------------------------------------------

st.sidebar.header("Dashboard Filters")

valid_dates = df["date"].dropna()

if valid_dates.empty:
    st.error("No valid dates found in the database.")
    st.stop()

min_date = valid_dates.min().date()
max_date = valid_dates.max().date()

date_range = st.sidebar.date_input(
    "Select date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date = date_range
    end_date = date_range


cities = sorted(df["city"].dropna().unique())

selected_cities = st.sidebar.multiselect(
    "Select cities",
    cities,
    default=cities
)

data_types = sorted(df["data_type"].dropna().unique())

selected_data_types = st.sidebar.multiselect(
    "Select data type",
    data_types,
    default=data_types
)

selected_pollutant = st.sidebar.selectbox(
    "Select pollutant",
    pollutants,
    index=0
)


# --------------------------------------------------
# APPLY FILTERS
# --------------------------------------------------

filtered_df = df[
    (df["date"].dt.date >= start_date)
    & (df["date"].dt.date <= end_date)
    & (df["city"].isin(selected_cities))
    & (df["data_type"].isin(selected_data_types))
].copy()

if filtered_df.empty:
    st.warning("No data available for the selected filters.")
    st.stop()


# --------------------------------------------------
# OVERVIEW METRICS
# --------------------------------------------------

st.subheader("Air Quality Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Cities",
    filtered_df["city"].nunique()
)

col2.metric(
    "Average PM2.5",
    f"{filtered_df['pm25'].mean():.2f}"
)

col3.metric(
    "Average PM10",
    f"{filtered_df['pm10'].mean():.2f}"
)

col4.metric(
    "Total Records",
    f"{len(filtered_df):,}"
)


# --------------------------------------------------
# INDIA MAP
# --------------------------------------------------

st.subheader("City-wise Air Pollution Map")

map_df = (
    filtered_df.groupby(
        ["city", "state", "latitude", "longitude"],
        as_index=False
    )
    .agg(
        average_pollution=(selected_pollutant, "mean")
    )
    .dropna(
        subset=[
            "latitude",
            "longitude",
            "average_pollution"
        ]
    )
)

if not map_df.empty:

    fig_map = px.scatter_map(
        map_df,
        lat="latitude",
        lon="longitude",
        color="average_pollution",
        size="average_pollution",
        hover_name="city",
        hover_data={
            "state": True,
            "average_pollution": ":.2f",
            "latitude": False,
            "longitude": False
        },
        color_continuous_scale="Reds",
        size_max=25,
        zoom=3.4,
        center={
            "lat": 22.5,
            "lon": 82.0
        },
        map_style="open-street-map",
        title=f"Average {selected_pollutant.upper()} by City"
    )

    st.plotly_chart(
        fig_map,
        use_container_width=True
    )

else:
    st.info("No location data available for the map.")


# --------------------------------------------------
# CITY-WISE PM2.5 AND PM10 BAR CHART
# --------------------------------------------------

st.subheader("City-wise PM2.5 and PM10")

city_data = (
    filtered_df.groupby("city", as_index=False)
    .agg(
        PM2_5=("pm25", "mean"),
        PM10=("pm10", "mean")
    )
)

city_data = city_data.melt(
    id_vars="city",
    value_vars=["PM2_5", "PM10"],
    var_name="Pollutant",
    value_name="Average Concentration"
)

fig_bar = px.bar(
    city_data,
    x="city",
    y="Average Concentration",
    color="Pollutant",
    barmode="group",
    title="Average PM2.5 and PM10 by City"
)

st.plotly_chart(
    fig_bar,
    use_container_width=True
)


# --------------------------------------------------
# POLLUTION TREND LINE CHART
# --------------------------------------------------

st.subheader("Air Pollution Trend")

trend_data = (
    filtered_df.groupby("observed_at", as_index=False)
    .agg(
        average_pollution=(selected_pollutant, "mean")
    )
    .sort_values("observed_at")
)

fig_line = px.line(
    trend_data,
    x="observed_at",
    y="average_pollution",
    markers=True,
    title=f"{selected_pollutant.upper()} Trend Over Time"
)

st.plotly_chart(
    fig_line,
    use_container_width=True
)


# --------------------------------------------------
# OTHER POLLUTANTS BAR CHART
# --------------------------------------------------

st.subheader("Average Concentration of Pollutants")

pollutant_data = pd.DataFrame({
    "Pollutant": pollutants,
    "Average Concentration": [
        filtered_df[p].mean()
        for p in pollutants
    ]
}).dropna()

fig_pollutants = px.bar(
    pollutant_data,
    x="Pollutant",
    y="Average Concentration",
    title="Average Pollutant Concentrations"
)

st.plotly_chart(
    fig_pollutants,
    use_container_width=True
)


# --------------------------------------------------
# DATA TABLE
# --------------------------------------------------

st.subheader("Air Quality Data")

display_columns = [
    "city",
    "state",
    "observed_at",
    "pm25",
    "pm10",
    "no2",
    "so2",
    "co",
    "o3",
    "data_type"
]

st.dataframe(
    filtered_df[display_columns],
    use_container_width=True
)


# --------------------------------------------------
# DOWNLOAD DATA
# --------------------------------------------------

csv_data = filtered_df.to_csv(
    index=False
).encode("utf-8")

st.download_button(
    label="Download Filtered Data as CSV",
    data=csv_data,
    file_name="india_air_quality_data.csv",
    mime="text/csv"
)


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.caption(
    "Note: Data are Open-Meteo model estimates and forecasts, "
    "not official CPCB monitoring-station readings or official AQI."
)
