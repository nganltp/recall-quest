"""Persist a curriculum and its hierarchy in one transaction."""

from backend.agents.curriculum_agent import Curriculum
from backend.db.connection import get_connection
from psycopg.types.json import Jsonb


def save_curriculum(curriculum: Curriculum, question_groups=None) -> int:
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
                        "ON CONFLICT (topic_id, name) DO UPDATE SET position = EXCLUDED.position RETURNING id",
                        (topic_id, name.strip(), subposition),
                    )
                    subtopic_id = cursor.fetchone()[0]
                    for group in question_groups or []:
                        if group.topic_index != position or group.subtopic_index != subposition:
                            continue
                        for question in group.questions:
                            cursor.execute(
                                "INSERT INTO questions (subtopic_id, content, type, options, "
                                "correct_answer, explanation, difficulty) "
                                "VALUES (%s, %s, 'single_choice', %s, %s, %s, %s)",
                                (subtopic_id, question.content, Jsonb(question.options),
                                 Jsonb(question.correct_answer), question.explanation, question.difficulty),
                            )
    return subject_id
