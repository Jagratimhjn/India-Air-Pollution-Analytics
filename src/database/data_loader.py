
import sys
from pathlib import Path

import pandas as pd
import mysql.connector

# Add project root to Python path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from config.db_config import get_db_connection

# File containing cleaned air-quality data
INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "cleaned_air_quality_data.csv"
)

# MySQL table
TABLE_NAME = "city_air_quality_readings"

COLUMNS = [
    "city",
    "state",
    "latitude",
    "longitude",
    "observed_at",
    "pm25",
    "pm10",
    "no2",
    "so2",
    "co",
    "o3",
    "source",
    "fetched_at",
    "data_type",
    "date",
    "hour",
    "day"
]

def load_data():
    connection = None
    cursor = None

    try:
        print("=" * 55)
        print("INDIA AIR POLLUTION - MYSQL DATA TRANSFER")
        print("=" * 55)

        # Check input file
        if not INPUT_FILE.exists():
            raise FileNotFoundError(
                f"Cleaned CSV not found: {INPUT_FILE}"
            )

        # Read cleaned CSV
        df = pd.read_csv(INPUT_FILE)

        print("\nCSV records found:", len(df))

        # Check required columns
        missing_columns = [
            column for column in COLUMNS
            if column not in df.columns
        ]

        if missing_columns:
            raise ValueError(
                f"Missing CSV columns: {missing_columns}"
            )

        # Convert observation time to MySQL DATETIME
        df["observed_at"] = pd.to_datetime(
            df["observed_at"],
            errors="raise"
        )

        # MySQL DATETIME does not store timezone information.
        # Store fetched_at as UTC without timezone information.
        df["fetched_at"] = pd.to_datetime(
            df["fetched_at"],
            errors="coerce",
            utc=True
        ).dt.tz_localize(None)

        # Convert date column
        df["date"] = pd.to_datetime(
            df["date"],
            errors="coerce"
        ).dt.date

        # Convert hour to integer where available
        df["hour"] = pd.to_numeric(
            df["hour"],
            errors="coerce"
        )

        # Replace pandas missing values with Python None
        df = df.where(pd.notna(df), None)

        # Prepare SQL statement
        placeholders = ", ".join(["%s"] * len(COLUMNS))
        column_names = ", ".join(COLUMNS)

        update_columns = [
            column for column in COLUMNS
            if column not in ["city", "observed_at"]
        ]

        update_clause = ", ".join(
            f"{column}=VALUES({column})"
            for column in update_columns
        )

        sql = f"""
            INSERT INTO {TABLE_NAME} ({column_names})
            VALUES ({placeholders})
            ON DUPLICATE KEY UPDATE {update_clause}
        """

        # Convert DataFrame rows to tuples
        records = []

        for row in df[COLUMNS].itertuples(
            index=False,
            name=None
        ):
            clean_row = tuple(
                value.to_pydatetime()
                if isinstance(value, pd.Timestamp)
                else int(value)
                if isinstance(value, (int,)) or (
                    hasattr(value, "item")
                    and isinstance(value.item(), int)
                )
                else value
                for value in row
            )

            records.append(clean_row)

        # Connect to MySQL
        connection = get_db_connection()
        cursor = connection.cursor()

        print("\nConnected to MySQL successfully.")

        # Insert records in batches
        batch_size = 500

        for start in range(0, len(records), batch_size):
            batch = records[start:start + batch_size]

            cursor.executemany(sql, batch)

            print(
                f"Processed {min(start + batch_size, len(records))}"
                f" of {len(records)} records"
            )

        # Save changes
        connection.commit()

        print("\nData transfer completed successfully!")

        # Verify records in database
        cursor.execute(
            f"SELECT COUNT(*) FROM {TABLE_NAME}"
        )

        total_records = cursor.fetchone()[0]

        cursor.execute(
            f"SELECT COUNT(DISTINCT city) FROM {TABLE_NAME}"
        )

        total_cities = cursor.fetchone()[0]

        print("\nMYSQL DATABASE SUMMARY")
        print("-" * 40)
        print("Total records in database:", total_records)
        print("Total cities:", total_cities)

        cursor.execute(
            f"""
            SELECT city, COUNT(*)
            FROM {TABLE_NAME}
            GROUP BY city
            ORDER BY city
            """
        )

        print("\nRecords per city:")

        for city, count in cursor.fetchall():
            print(f"{city}: {count}")

    except Exception as error:
        if connection is not None:
            connection.rollback()

        print("\nDATA TRANSFER FAILED!")
        print("Error:", error)

        raise

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None and connection.is_connected():
            connection.close()

        print("\nMySQL connection closed.")

if __name__ == "__main__":
    load_data()