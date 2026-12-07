"""Persist a curriculum and its hierarchy in one transaction."""

from backend.agents.curriculum_agent import Curriculum
from backend.database import get_connection


def save_curriculum(curriculum: Curriculum) -> int:
    """Upsert by name, retaining existing content not present in this curriculum."""
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO public.subjects (name) VALUES (%s) "
                "ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name RETURNING id",
                (curriculum.subject.strip(),),
            )
            subject_id = cursor.fetchone()[0]
            for position, topic in enumerate(curriculum.topics):
                cursor.execute(
                    "INSERT INTO public.topics (subject_id, name, position) VALUES (%s, %s, %s) "
                    "ON CONFLICT (subject_id, name) DO UPDATE SET position = EXCLUDED.position "
                    "RETURNING id",
                    (subject_id, topic.name.strip(), position),
                )
                topic_id = cursor.fetchone()[0]
                for subposition, name in enumerate(topic.subtopics):
                    cursor.execute(
                        "INSERT INTO public.subtopics (topic_id, name, position) VALUES (%s, %s, %s) "
                        "ON CONFLICT (topic_id, name) DO UPDATE SET position = EXCLUDED.position",
                        (topic_id, name.strip(), subposition),
                    )
    return subject_id
