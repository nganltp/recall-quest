"""Read library content from PostgreSQL."""

from psycopg.rows import dict_row
from backend.db.connection import get_connection
from backend.services.subject_icons import suggest_icon


def list_subjects():
    with get_connection() as connection, connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute("""
            SELECT s.id, s.name, s.description, s.icon,
                   count(DISTINCT t.id) AS topic_count,
                   count(DISTINCT st.id) AS subtopic_count,
                   count(DISTINCT q.id) AS question_count
            FROM subjects s
            LEFT JOIN topics t ON t.subject_id = s.id
            LEFT JOIN subtopics st ON st.topic_id = t.id
            LEFT JOIN questions q ON q.subtopic_id = st.id AND q.is_active
            GROUP BY s.id ORDER BY s.created_at DESC, s.id DESC
        """)
        return [dict(row, icon=row["icon"] if row["icon"] is not None else suggest_icon(row["name"])) for row in cursor.fetchall()]


def get_subject(subject_id):
    with get_connection() as connection, connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute("SELECT id, name, description, icon FROM subjects WHERE id = %s", (subject_id,))
        subject = cursor.fetchone()
        if subject is None:
            return None
        cursor.execute("SELECT id, name FROM topics WHERE subject_id = %s ORDER BY position, id", (subject_id,))
        subject["icon"] = subject["icon"] if subject["icon"] is not None else suggest_icon(subject["name"])
        subject["topics"] = cursor.fetchall()
        for topic in subject["topics"]:
            cursor.execute("""
                SELECT st.id, st.name, count(q.id) AS question_count FROM subtopics st
                LEFT JOIN questions q ON q.subtopic_id = st.id AND q.is_active
                WHERE st.topic_id = %s GROUP BY st.id ORDER BY st.position, st.id
            """, (topic["id"],))
            topic["subtopics"] = cursor.fetchall()
        return subject


def get_questions(subject_id=None):
    with get_connection() as connection, connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute("""
            SELECT q.id, q.content, q.options, q.correct_answer, q.explanation,
                   s.name AS subject_name, st.name AS subtopic_name
            FROM questions q JOIN subtopics st ON st.id = q.subtopic_id
            JOIN topics t ON t.id = st.topic_id JOIN subjects s ON s.id = t.subject_id
            WHERE q.is_active AND q.type = 'single_choice'
              AND (%s::bigint IS NULL OR s.id = %s)
            ORDER BY q.id LIMIT 30
        """, (subject_id, subject_id))
        # Only expose questions using the supported zero-based answer format.
        return [q for q in cursor.fetchall() if isinstance(q["options"], list)
                and all(isinstance(option, str) for option in q["options"])
                and type(q["correct_answer"]) is int
                and 0 <= q["correct_answer"] < len(q["options"])]
