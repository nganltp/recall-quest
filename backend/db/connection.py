"""PostgreSQL connection configured through the project .env file."""

from pathlib import Path

import psycopg
from dotenv import load_dotenv


def get_connection() -> psycopg.Connection:
    """Open a connection using PG* environment variables; caller must close it."""
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    return psycopg.connect(connect_timeout=5)
