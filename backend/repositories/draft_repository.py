"""Persist review drafts separately from approved library content."""

from psycopg.types.json import Jsonb
from backend.db.connection import get_connection


def save_draft(job_id, job):
    with get_connection() as connection:
        connection.execute("""
            INSERT INTO content_drafts (id, payload) VALUES (%s, %s)
            ON CONFLICT (id) DO UPDATE SET payload = EXCLUDED.payload, updated_at = now()
        """, (job_id, Jsonb(job)))


def load_draft(job_id):
    with get_connection() as connection:
        row = connection.execute("SELECT payload FROM content_drafts WHERE id = %s", (job_id,)).fetchone()
        return row[0] if row else None


def list_drafts():
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT id, payload FROM content_drafts
            WHERE payload->>'status' NOT IN ('completed', 'discarded')
            ORDER BY updated_at DESC
        """).fetchall()
        return [dict(payload, id=job_id) for job_id, payload in rows]


def recover_interrupted_drafts():
    for job in list_drafts():
        if job["status"] in ("queued", "running"):
            job_id = job.pop("id")
            job.update(status="curriculum_saved" if job.get("subject_id") else "setup",
                       message="Generation was interrupted. You can start it again.")
            save_draft(job_id, job)
