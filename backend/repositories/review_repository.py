"""Save approved curriculum and questions in separate atomic transactions."""

from psycopg.types.json import Jsonb
from backend.db.connection import get_connection


def save_approved_curriculum(curriculum, icon, job_id, job):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT payload FROM content_drafts WHERE id=%s FOR UPDATE", (job_id,))
            row = cursor.fetchone()
            if row is None or row[0]["status"] != "curriculum_review":
                raise ValueError("This curriculum is not awaiting review.")
            cursor.execute("INSERT INTO subjects (name, icon) VALUES (%s, %s) RETURNING id", (curriculum.subject, icon))
            subject_id = cursor.fetchone()[0]
            for i, topic in enumerate(curriculum.topics):
                cursor.execute("INSERT INTO topics (subject_id, name, position) VALUES (%s, %s, %s) RETURNING id", (subject_id, topic.name, i))
                topic_id = cursor.fetchone()[0]
                for j, name in enumerate(topic.subtopics):
                    cursor.execute("INSERT INTO subtopics (topic_id, name, position) VALUES (%s, %s, %s)", (topic_id, name, j))
            saved = dict(job, status="curriculum_saved", subject_id=subject_id, curriculum=curriculum.model_dump(), message="Curriculum saved. Generate questions when you are ready.")
            cursor.execute("UPDATE content_drafts SET payload=%s, updated_at=now() WHERE id=%s", (Jsonb(saved), job_id))
    return saved


def save_approved_questions(groups, job_id, job):
    with get_connection() as connection:
        # A draft row lock makes saving reviewed questions idempotent.
        row = connection.execute("SELECT payload FROM content_drafts WHERE id=%s FOR UPDATE", (job_id,)).fetchone()
        if row is None or row[0]["status"] != "questions_review":
            raise ValueError("These questions are not awaiting review.")
        subject_id = job["subject_id"]
        curriculum = job["curriculum"]
        for group in groups:
            topic = curriculum["topics"][group.topic_index]
            subtopic = topic["subtopics"][group.subtopic_index]
            row = connection.execute("""
                SELECT st.id FROM subtopics st JOIN topics t ON st.topic_id=t.id
                WHERE t.subject_id=%s AND t.name=%s AND st.name=%s
            """, (subject_id, topic["name"], subtopic)).fetchone()
            if not row:
                raise ValueError("The saved curriculum changed. Generate questions again.")
            for question in group.questions:
                connection.execute("""
                    INSERT INTO questions (subtopic_id, content, type, options, correct_answer, explanation, difficulty)
                    VALUES (%s, %s, 'single_choice', %s, %s, %s, %s)
                """, (row[0], question.content, Jsonb(question.options), Jsonb(question.correct_answer), question.explanation, question.difficulty))
        saved = dict(job, status="completed", message="Reviewed questions saved to your library.")
        connection.execute("UPDATE content_drafts SET payload=%s, updated_at=now() WHERE id=%s", (Jsonb(saved), job_id))
    return saved


def update_subject_icon(subject_id, icon):
    with get_connection() as connection:
        row = connection.execute("UPDATE subjects SET icon=%s WHERE id=%s RETURNING id", (icon, subject_id)).fetchone()
        if not row:
            raise ValueError("Subject not found.")


def delete_topic(subject_id, topic_id):
    """Delete a saved topic atomically, protecting practice history and active work."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id FROM topics WHERE id=%s AND subject_id=%s FOR UPDATE",
            (topic_id, subject_id),
        ).fetchone()
        if not row:
            raise ValueError("Topic not found in this subject.")
        drafts = connection.execute(
            "SELECT id, payload FROM content_drafts WHERE payload->>'subject_id'=%s FOR UPDATE",
            (str(subject_id),),
        ).fetchall()
        if any(job['status'] in ('queued', 'running', 'questions_review') for _, job in drafts):
            raise ValueError("Finish or discard the question draft before deleting a topic. Wait for any active generation to finish.")
        history = connection.execute("""
            SELECT 1 FROM answer_attempts a JOIN questions q ON q.id=a.question_id
            JOIN subtopics st ON st.id=q.subtopic_id WHERE st.topic_id=%s LIMIT 1
        """, (topic_id,)).fetchone()
        if history:
            raise ValueError("This topic has practice history and cannot be permanently deleted.")
        connection.execute("DELETE FROM questions WHERE subtopic_id IN (SELECT id FROM subtopics WHERE topic_id=%s)", (topic_id,))
        connection.execute("DELETE FROM subtopics WHERE topic_id=%s", (topic_id,))
        connection.execute("DELETE FROM topics WHERE id=%s AND subject_id=%s", (topic_id, subject_id))
        # Future generation must read the updated curriculum rather than an old snapshot.
        for job_id, job in drafts:
            if job['status'] == 'curriculum_saved':
                job.update(status='discarded', message='Curriculum changed. Start question generation from the saved subject.')
                connection.execute("UPDATE content_drafts SET payload=%s, updated_at=now() WHERE id=%s", (Jsonb(job), job_id))
