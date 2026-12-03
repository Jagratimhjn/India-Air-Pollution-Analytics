
import sys
from pathlib import Path
from datetime import datetime, timezone

import requests
import pandas as pd

# Add the main project directory to Python's import path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from config.cities import CITIES

# Open-Meteo Air Quality API
API_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

def fetch_city_data(city_name, city_info):
    """
    Fetch hourly air-quality data for one Indian city.
    """

    params = {
        "latitude": city_info["latitude"],
        "longitude": city_info["longitude"],
        "hourly": [
            "pm10",
            "pm2_5",
            "nitrogen_dioxide",
            "sulphur_dioxide",
            "carbon_monoxide",
            "ozone"
        ],
        "past_days": 7,
        "forecast_days": 1,
        "timezone": "Asia/Kolkata"
    }

    response = requests.get(
        API_URL,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    hourly = data["hourly"]

    df = pd.DataFrame({
        "observed_at": hourly["time"],
        "pm25": hourly["pm2_5"],
        "pm10": hourly["pm10"],
        "no2": hourly["nitrogen_dioxide"],
        "so2": hourly["sulphur_dioxide"],
        "co": hourly["carbon_monoxide"],
        "o3": hourly["ozone"]
    })

    # Add city information
    df["city"] = city_name
    df["state"] = city_info["state"]
    df["latitude"] = city_info["latitude"]
    df["longitude"] = city_info["longitude"]

    # Add source information
    df["source"] = "Open-Meteo"

    df["fetched_at"] = datetime.now(timezone.utc)

    return df

def collect_all_cities():
    """
    Collect air-quality data for all configured cities.
    """

    all_data = []

    for city_name, city_info in CITIES.items():

        try:
            print(f"\nCollecting data for {city_name}...")

            city_df = fetch_city_data(
                city_name,
                city_info
            )

            all_data.append(city_df)

            print(
                f"Successfully collected "
                f"{len(city_df)} records for {city_name}"
            )

        except requests.exceptions.RequestException as error:

            print(
                f"API error for {city_name}: {error}"
            )

        except Exception as error:

            print(
                f"Unexpected error for {city_name}: {error}"
            )

    if not all_data:
        raise RuntimeError(
            "No air-quality data was collected."
        )

    final_df = pd.concat(
        all_data,
        ignore_index=True
    )

    return final_df

def save_data(df):
    """
    Save collected data into the raw data folder.
    """

    output_directory = PROJECT_ROOT / "data" / "raw"

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = (
        output_directory / "air_quality_data.csv"
    )

    df.to_csv(
        output_path,
        index=False
    )

    print("\nData saved successfully!")
    print("File location:", output_path)

def main():

    print("=" * 55)
    print("INDIA AIR POLLUTION DATA COLLECTION")
    print("=" * 55)

    df = collect_all_cities()

    print("\nCollection completed!")

    print("Total records:", len(df))

    print("\nCities collected:")
    print(df["city"].unique())

    print("\nSample data:")
    print(df.head())

    save_data(df)

if __name__ == "__main__":
    main()