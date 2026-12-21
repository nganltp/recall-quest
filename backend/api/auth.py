"""Google Identity Services and opaque, revocable PostgreSQL sessions."""

import hashlib
import os
import secrets
import re

from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2 import id_token
from psycopg.rows import dict_row

from backend.db.connection import get_connection


def origin():
    return os.getenv("APP_ORIGIN", "http://localhost:5173").rstrip("/")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def cookie_name(challenge=False):
    name = "rq_login" if challenge else "recall"
    return "__Host-" + name if origin().startswith("https://") else name


def session_key(headers, challenge=False):
    # Ignore unrelated cookies, including JSON values rejected by SimpleCookie.
    name = cookie_name(challenge)
    values = []
    for pair in headers.get("Cookie", "").split(";"):
        key, _, value = pair.strip().partition("=")
        if key == name:
            values.append(value)
    if len(values) == 1 and re.fullmatch(r"[A-Za-z0-9_-]{43}", values[0]):
        return digest(values[0])
    return digest("")


def current(key):
    with get_connection() as db, db.cursor(row_factory=dict_row) as cur:
        return cur.execute("""
            SELECT id,email,role FROM users JOIN web_sessions ON user_id=id
            WHERE digest=%s AND expires_at>now() AND NOT disabled
        """, (key,)).fetchone()


def challenge(handler):
    token = secrets.token_urlsafe(32)
    with get_connection() as db:
        db.execute("DELETE FROM web_sessions WHERE expires_at<=now()")
        db.execute("INSERT INTO web_sessions VALUES (%s,NULL,now()+interval '5 minutes')",
                   (digest(token),))
    handler.login_cookie = (token, 300)
    return {"clientId": os.getenv("GOOGLE_CLIENT_ID"), "nonce": digest(token)}


def login(handler, key, data):
    client = os.getenv("GOOGLE_CLIENT_ID")
    credential = data.get("credential")
    if not client or not isinstance(credential, str) or len(credential)>8192:
        raise ValueError("Google sign-in unavailable.")
    with get_connection() as db:
        if not db.execute("""DELETE FROM web_sessions WHERE digest=%s AND user_id IS NULL
                             AND expires_at>now() RETURNING digest""", (key,)).fetchone():
            raise ValueError("Login expired. Reload and try again.")
    try:
        claims = id_token.verify_oauth2_token(credential, Request(), client)
    except (ValueError, GoogleAuthError, TypeError, KeyError) as exc:
        raise ValueError("Invalid Google credential.") from exc
    if (claims.get("nonce") != key or claims.get("email_verified") is not True
            or not claims.get("sub") or not claims.get("email")):
        raise ValueError("Google account verification failed.")
    email = claims["email"].lower()
    # Only bootstrap Google-controlled addresses. Future logins use the immutable subject.
    bootstrap = (email == os.getenv("GOOGLE_ADMIN_EMAIL", "").strip().lower()
                 and (email.endswith("@gmail.com") or claims.get("hd")))
    token = secrets.token_urlsafe(32)
    with get_connection() as db:
        uid, disabled = db.execute("""
            INSERT INTO users(username,google_sub,email,role) VALUES (%s,%s,%s,%s)
            ON CONFLICT (google_sub) DO UPDATE SET email=excluded.email
            RETURNING id,disabled
        """, ("google:"+claims["sub"], claims["sub"], email,
              "admin" if bootstrap else "user")).fetchone()
        if disabled:
            raise PermissionError("Account disabled.")
        db.execute("INSERT INTO web_sessions VALUES (%s,%s,now()+interval '12 hours')",
                   (digest(token), uid))
    handler.login_cookie = ("", 0)
    handler.session_cookie = (token, 43200)
    return {"ok": True}


def users():
    with get_connection() as db, db.cursor(row_factory=dict_row) as cur:
        return cur.execute("""SELECT id,email,role,disabled FROM users
                              WHERE google_sub IS NOT NULL ORDER BY email""").fetchall()


def manage(actor, data):
    uid, role, disabled = data.get("id"), data.get("role"), data.get("disabled")
    if (type(uid) is not int or uid == actor or role not in ("admin", "user")
            or type(disabled) is not bool):
        raise ValueError("Invalid account change.")
    with get_connection() as db:
        db.execute("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE")
        if not db.execute("SELECT id FROM users WHERE id=%s AND role='admin' AND NOT disabled",
                          (actor,)).fetchone():
            raise PermissionError("Admin required.")
        if not db.execute("""UPDATE users SET role=%s,disabled=%s
                             WHERE id=%s AND google_sub IS NOT NULL RETURNING id""",
                          (role, disabled, uid)).fetchone():
            raise ValueError("Account not found.")
        db.execute("DELETE FROM web_sessions WHERE user_id=%s", (uid,))


def progress(uid):
    with get_connection() as db, db.cursor(row_factory=dict_row) as cur:
        return cur.execute("""
            SELECT count(*) AS answers, count(*) FILTER (WHERE is_correct) AS correct
            FROM answer_attempts JOIN practice_sessions ON session_id=practice_sessions.id
            WHERE user_id=%s
        """, (uid,)).fetchone()


def answer(uid, data):
    qid, choice = data.get("question"), data.get("choice")
    if type(qid) is not int or type(choice) is not int:
        raise ValueError("Invalid answer.")
    with get_connection() as db:
        row = db.execute("""SELECT correct_answer,options FROM questions WHERE id=%s
                            AND is_active AND type='single_choice' FOR SHARE""", (qid,)).fetchone()
        if not row or not 0 <= choice < len(row[1] or []):
            raise ValueError("Question or choice unavailable.")
        sid = data.get("session")
        if sid is None:
            sid = db.execute("INSERT INTO practice_sessions(user_id) VALUES (%s) RETURNING id",
                             (uid,)).fetchone()[0]
        elif type(sid) is not int or not db.execute("""
            SELECT id FROM practice_sessions WHERE id=%s AND user_id=%s
            AND completed_at IS NULL FOR UPDATE""", (sid, uid)).fetchone():
            raise ValueError("Invalid practice session.")
        db.execute("""INSERT INTO answer_attempts(session_id,question_id,submitted_answer,is_correct)
                      VALUES (%s,%s,to_jsonb(%s::int),%s)""", (sid, qid, choice, choice == row[0]))
        if data.get("last") is True:
            db.execute("UPDATE practice_sessions SET completed_at=now() WHERE id=%s", (sid,))
        return {"session": sid}
