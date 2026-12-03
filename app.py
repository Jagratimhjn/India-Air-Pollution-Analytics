
import sys
from pathlib import Path

import streamlit as st
import pandas as pd
import plotly.express as px

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.db_config import get_db_connection


# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="India Air Pollution Analytics",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 India Air Pollution Analytics")
st.subheader("Air Quality Monitoring Across Indian Cities")


# --------------------------------------------------
# 2. LOAD DATA FROM MYSQL
# --------------------------------------------------

@st.cache_data(ttl=300)
def load_data():

    connection = get_db_connection()
    cursor = None

    query = """
        SELECT
            city, state, latitude, longitude,
            observed_at, pm25, pm10,
            no2, so2, co, o3,
            source, fetched_at, data_type
        FROM city_air_quality_readings
        ORDER BY observed_at
    """

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query)
        records = cursor.fetchall()
        df = pd.DataFrame(records)

    finally:
        if cursor is not None:
            cursor.close()
        connection.close()

    if not df.empty:
        df["observed_at"] = pd.to_datetime(df["observed_at"])
        df["date"] = df["observed_at"].dt.date

    return df


try:
    df = load_data()

except Exception as error:
    st.error("Unable to load data from MySQL.")
    st.exception(error)
    st.stop()

if df.empty:
    st.warning("No air-quality data available.")
    st.stop()


# --------------------------------------------------
# 3. SIMPLE SIDEBAR FILTERS
# --------------------------------------------------

st.sidebar.title("🔎 Filters")

# Date filter
min_date = df["date"].min()
max_date = df["date"].max()

selected_dates = st.sidebar.date_input(
    "Select Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

if not isinstance(selected_dates, (tuple, list)) or len(selected_dates) != 2:
    st.warning("Please select both start and end dates.")
    st.stop()

start_date, end_date = selected_dates

if start_date > end_date:
    st.warning("Start date cannot be after end date.")
    st.stop()


# City filter
cities = sorted(df["city"].dropna().unique())

selected_cities = st.sidebar.multiselect(
    "Select Cities",
    cities,
    default=cities
)


# Data type filter
data_types = sorted(df["data_type"].dropna().unique())

selected_data_types = st.sidebar.multiselect(
    "Select Data Type",
    data_types,
    default=data_types
)


# Pollutant filter
pollutant_options = {
    "PM2.5": "pm25",
    "PM10": "pm10",
    "NO2": "no2",
    "SO2": "so2",
    "CO": "co",
    "O3": "o3"
}

selected_pollutant = st.sidebar.selectbox(
    "Select Pollutant",
    list(pollutant_options.keys()),
    index=0
)

pollutant_column = pollutant_options[selected_pollutant]


# --------------------------------------------------
# 4. APPLY FILTERS
# --------------------------------------------------

if not selected_cities or not selected_data_types:
    st.warning("Please select at least one city and one data type.")
    st.stop()

filtered_df = df[
    (df["city"].isin(selected_cities))
    & (df["data_type"].isin(selected_data_types))
    & (df["date"] >= start_date)
    & (df["date"] <= end_date)
].copy()

if filtered_df.empty:
    st.warning("No records found for the selected filters.")
    st.stop()


# --------------------------------------------------
# 5. OVERVIEW METRICS
# --------------------------------------------------

st.header("📊 Air Quality Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Total Records",
    f"{len(filtered_df):,}"
)

col2.metric(
    "Cities Selected",
    filtered_df["city"].nunique()
)

average_pm25 = filtered_df["pm25"].mean()
average_pm10 = filtered_df["pm10"].mean()

col3.metric(
    "Average PM2.5",
    f"{average_pm25:.2f} µg/m³"
    if pd.notna(average_pm25) else "N/A"
)

col4.metric(
    "Average PM10",
    f"{average_pm10:.2f} µg/m³"
    if pd.notna(average_pm10) else "N/A"
)

st.info(
    "Data source: Open-Meteo Air Quality API. "
    "These are model-based pollutant estimates, not official "
    "CPCB monitoring-station measurements or official Indian AQI."
)


# --------------------------------------------------
# 6. INTERACTIVE INDIA MAP
# --------------------------------------------------

st.header("🗺️ India Air Pollution Map")

map_data = filtered_df.dropna(
    subset=["latitude", "longitude", pollutant_column]
).copy()

if not map_data.empty:

    map_data = (
        map_data.sort_values("observed_at")
        .groupby("city", as_index=False)
        .tail(1)
    )

    india_map = px.scatter_map(
        map_data,
        lat="latitude",
        lon="longitude",
        color=pollutant_column,
        hover_name="city",
        hover_data={
            "state": True,
            "pm25": ":.2f",
            "pm10": ":.2f",
            "no2": ":.2f",
            "so2": ":.2f",
            "co": ":.2f",
            "o3": ":.2f",
            "observed_at": True,
            "latitude": False,
            "longitude": False
        },
        color_continuous_scale="RdYlGn_r",
        zoom=3.4,
        center={"lat": 22.5, "lon": 79.0},
        map_style="open-street-map",
        height=550,
        title=f"Latest Available {selected_pollutant} by City"
    )

    india_map.update_traces(
        marker={"size": 16, "opacity": 0.85}
    )

    india_map.update_layout(
        margin={"r": 0, "t": 50, "l": 0, "b": 0}
    )

    st.plotly_chart(
        india_map,
        use_container_width=True
    )

else:
    st.warning("No valid location data available for the map.")


# --------------------------------------------------
# 7. CITY-WISE POLLUTION COMPARISON
# --------------------------------------------------

st.header("🏙️ City-wise Pollution Comparison")

city_comparison = (
    filtered_df.groupby("city", as_index=False)
    .agg(
        Average_PM25=("pm25", "mean"),
        Average_PM10=("pm10", "mean")
    )
)

comparison_chart = px.bar(
    city_comparison,
    x="city",
    y=["Average_PM25", "Average_PM10"],
    barmode="group",
    title="Average PM2.5 and PM10 by City",
    labels={
        "value": "Concentration (µg/m³)",
        "city": "City",
        "variable": "Pollutant"
    },
    color_discrete_sequence=["#2878B5", "#F28E2B"]
)

st.plotly_chart(
    comparison_chart,
    use_container_width=True
)


# --------------------------------------------------
# 8. POLLUTION TREND LINE CHART
# --------------------------------------------------

st.header("📈 Pollution Trends Over Time")

trend_city = st.selectbox(
    "Choose City for Trend Analysis",
    sorted(filtered_df["city"].unique())
)

trend_df = filtered_df[
    filtered_df["city"] == trend_city
].sort_values("observed_at")

trend_chart = px.line(
    trend_df,
    x="observed_at",
    y=pollutant_column,
    markers=True,
    title=f"{selected_pollutant} Trend - {trend_city}",
    labels={
        "observed_at": "Date and Time",
        pollutant_column: f"{selected_pollutant} Concentration"
    }
)

st.plotly_chart(
    trend_chart,
    use_container_width=True
)


# --------------------------------------------------
# 9. OTHER POLLUTANTS BAR CHART
# --------------------------------------------------

st.header("🧪 Pollutant Comparison by City")

pollutant_data = (
    filtered_df.groupby("city", as_index=False)
    .agg(
        Average_Concentration=(pollutant_column, "mean")
    )
)

pollutant_chart = px.bar(
    pollutant_data,
    x="city",
    y="Average_Concentration",
    color="Average_Concentration",
    color_continuous_scale="Blues",
    title=f"Average {selected_pollutant} by City",
    labels={
        "city": "City",
        "Average_Concentration": "Average Concentration"
    }
)

st.plotly_chart(
    pollutant_chart,
    use_container_width=True
)


# --------------------------------------------------
# 10. AIR QUALITY DATA TABLE
# --------------------------------------------------

st.header("📋 Air Quality Data Records")

display_df = filtered_df.sort_values(
    "observed_at",
    ascending=False
)

st.dataframe(
    display_df,
    use_container_width=True,
    hide_index=True
)


# --------------------------------------------------
# 11. DOWNLOAD DATA
# --------------------------------------------------

st.header("📥 Download Air Quality Data")

csv_data = display_df.to_csv(
    index=False
).encode("utf-8")

st.download_button(
    label="Download Filtered Data as CSV",
    data=csv_data,
    file_name="india_air_quality_data.csv",
    mime="text/csv"
)


# --------------------------------------------------
# 12. FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "India Air Pollution Analytics | "
    "Python | MySQL | Streamlit | Plotly"
)
