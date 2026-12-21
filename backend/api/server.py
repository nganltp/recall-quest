"""Serve the local app with explicit approval gates for generated content."""

import json
import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from uuid import uuid4

import psycopg
from backend.api import auth
from pydantic import ValidationError
from backend.agents.curriculum_agent import Curriculum, CurriculumAgent
from backend.agents.question_agent import QuestionAgent
from backend.db.migrations import migrate
from backend.repositories.draft_repository import save_draft, load_draft, list_drafts, recover_interrupted_drafts
from backend.repositories.library_repository import list_subjects, get_subject, get_questions
from backend.repositories.review_repository import save_approved_curriculum, save_approved_questions, update_subject_icon, delete_subject
from backend.validators.review import validate_review, validate_questions
from backend.services.subject_icons import ICON_NAMES, suggest_icon, validate_icon

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
LOCK = threading.RLock()
WORKER = ThreadPoolExecutor(max_workers=1)


def generate(job_id, stage):
    job = load_draft(job_id)
    def update(message):
        job.update(status="running", message=message)
        save_draft(job_id, job)
    try:
        if stage == "curriculum":
            update("Generating curriculum")
            curriculum = CurriculumAgent().run(job["subject"])
            curriculum.subject = job["subject"]
            job.update(status="curriculum_review", curriculum=curriculum.model_dump(), message="Review your curriculum before saving it.")
        else:
            update("Generating questions")
            groups = QuestionAgent().run(Curriculum.model_validate(job["curriculum"]), progress=update)
            job.update(status="questions_review", questions=[group.model_dump() for group in groups], message="Review the generated questions before saving them.")
        save_draft(job_id, job)
    except Exception as error:
        logging.error("Generation failed (%s).", type(error).__name__)
        message = "Generation failed. Check your OpenAI configuration and connection, then retry."
        if isinstance(error, ValidationError):
            message = ("Generated questions failed validation. Your curriculum is saved. Try generating questions again."
                       if stage == "questions" else "Generated curriculum failed validation. Try generating it again.")
        job.update(status="setup" if stage == "curriculum" else "curriculum_saved",
                   message=message)
        try:
            save_draft(job_id, job)
        except psycopg.Error:
            logging.error("Could not update generation status in PostgreSQL.")


def start_generation(job_id, job, stage):
    job.update(status="queued", message=f"Preparing {stage} generation")
    save_draft(job_id, job)
    WORKER.submit(generate, job_id, stage)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FRONTEND), **kwargs)

    def send_json(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for challenge, attr in ((True, "login_cookie"), (False, "session_cookie")):
            if not hasattr(self, attr):
                continue
            token, age = getattr(self, attr)
            secure = "; Secure" if auth.origin().startswith("https://") else ""
            self.send_header("Set-Cookie", f"{auth.cookie_name(challenge)}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={age}{secure}")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/healthz":
            try:
                with auth.get_connection() as db:
                    db.execute("SELECT 1 FROM web_sessions LIMIT 1")
                return self.send_json(200, {"ok": True})
            except psycopg.Error:
                return self.send_json(503, {"ok": False})
        if not path.startswith("/api/"):
            return super().do_GET()
        try:
            user = auth.current(auth.session_key(self.headers))
            if path == "/api/session":
                return self.send_json(200, {"user": user} if user else auth.challenge(self))
            if not user:
                return self.send_json(401, {"error": "Sign in to continue."})
            if path == "/api/progress":
                return self.send_json(200, auth.progress(user["id"]))
            if user["role"] != "admin" and not (
                path in ("/api/subjects", "/api/questions") or path.startswith("/api/subjects/")
            ):
                return self.send_json(403, {"error": "Admin required."})
            if path == "/api/users":
                return self.send_json(200, {"users": auth.users()})
            if path == "/api/subjects":
                return self.send_json(200, {"subjects": list_subjects()})
            if path.startswith("/api/subjects/"):
                subject = get_subject(int(path.rsplit("/", 1)[1]))
                return self.send_json(200 if subject else 404, subject or {"error": "Subject not found."})
            if path == "/api/icons":
                name = parse_qs(parsed.query).get("subject", [""])[0]
                return self.send_json(200, {"icons": ICON_NAMES, "suggested": suggest_icon(name)})
            if path == "/api/questions":
                value = parse_qs(parsed.query).get("subject_id", [None])[0]
                return self.send_json(200, {"questions": get_questions(int(value) if value else None)})
            if path == "/api/jobs":
                return self.send_json(200, {"jobs": list_drafts()})
            if path.startswith("/api/jobs/"):
                job = load_draft(path.rsplit("/", 1)[1])
                return self.send_json(200 if job else 404, job or {"error": "Draft not found."})
            self.send_json(404, {"error": "Endpoint not found."})
        except ValueError:
            self.send_json(400, {"error": "Invalid identifier."})
        except psycopg.Error:
            self.send_json(503, {"error": "Cannot load PostgreSQL data. Check your database connection."})

    def do_POST(self):
        origin = self.headers.get("Origin")
        if origin != auth.origin():
            return self.send_json(403, {"error": "Cross-origin requests are not allowed."})
        if self.headers.get_content_type() != "application/json":
            return self.send_json(415, {"error": "Expected application/json."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2097152:
                raise ValueError("Invalid request size.")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Expected a JSON object.")
            key = auth.session_key(self.headers, challenge=self.path == "/api/login")
            if self.path == "/api/login":
                return self.send_json(200, auth.login(self, key, data))
            if self.path == "/api/logout":
                with auth.get_connection() as db:
                    db.execute("DELETE FROM web_sessions WHERE digest=%s", (key,))
                self.session_cookie = ("", 0)
                return self.send_json(200, {"ok": True})
            user = auth.current(key)
            if not user:
                return self.send_json(401, {"error": "Sign in to continue."})
            if self.path == "/api/answers":
                return self.send_json(200, auth.answer(user["id"], data))
            if user["role"] != "admin":
                return self.send_json(403, {"error": "Admin required."})
            if self.path == "/api/users":
                auth.manage(user["id"], data)
                return self.send_json(200, {"ok": True})
            with LOCK:
                if self.path == "/api/subjects":
                    return self.create_subject(data)
                parts = self.path.split("/")
                if len(parts) == 5 and parts[2] == "jobs":
                    return self.review_action(parts[3], parts[4], data)
                if len(parts) == 5 and parts[2] == "subjects":
                    return self.subject_action(int(parts[3]), parts[4], data)
                return self.send_json(404, {"error": "Endpoint not found."})
        except PermissionError as error:
            self.send_json(403, {"error": str(error)})
        except (ValueError, UnicodeDecodeError) as error:
            self.send_json(400, {"error": str(error) or "Invalid request."})
        except psycopg.errors.UniqueViolation:
            message = ("Account conflict. Contact the administrator." if self.path == "/api/login"
                       else "This subject already exists. Open it from your library.")
            self.send_json(409, {"error": message})
        except psycopg.Error:
            self.send_json(503, {"error": "Database operation failed. Your approved library content has not been changed. Retry when the database is available."})

    def create_subject(self, data):
        name = data.get("subject")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 120:
            raise ValueError("Enter a subject name between 1 and 120 characters.")
        name = name.strip()
        if any(s["name"].casefold() == name.casefold() for s in list_subjects()):
            return self.send_json(409, {"error": "This subject already exists in your library."})
        if any(j["subject"].casefold() == name.casefold() for j in list_drafts()):
            return self.send_json(409, {"error": "This subject already has a draft. Open it from your library."})
        job_id = uuid4().hex
        job = {"subject": name, "icon": validate_icon(data.get("icon", suggest_icon(name))), "status": "setup", "message": "Choose your icon, then generate a curriculum."}
        save_draft(job_id, job)
        self.send_json(201, {"job_id": job_id})

    def subject_action(self, subject_id, action, data):
        subject = get_subject(subject_id)
        if not subject:
            return self.send_json(404, {"error": "Subject not found."})
        if action == "delete":
            delete_subject(subject_id)
            return self.send_json(200, {"status": "deleted"})
        if action == "icon":
            update_subject_icon(subject_id, validate_icon(data.get("icon")))
            return self.send_json(200, {"status": "saved"})
        if action != "generate-questions":
            return self.send_json(404, {"error": "Endpoint not found."})
        if any(sub["question_count"] > 0 for topic in subject["topics"] for sub in topic["subtopics"]):
            return self.send_json(409, {"error": "This subject already has saved questions."})
        existing = next((j for j in list_drafts() if j.get("subject_id") == subject_id), None)
        if existing:
            return self.send_json(200, {"job_id": existing["id"]})
        curriculum = validate_review({"subject": subject["name"], "topics": [{"name": t["name"], "subtopics": [s["name"] for s in t["subtopics"]]} for t in subject["topics"]]}, subject["name"])
        job_id = uuid4().hex
        job = {"subject": subject["name"], "icon": subject["icon"], "subject_id": subject_id, "curriculum": curriculum.model_dump(), "status": "curriculum_saved"}
        start_generation(job_id, job, "questions")
        return self.send_json(202, {"job_id": job_id})

    def review_action(self, job_id, action, data):
        job = load_draft(job_id)
        if not job:
            return self.send_json(404, {"error": "Draft not found."})
        status = job["status"]
        allowed = {
            "icon": ("setup", "curriculum_review", "curriculum_saved", "questions_review"),
            "generate-curriculum": ("setup",),
            "draft": ("curriculum_review",),
            "approve": ("curriculum_review",),
            "generate-questions": ("curriculum_saved",),
            "question-draft": ("questions_review",),
            "save-questions": ("questions_review",),
            "discard": ("setup", "curriculum_review", "curriculum_saved", "questions_review"),
        }
        if status not in allowed.get(action, ()):
            return self.send_json(409, {"error": "This action is not available at the current review step."})
        if action == "icon":
            job["icon"] = validate_icon(data.get("icon"))
            if job.get("subject_id"):
                update_subject_icon(job["subject_id"], job["icon"])
        elif action == "discard":
            job.update(status="discarded", message="Draft discarded. Previously saved content is unchanged.")
        elif action in ("generate-curriculum", "generate-questions"):
            if action == "generate-questions":
                subject = get_subject(job["subject_id"])
                if subject is None or any(sub["question_count"] > 0 for topic in subject["topics"] for sub in topic["subtopics"]):
                    return self.send_json(409, {"error": "Subject is missing or already has saved questions."})
            start_generation(job_id, job, "curriculum" if action == "generate-curriculum" else "questions")
            return self.send_json(202, {"job_id": job_id})
        elif action in ("draft", "approve"):
            curriculum = validate_review(data, job["subject"])
            if action == "approve":
                saved = save_approved_curriculum(curriculum, job["icon"], job_id, job)
                return self.send_json(200, saved)
            job.update(curriculum=curriculum.model_dump(), message="Curriculum draft saved.")
        elif action in ("question-draft", "save-questions"):
            groups = validate_questions(data, job["curriculum"])
            if action == "save-questions":
                return self.send_json(200, save_approved_questions(groups, job_id, job))
            job.update(questions=[group.model_dump() for group in groups], message="Question draft saved.")
        save_draft(job_id, job)
        self.send_json(200, job)


def main():
    """Initialize the database and serve the local application."""
    migrate()
    recover_interrupted_drafts()
    host = os.getenv("APP_HOST", "127.0.0.1")
    server = ThreadingHTTPServer((host, 5173), Handler)
    print(f"Recall Quest: {auth.origin()}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        WORKER.shutdown(wait=True)


if __name__ == "__main__":
    main()
