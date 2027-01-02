"""AI SCHOOL sync API: persistent inbox for the offline PWA."""
from __future__ import annotations
import hashlib
import json
import os
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

DB_PATH = Path(os.getenv("AISCHOOL_API_DB", "/var/data/aischool-sync.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
TOKEN_DAYS = int(os.getenv("AISCHOOL_TOKEN_DAYS", "30"))


def connect():
    con = sqlite3.connect(DB_PATH, timeout=20)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with closing(connect()) as con, con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("""CREATE TABLE IF NOT EXISTS student_tokens (
            token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, expires_at REAL NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS pwa_events (
            event_id TEXT PRIMARY KEY, username TEXT NOT NULL, event_type TEXT NOT NULL,
            data_json TEXT NOT NULL, created_at TEXT NOT NULL, received_at TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS pwa_content (
            id INTEGER PRIMARY KEY CHECK(id=1), content_json TEXT NOT NULL, updated_at REAL NOT NULL)""")


def configured_users() -> dict[str, str]:
    raw = os.getenv("AISCHOOL_USERS_JSON", "")
    if not raw:
        return {}
    try:
        users = json.loads(raw)
        return {str(k).strip().lower(): str(v) for k, v in users.items()}
    except Exception as exc:
        raise RuntimeError("AISCHOOL_USERS_JSON phải là JSON dạng {\"hs01\":\"matkhau\"}.") from exc


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def student_from_token(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Cần đăng nhập để đồng bộ.")
    token = authorization.split(" ", 1)[1].strip()
    with closing(connect()) as con:
        row = con.execute("SELECT username,expires_at FROM student_tokens WHERE token_hash=?",
                          (token_hash(token),)).fetchone()
    if not row or row["expires_at"] < time.time():
        raise HTTPException(status_code=401, detail="Phiên đăng nhập đã hết hạn. Hãy kết nối mạng và đăng nhập lại.")
    return row["username"]


def require_admin(x_admin_token: str | None):
    expected = os.getenv("AISCHOOL_ADMIN_TOKEN", "")
    if not expected or not x_admin_token or not secrets.compare_digest(expected, x_admin_token):
        raise HTTPException(status_code=403, detail="Không có quyền quản trị.")


class LoginBody(BaseModel):
    student: str = Field(min_length=2, max_length=24)
    password: str = Field(min_length=1, max_length=200)


class ContentBody(BaseModel):
    session_id: int = 0
    session_status: str = "chua_mo"
    published_at: str
    questions: list[dict[str, Any]] = Field(default_factory=list)


class EventBody(BaseModel):
    event_id: str = Field(min_length=8, max_length=100)
    type: str = Field(min_length=1, max_length=80)
    data: dict[str, Any]

app = FastAPI(title="AI SCHOOL PWA Sync API", version="1.0.0")
origins = [x.strip() for x in os.getenv("AISCHOOL_CORS_ORIGINS", "*").split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False,
                   allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["Authorization", "Content-Type", "X-Admin-Token"])
init_db()


@app.get("/health")
def health():
    return {"ok": True, "service": "aischool-sync", "time": int(time.time())}


@app.post("/auth/login")
def login(body: LoginBody):
    username = body.student.strip().lower()
    password = body.password
    users = configured_users()
    if not users or username not in users or not secrets.compare_digest(users[username], password):
        raise HTTPException(status_code=401, detail="Mã học sinh hoặc mật khẩu không đúng.")
    token = secrets.token_urlsafe(36)
    expires = time.time() + TOKEN_DAYS * 86400
    with closing(connect()) as con, con:
        con.execute("INSERT INTO student_tokens(token_hash,username,expires_at) VALUES (?,?,?)",
                    (token_hash(token), username.upper(), expires))
    return {"token": token, "student": username.upper(), "expires_at": expires}


@app.get("/content")
def get_content(authorization: str | None = Header(default=None)):
    student_from_token(authorization)
    with closing(connect()) as con:
        row = con.execute("SELECT content_json FROM pwa_content WHERE id=1").fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Giáo viên chưa phát hành học liệu cho PWA.")
    return json.loads(row["content_json"])


@app.post("/events")
def receive_event(body: EventBody, authorization: str | None = Header(default=None)):
    student = student_from_token(authorization)
    data = body.data
    claimed = str(data.get("student", "")).strip().upper()
    if claimed != student:
        raise HTTPException(status_code=403, detail="Mã học sinh trong bài làm không khớp tài khoản.")
    if body.type != "bai_lam_moi":
        raise HTTPException(status_code=400, detail="Loại sự kiện chưa được hỗ trợ.")
    if not data.get("question_id") or "answer" not in data:
        raise HTTPException(status_code=422, detail="Thiếu mã câu hỏi hoặc câu trả lời.")
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with closing(connect()) as con, con:
        cur = con.execute("""INSERT OR IGNORE INTO pwa_events
            (event_id,username,event_type,data_json,created_at,received_at) VALUES (?,?,?,?,?,?)""",
            (body.event_id, student, body.type, json.dumps(data, ensure_ascii=False),
             str(data.get("created_at") or now), now))
        inserted = cur.rowcount == 1
    return {"ok": True, "duplicate": not inserted, "event_id": body.event_id}


@app.post("/admin/content")
def publish_content(body: ContentBody, x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    payload = body.model_dump() if hasattr(body, "model_dump") else body.dict()
    with closing(connect()) as con, con:
        con.execute("INSERT OR REPLACE INTO pwa_content(id,content_json,updated_at) VALUES (1,?,?)",
                    (json.dumps(payload, ensure_ascii=False), time.time()))
    return {"ok": True, "session_id": body.session_id, "question_count": len(body.questions)}


@app.get("/admin/events")
def admin_events(limit: int = Query(default=500, ge=1, le=2000),
                 x_admin_token: str | None = Header(default=None)):
    require_admin(x_admin_token)
    with closing(connect()) as con:
        rows = con.execute("SELECT event_id,username,event_type,data_json,created_at,received_at "
                           "FROM pwa_events ORDER BY received_at DESC LIMIT ?", (limit,)).fetchall()
    return {"events": [{"event_id": r["event_id"], "student": r["username"],
                         "type": r["event_type"], "data": json.loads(r["data_json"]),
                         "created_at": r["created_at"], "received_at": r["received_at"]}
                        for r in rows]}
