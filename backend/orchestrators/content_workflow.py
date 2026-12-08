"""LangGraph orchestration for content generation.

Generate a curriculum and questions, then persist the entire subject atomically.
"""

import sys
from collections.abc import Callable
from typing import NotRequired, Protocol, TypedDict

import psycopg
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from openai import APIConnectionError, APIStatusError

from backend.agents.curriculum_agent import Curriculum, CurriculumAgent
from backend.agents.question_agent import QuestionAgent, SubtopicQuestions
from backend.repositories.curriculum_repository import save_curriculum


class ContentState(TypedDict):
    subject: str
    curriculum: NotRequired[Curriculum]
    subject_id: NotRequired[int]
    questions: NotRequired[list[SubtopicQuestions]]


class CurriculumRunner(Protocol):
    def run(self, subject: str) -> Curriculum: ...


def build_content_workflow(
    curriculum_agent: CurriculumRunner | None = None,
    curriculum_saver: Callable[..., int] = save_curriculum,
    question_agent=None,
    progress=None,
) -> CompiledStateGraph:
    """Compile the graph; create the API client only when its node runs."""
    def generate_curriculum(state: ContentState) -> dict[str, Curriculum]:
        subject = state["subject"].strip()
        if not subject:
            raise ValueError("Subject must not be empty.")
        agent = curriculum_agent if curriculum_agent is not None else CurriculumAgent()
        if progress:
            progress("Generating curriculum")
        curriculum = agent.run(subject)
        curriculum.subject = subject
        return {"curriculum": curriculum}

    def generate_questions(state):
        agent = question_agent if question_agent is not None else QuestionAgent()
        return {"questions": agent.run(state["curriculum"], progress=progress)}

    def persist_curriculum(state: ContentState) -> dict[str, int]:
        if progress:
            progress("Saving subject, curriculum, and questions")
        return {"subject_id": curriculum_saver(state["curriculum"], state["questions"])}

    builder = StateGraph(ContentState)
    builder.add_node("curriculum", generate_curriculum)
    builder.add_node("save_curriculum", persist_curriculum)
    builder.add_node("questions", generate_questions)
    builder.add_edge(START, "curriculum")
    builder.add_edge("curriculum", "questions")
    builder.add_edge("questions", "save_curriculum")
    builder.add_edge("save_curriculum", END)
    return builder.compile()


def run_content_workflow(subject: str) -> ContentState:
    """Generate content using the shared workflow state."""
    return build_content_workflow().invoke({"subject": subject})


def main() -> None:
    try:
        subject = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else input("Enter a subject: ")
        state = run_content_workflow(subject)
        print(state["curriculum"].model_dump_json(indent=2))
        print(f"Saved curriculum: subject_id={state['subject_id']}", file=sys.stderr)
    except psycopg.Error as error:
        raise SystemExit(f"Could not save curriculum to PostgreSQL: {error}") from None
    except APIConnectionError:
        raise SystemExit("Could not connect to OpenAI. Check your connection and try again.")
    except APIStatusError as error:
        raise SystemExit(
            f"OpenAI returned HTTP {error.status_code}. Check your API key, quota, and model."
        )
    except ValueError as error:
        raise SystemExit(f"Error: {error}")
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("\nExited.")


if __name__ == "__main__":
    main()
