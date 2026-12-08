"""Validate user-reviewed content before saving it."""

from backend.agents.curriculum_agent import Curriculum
from backend.agents.question_agent import SubtopicQuestions

def validate_review(data, subject):
    """Validate editable names and reject empty or duplicate curriculum entries."""
    try:
        curriculum = Curriculum.model_validate(data)
    except ValueError:
        raise ValueError("Provide at least one topic with at least one subtopic each.") from None
    curriculum.subject = subject
    topic_names = set()
    for topic in curriculum.topics:
        topic.name = topic.name.strip()
        if not topic.name or len(topic.name) > 200:
            raise ValueError("Topic names must contain between 1 and 200 characters.")
        if topic.name.casefold() in topic_names:
            raise ValueError("Topic names must be unique.")
        topic_names.add(topic.name.casefold())
        topic.subtopics = [name.strip() for name in topic.subtopics]
        if any(not name or len(name) > 200 for name in topic.subtopics):
            raise ValueError("Subtopic names must contain between 1 and 200 characters.")
        if len({name.casefold() for name in topic.subtopics}) != len(topic.subtopics):
            raise ValueError("Subtopic names must be unique within each topic.")
    return curriculum


def validate_questions(data, curriculum):
    if not isinstance(data, dict) or not isinstance(data.get("questions"), list):
        raise ValueError("Provide a question list.")
    try:
        groups = [SubtopicQuestions.model_validate(group) for group in data["questions"]]
    except ValueError:
        raise ValueError("Each question needs text, four distinct options, a valid answer, an explanation, and difficulty.") from None
    seen = set()
    total = 0
    for group in groups:
        if not 0 <= group.topic_index < len(curriculum["topics"]):
            raise ValueError("Invalid question topic.")
        if not 0 <= group.subtopic_index < len(curriculum["topics"][group.topic_index]["subtopics"]):
            raise ValueError("Invalid question subtopic.")
        key = (group.topic_index, group.subtopic_index)
        if key in seen:
            raise ValueError("Duplicate question group.")
        seen.add(key)
        for question in group.questions:
            if not question.content.strip() or not question.explanation.strip():
                raise ValueError("Question text and explanation must not be blank.")
        total += len(group.questions)
    if not total:
        raise ValueError("Keep at least one question before saving.")
    return groups
