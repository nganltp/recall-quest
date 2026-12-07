import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import APIConnectionError, APIStatusError, OpenAI
from pydantic import BaseModel, Field

from backend.prompts.curriculum_prompt import CURRICULUM_INSTRUCTIONS


class Topic(BaseModel):
    name: str = Field(description="An important knowledge area within the subject, in English.")
    subtopics: list[str] = Field(
        min_length=1,
        description="Concise English titles of essential review items within this topic.",
    )


class Curriculum(BaseModel):
    subject: str
    topics: list[Topic] = Field(min_length=1)


class CurriculumAgent:
    instructions = CURRICULUM_INSTRUCTIONS

    def __init__(self):
        load_dotenv(Path(__file__).resolve().parents[2] / ".env")
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key or not api_key.strip():
            raise ValueError("Set OPENAI_API_KEY in .env.")
        self.client = OpenAI(api_key=api_key.strip(), timeout=120.0, max_retries=1)
        self.model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

    def run(self, subject: str) -> Curriculum:
        subject = subject.strip()
        if not subject:
            raise ValueError("Subject must not be empty.")
        response = self.client.responses.parse(
            model=self.model,
            instructions=self.instructions,
            input=subject,
            text_format=Curriculum,
            max_output_tokens=6000,
        )
        if response.status != "completed" or response.output_parsed is None:
            raise ValueError("No complete curriculum was returned. Please try again.")
        return response.output_parsed


def main():
    try:
        if len(sys.argv) > 1:
            subject = " ".join(sys.argv[1:]).strip()
        else:
            print("Enter a subject: ", end="", file=sys.stderr, flush=True)
            subject = input().strip()
        if not subject:
            raise ValueError("Subject must not be empty.")
        curriculum = CurriculumAgent().run(subject)
        print(curriculum.model_dump_json(indent=2))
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
