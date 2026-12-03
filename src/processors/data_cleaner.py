
from pathlib import Path

import numpy as np
import pandas as pd


# Main project directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Input and output files
INPUT_FILE = PROJECT_ROOT / "data" / "raw" / "air_quality_data.csv"
OUTPUT_FILE = PROJECT_ROOT / "data" / "processed" / "cleaned_air_quality_data.csv"

# Pollutant columns
POLLUTANT_COLUMNS = [
    "pm25",
    "pm10",
    "no2",
    "so2",
    "co",
    "o3"
]


def clean_data():
    print("=" * 55)
    print("INDIA AIR POLLUTION DATA CLEANING")
    print("=" * 55)

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input file not found: {INPUT_FILE}"
        )

    # Load raw data
    df = pd.read_csv(INPUT_FILE)

    print("\nOriginal records:", len(df))

    # Convert observation timestamps
    df["observed_at"] = pd.to_datetime(
        df["observed_at"],
        errors="coerce"
    )

    # Convert collection timestamps
    df["fetched_at"] = pd.to_datetime(
        df["fetched_at"],
        errors="coerce",
        utc=True
    )

    # Remove records without essential information
    df = df.dropna(
        subset=["city", "observed_at"]
    )

    # Remove duplicate city and observation combinations
    df = df.drop_duplicates(
        subset=["city", "observed_at"]
    )

    # Convert pollutant columns to numeric values
    for column in POLLUTANT_COLUMNS:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

        # Negative pollutant readings are invalid
        df.loc[df[column] < 0, column] = np.nan

    # Convert timestamps to India local time
    observed_local = df["observed_at"].dt.tz_localize(
        "Asia/Kolkata"
    )

    fetched_local = df["fetched_at"].dt.tz_convert(
        "Asia/Kolkata"
    )

    # Identify historical estimates and forecast records
    df["data_type"] = np.where(
        observed_local <= fetched_local,
        "Historical estimate",
        "Forecast"
    )

    # Add useful date and time columns
    df["date"] = df["observed_at"].dt.date
    df["hour"] = df["observed_at"].dt.hour
    df["day"] = df["observed_at"].dt.day_name()

    # Sort records
    df = df.sort_values(
        by=["city", "observed_at"]
    ).reset_index(drop=True)

    # Create output directory
    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Save cleaned data
    df.to_csv(
        OUTPUT_FILE,
        index=False
    )

    print("\nDATA CLEANING COMPLETED")
    print("-" * 40)

    print("Cleaned records:", len(df))
    print("Total cities:", df["city"].nunique())

    print("\nRecords per city:")
    print(df.groupby("city").size())

    print("\nHistorical and forecast records:")
    print(df["data_type"].value_counts())

    print("\nMissing pollutant values:")
    print(df[POLLUTANT_COLUMNS].isna().sum())

    print("\nCleaned file saved at:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    clean_data()
