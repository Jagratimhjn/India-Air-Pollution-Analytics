
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from config.db_config import get_db_connection


def verify_database():

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        print("=" * 55)
        print("MYSQL DATABASE VERIFICATION")
        print("=" * 55)

        # Total records
        cursor.execute("""
            SELECT COUNT(*) AS total_records
            FROM city_air_quality_readings
        """)

        result = cursor.fetchone()
        print("\nTotal records:", result["total_records"])

        # Total cities
        cursor.execute("""
            SELECT COUNT(DISTINCT city) AS total_cities
            FROM city_air_quality_readings
        """)

        result = cursor.fetchone()
        print("Total cities:", result["total_cities"])

        # Records per city
        cursor.execute("""
            SELECT city, COUNT(*) AS total
            FROM city_air_quality_readings
            GROUP BY city
            ORDER BY city
        """)

        print("\nRecords per city:")

        for row in cursor.fetchall():
            print(row["city"], ":", row["total"])

        # Average PM2.5 per city
        cursor.execute("""
            SELECT
                city,
                ROUND(AVG(pm25), 2) AS average_pm25
            FROM city_air_quality_readings
            GROUP BY city
            ORDER BY average_pm25 DESC
        """)

        print("\nAverage PM2.5 by city (all stored records):")

        for row in cursor.fetchall():
            print(
                row["city"],
                ":",
                row["average_pm25"]
            )

        # Display sample records
        cursor.execute("""
            SELECT
                city,
                observed_at,
                pm25,
                pm10,
                data_type
            FROM city_air_quality_readings
            ORDER BY city, observed_at
            LIMIT 10
        """)

        print("\nSample database records:")

        for row in cursor.fetchall():
            print(row)

        print("\nDatabase verification completed!")

    except Exception as error:
        print("\nVerification failed:", error)
        raise

    finally:
        if cursor is not None:
            cursor.close()

        if connection is not None and connection.is_connected():
            connection.close()


if __name__ == "__main__":
    verify_database()
