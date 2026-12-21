"""Apply additive schema changes required by the review workflow."""

from pathlib import Path
from backend.db.connection import get_connection


def migrate():
    with get_connection() as connection:
        connection.execute(Path(__file__).with_name("auth.sql").read_text())
        connection.execute("ALTER TABLE subjects ADD COLUMN IF NOT EXISTS icon text")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS content_drafts (
                id text PRIMARY KEY,
                payload jsonb NOT NULL,
                updated_at timestamptz NOT NULL DEFAULT now()
            )
        """)


if __name__ == "__main__":
    migrate()
    print("Schema is up to date.")
