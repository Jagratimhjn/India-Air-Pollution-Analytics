
import os
import mysql.connector
import streamlit as st
from dotenv import load_dotenv
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Load .env when running locally
load_dotenv(PROJECT_ROOT / ".env")


def get_db_connection():

    # Read credentials from Streamlit Cloud Secrets,
    # or from local environment variables
    try:
        db_config = {
            "host": st.secrets["DB_HOST"],
            "port": int(st.secrets.get("DB_PORT", 3306)),
            "user": st.secrets["DB_USER"],
            "password": st.secrets["DB_PASSWORD"],
            "database": st.secrets["DB_NAME"],
        }
    except (KeyError, FileNotFoundError):
        db_config = {
            "host": os.getenv("DB_HOST", "localhost"),
            "port": int(os.getenv("DB_PORT", 3306)),
            "user": os.getenv("DB_USER", "root"),
            "password": os.getenv("DB_PASSWORD"),
            "database": os.getenv(
                "DB_NAME",
                "india_air_pollution_analytics_db"
            ),
        }

    return mysql.connector.connect(**db_config)
