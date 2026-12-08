import psycopg

from backend.db.connection import get_connection


def test_connection():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database(), current_user, 1")
            database, user, result = cursor.fetchone()
            assert result == 1
            print(f"Connected to PostgreSQL: database={database}, user={user}")


if __name__ == "__main__":
    try:
        test_connection()
    except psycopg.Error as error:
        raise SystemExit(f"Database connection failed: {error}") from None
