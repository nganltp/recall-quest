"""Exercise the HTTP boundary against a disposable, empty PostgreSQL database."""

import json
import os
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import unittest
from unittest.mock import patch

from backend.api import auth, server


class PolicyTests(unittest.TestCase):
    def test_cookie_isolation(self):
        value = "A" * 43
        token = auth.cookie_name() + "=" + value
        challenge = auth.cookie_name(True) + "=" + "B" * 43
        headers = {"Cookie": 'g_state={"i_l":0}; ' + challenge + "; " + token}
        self.assertEqual(auth.session_key(headers), auth.digest(value))
        self.assertEqual(auth.session_key(headers, challenge=True), auth.digest("B" * 43))
        self.assertEqual(auth.session_key({"Cookie": token+"; "+token}), auth.digest(""))

    def test_self_change_denied(self):
        with self.assertRaises(ValueError):
            auth.manage(1, {"id": 1, "role": "user", "disabled": True})

    def test_https_cookie(self):
        with patch.dict(os.environ, APP_ORIGIN="https://recall.nganltp.com"):
            self.assertEqual(auth.cookie_name(), "__Host-recall")


@unittest.skipUnless(os.getenv("RQ_EMPTY_TEST_DB") == "yes", "Requires an empty test database")
class SignInTests(unittest.TestCase):
    def test_roles_and_progress(self):
        config = patch.dict(os.environ, APP_ORIGIN="http://localhost:5173",
                            GOOGLE_CLIENT_ID="test.apps.googleusercontent.com",
                            GOOGLE_ADMIN_EMAIL="owner@gmail.com")
        config.start()
        self.addCleanup(config.stop)
        with auth.get_connection() as db:
            self.assertIsNone(db.execute("SELECT to_regclass('users')").fetchone()[0])
            db.execute(Path("backend/db/schema.sql").read_text())
            db.execute("""
                INSERT INTO subjects(name) VALUES ('Math');
                INSERT INTO topics(subject_id,name) VALUES (1,'Basics');
                INSERT INTO subtopics(topic_id,name) VALUES (1,'Counting');
                INSERT INTO questions(subtopic_id,content,type,options,correct_answer)
                VALUES (1,'One?', 'single_choice','["1","2"]','0');
            """)
        server.migrate()
        server.migrate()
        http = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        Thread(target=http.serve_forever, daemon=True).start()
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)

        def call(path, cookie="", data=None, status=200, origin=auth.origin()):
            conn = HTTPConnection(*http.server_address, timeout=5)
            conn.request("GET" if data is None else "POST", "/api/"+path,
                         None if data is None else json.dumps(data),
                         {"Cookie": cookie, "Origin": origin, "Content-Type": "application/json"})
            response = conn.getresponse()
            payload = json.loads(response.read())
            conn.close()
            self.assertEqual(response.status, status, payload)
            cookies = [v.split(";")[0] for k,v in response.getheaders() if k.lower()=="set-cookie"]
            return payload, "; ".join(cookies)

        def login(name, status=200, **overrides):
            challenge, cookie = call("session")
            claims = dict(sub=name, email=name+"@gmail.com", email_verified=True,
                          nonce=challenge["nonce"])
            claims.update(overrides)
            with patch.object(auth.id_token, "verify_oauth2_token", return_value=claims) as verify:
                _, token = call("login", cookie, {"credential":"token"}, status)
                self.assertEqual(verify.call_args.args[2], "test.apps.googleusercontent.com")
                call("login", cookie, {"credential":"token"}, 400)
                verify.assert_called_once()
            return token

        call("subjects", status=401)
        call("subjects", data={}, status=401)
        call("login", data={}, status=403, origin="https://other.example")
        _, cookie = call("session")
        with patch.object(auth.id_token, "verify_oauth2_token", side_effect=ValueError):
            call("login", cookie, {"credential":"invalid"}, 400)
        login("owner", 400, nonce="wrong")
        login("owner", 400, email_verified=False)
        admin = login("owner")
        user = login("learner")
        self.assertEqual(call("session", admin)[0]["user"]["role"], "admin")
        uid = call("session", user)[0]["user"]["id"]
        for path in ("jobs", "jobs/private", "users", "icons"):
            call(path, user, status=403)
        for path in ("subjects", "subjects/1/delete", "subjects/1/generate-questions",
                     "jobs/x/save-questions", "users"):
            call(path, user, {}, 403)
        call("jobs", admin)
        call("subjects", user)
        call("questions", user)
        result, _ = call("answers", user, {"question":1,"choice":0,"user_id":1})
        call("answers", admin, {"question":1,"choice":1,"session":result["session"]}, 400)
        self.assertEqual(call("progress", admin)[0]["answers"], 0)
        self.assertEqual(call("progress", user)[0], {"answers":1,"correct":1})
        call("users", admin, {"id":uid,"role":"admin","disabled":False})
        call("subjects", user, status=401)
        promoted = login("learner")
        call("users", promoted)
        self.assertEqual(call("progress", promoted)[0]["correct"], 1)
        call("users", admin, {"id":uid,"role":"user","disabled":True})
        call("subjects", promoted, status=401)
        login("learner", 403)
        call("users", admin, {"id":uid,"role":"user","disabled":False})
        call("users", login("learner"), status=403)
        call("logout", admin, {})
        call("subjects", admin, status=401)
