"""Serve the local frontend and PostgreSQL API on one origin."""

import json
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from uuid import uuid4

import psycopg
from openai import APIError

from backend.agents.curriculum_agent import Curriculum, CurriculumAgent
from backend.agents.question_agent import QuestionAgent
from backend.repositories.curriculum_repository import save_curriculum
from backend.repositories.library_repository import list_subjects, get_subject, get_questions

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
JOBS = {}
LOCK = threading.Lock()
WORKER = ThreadPoolExecutor(max_workers=1)


def generate(job_id, subject, approved_curriculum=None):
    def update(message):
        with LOCK:
            JOBS[job_id].update(status="running", message=message)
    try:
        if approved_curriculum is None:
            update("Generating curriculum")
            curriculum = CurriculumAgent().run(subject)
            curriculum.subject = subject
            with LOCK:
                JOBS[job_id].update(
                    status="review", message="Curriculum is ready for review.",
                    curriculum=curriculum.model_dump(),
                )
            return
        questions = QuestionAgent().run(approved_curriculum, progress=update)
        update("Saving approved curriculum and questions")
        subject_id = save_curriculum(approved_curriculum, questions)
        with LOCK:
            JOBS[job_id].update(status="completed", message="Subject is ready.", subject_id=subject_id)
    except Exception as error:
        logging.error("Subject generation failed (%s).", type(error).__name__)
        if isinstance(error, psycopg.Error):
            message = "Could not save to PostgreSQL. Check the database connection and retry."
        elif isinstance(error, APIError):
            message = "Content generation failed. Check the OpenAI connection, API key, and quota."
        else:
            message = "Content generation failed. Check your configuration and retry."
        with LOCK:
            JOBS[job_id].update(status="review" if approved_curriculum is not None else "failed", message=message)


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


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FRONTEND), **kwargs)

    def send_json(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if not path.startswith("/api/"):
            return super().do_GET()
        try:
            if path == "/api/subjects":
                return self.send_json(200, {"subjects": list_subjects()})
            if path.startswith("/api/subjects/"):
                subject = get_subject(int(path.rsplit("/", 1)[1]))
                return self.send_json(200 if subject else 404, subject or {"error": "Subject not found."})
            if path == "/api/questions":
                value = parse_qs(parsed.query).get("subject_id", [None])[0]
                return self.send_json(200, {"questions": get_questions(int(value) if value else None)})
            if path.startswith("/api/jobs/"):
                with LOCK:
                    job = dict(JOBS.get(path.rsplit("/", 1)[1], {}))
                return self.send_json(200 if job else 404, job or {"error": "Generation job not found. Refresh the library to check saved subjects."})
            return self.send_json(404, {"error": "Endpoint not found."})
        except ValueError:
            self.send_json(400, {"error": "Invalid identifier."})
        except psycopg.Error:
            self.send_json(503, {"error": "Cannot load PostgreSQL data. Check your database connection and retry."})

    def do_POST(self):
        review_action = self.path.startswith("/api/jobs/") and self.path.endswith(("/draft", "/approve", "/discard"))
        if self.path != "/api/subjects" and not review_action:
            return self.send_json(404, {"error": "Endpoint not found."})
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{self.headers.get('Host')}":
            return self.send_json(403, {"error": "Cross-origin requests are not allowed."})
        if self.headers.get_content_type() != "application/json":
            return self.send_json(415, {"error": "Expected application/json."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 262144:
                return self.send_json(400, {"error": "Invalid request size."})
            data = json.loads(self.rfile.read(length))
            if review_action:
                return self.review_curriculum(data)
            subject = data.get("subject") if isinstance(data, dict) else None
            if not isinstance(subject, str) or not 1 <= len(subject.strip()) <= 120:
                return self.send_json(400, {"error": "Enter a subject name between 1 and 120 characters."})
            subject = subject.strip()
            existing = next((s for s in list_subjects() if s["name"].casefold() == subject.casefold()), None)
            if existing:
                return self.send_json(409, {"error": "This subject already exists in your library.", "subject_id": existing["id"]})
            with LOCK:
                active = next((job for job in JOBS.values() if job["status"] in ("queued", "running", "review")), None)
                if active:
                    return self.send_json(409, {"error": "A subject is already in progress. Complete or discard its curriculum review first."})
                # Keep a bounded history of generation jobs for this local server session.
                while len(JOBS) >= 100:
                    del JOBS[next(iter(JOBS))]
                job_id = uuid4().hex
                JOBS[job_id] = {"status": "queued", "message": "Preparing subject", "subject": subject}
            WORKER.submit(generate, job_id, subject)
            self.send_json(202, {"job_id": job_id})
        except (ValueError, UnicodeDecodeError):
            self.send_json(400, {"error": "Invalid JSON request."})
        except psycopg.Error:
            self.send_json(503, {"error": "Cannot connect to PostgreSQL. No generation was started."})


    def review_curriculum(self, data):
        parts = self.path.split("/")
        if len(parts) != 5:
            return self.send_json(404, {"error": "Endpoint not found."})
        job_id, action = parts[3:]
        with LOCK:
            job = JOBS.get(job_id)
            if not job:
                return self.send_json(404, {"error": "Curriculum draft not found."})
            if job["status"] != "review":
                return self.send_json(409, {"error": "This curriculum is not awaiting review."})
            if action == "discard":
                job.update(status="discarded", message="Curriculum draft discarded.")
                return self.send_json(200, {"status": "discarded"})
            try:
                curriculum = validate_review(data, job["subject"])
            except ValueError as error:
                return self.send_json(400, {"error": str(error)})
            job["curriculum"] = curriculum.model_dump()
            if action == "draft":
                job["message"] = "Draft saved. Review it before generating questions."
                return self.send_json(200, {"status": "review"})
            job.update(status="queued", message="Generating questions from your approved curriculum")
        WORKER.submit(generate, job_id, curriculum.subject, curriculum)
        return self.send_json(202, {"job_id": job_id})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 5173), Handler)
    print("Recall Quest: http://127.0.0.1:5173", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        WORKER.shutdown(wait=True)
