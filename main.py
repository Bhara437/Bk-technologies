import asyncio
import hmac
import logging
import os
import smtplib
import sqlite3
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from pydantic import BaseModel, EmailStr, Field

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

APP_SECRET_KEY = os.getenv("APP_SECRET_KEY", "")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
DATABASE_PATH = os.getenv("DATABASE_PATH", str(BASE_DIR / "bk_technologies.db"))
SESSION_HOURS = int(os.getenv("SESSION_HOURS", "8"))
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"

if len(APP_SECRET_KEY) < 32:
    raise RuntimeError("APP_SECRET_KEY must be set in .env and contain at least 32 characters.")
if len(ADMIN_PASSWORD) < 12 or ADMIN_PASSWORD == "change-this-to-a-long-password":
    raise RuntimeError("Set a strong ADMIN_PASSWORD (at least 12 characters) in .env.")

app = FastAPI(title="BK Technologies API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)
STATIC_DIR = BASE_DIR / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
serializer = URLSafeTimedSerializer(APP_SECRET_KEY, salt="bk-admin-session")
logger = logging.getLogger(__name__)


class EnquiryIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    business: str = Field(default="", max_length=160)
    email: EmailStr
    phone: str = Field(default="", max_length=40)
    service: str = Field(min_length=2, max_length=100)
    budget: str = Field(default="", max_length=100)
    message: str = Field(min_length=5, max_length=5000)


def db_connect():
    conn = sqlite3.connect(DATABASE_PATH, timeout=20)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db_connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS enquiries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                business TEXT,
                email TEXT NOT NULL,
                phone TEXT,
                service TEXT NOT NULL,
                budget TEXT,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.commit()


@app.on_event("startup")
def startup():
    init_db()


def send_notification(enquiry: dict):
    host = os.getenv("SMTP_HOST", "").strip()
    user = os.getenv("SMTP_USERNAME", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    sender = os.getenv("EMAIL_FROM", user).strip()
    recipient = os.getenv("ENQUIRY_TO_EMAIL", "bktechnologies047@gmail.com").strip()
    if not all([host, user, password, sender, recipient]):
        return False, "SMTP is not configured; enquiry was saved without email notification."

    msg = EmailMessage()
    msg["Subject"] = f"New website enquiry: {enquiry['service']}"
    msg["From"] = sender
    msg["To"] = recipient
    msg["Reply-To"] = enquiry["email"]
    msg.set_content(
        "A new enquiry was submitted on the BK Technologies website.\n\n"
        f"Name: {enquiry['name']}\n"
        f"Business: {enquiry['business']}\n"
        f"Email: {enquiry['email']}\n"
        f"Phone: {enquiry['phone']}\n"
        f"Service: {enquiry['service']}\n"
        f"Budget: {enquiry['budget']}\n\n"
        f"Message:\n{enquiry['message']}\n"
    )
    port = int(os.getenv("SMTP_PORT", "587"))
    use_ssl = os.getenv("SMTP_USE_SSL", "false").lower() == "true"
    if use_ssl:
        with smtplib.SMTP_SSL(host, port, timeout=15) as smtp:
            smtp.login(user, password)
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            smtp.starttls()
            smtp.login(user, password)
            smtp.send_message(msg)
    return True, "Email notification sent."


def require_admin(request: Request):
    token = request.cookies.get("bk_admin_session")
    if not token:
        raise HTTPException(status_code=401, detail="Please log in.")
    try:
        data = serializer.loads(token, max_age=SESSION_HOURS * 3600)
        if data.get("username") != ADMIN_USERNAME:
            raise HTTPException(status_code=401, detail="Invalid session.")
    except (BadSignature, SignatureExpired):
        raise HTTPException(status_code=401, detail="Session expired. Please log in.")


@app.get("/")
def home():
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/admin")
def admin_page():
    return FileResponse(BASE_DIR / "static" / "admin.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "database": "configured"}


@app.post("/api/enquiries", status_code=201)
async def create_enquiry(payload: EnquiryIn):
    item = payload.model_dump()
    item["email"] = str(item["email"])
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with db_connect() as conn:
        cursor = conn.execute("""
            INSERT INTO enquiries
            (name, business, email, phone, service, budget, message, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            item["name"].strip(), item["business"].strip(), item["email"].strip(),
            item["phone"].strip(), item["service"].strip(), item["budget"].strip(),
            item["message"].strip(), created_at
        ))
        item["id"] = cursor.lastrowid
        item["created_at"] = created_at
        conn.commit()

    try:
        sent, email_status = await asyncio.to_thread(send_notification, item)
    except Exception:
        sent, email_status = False, "Enquiry saved, but email notification failed. Check SMTP settings."
        logger.exception("Email notification failed for enquiry %s", item["id"])
    return {
        "success": True,
        "id": item["id"],
        "email_sent": sent,
        "email_message": email_status,
        "message": "Enquiry received.",
    }


class LoginIn(BaseModel):
    username: str
    password: str


@app.post("/api/admin/session")
def create_admin_session(payload: LoginIn, response: Response):
    if not (hmac.compare_digest(payload.username, ADMIN_USERNAME) and
            hmac.compare_digest(payload.password, ADMIN_PASSWORD)):
        raise HTTPException(status_code=401, detail="Incorrect username or password.")
    token = serializer.dumps({"username": ADMIN_USERNAME})
    response.set_cookie(
        "bk_admin_session", token, httponly=True, secure=COOKIE_SECURE,
        samesite="lax", max_age=SESSION_HOURS * 3600, path="/"
    )
    return {"success": True}


@app.post("/api/admin/logout")
def admin_logout(response: Response):
    response.delete_cookie("bk_admin_session", path="/")
    return {"success": True}


@app.get("/api/admin/me")
def admin_me(request: Request):
    require_admin(request)
    return {"authenticated": True, "username": ADMIN_USERNAME}


@app.get("/api/admin/enquiries")
def list_enquiries(request: Request, limit: int = 200, offset: int = 0):
    require_admin(request)
    limit = max(1, min(limit, 500))
    offset = max(0, offset)
    with db_connect() as conn:
        rows = conn.execute(
            "SELECT * FROM enquiries ORDER BY id DESC LIMIT ? OFFSET ?",
            (limit, offset)
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM enquiries").fetchone()[0]
    return {"total": total, "items": [dict(row) for row in rows]}


@app.delete("/api/admin/enquiries/{enquiry_id}")
def delete_enquiry(enquiry_id: int, request: Request):
    require_admin(request)
    with db_connect() as conn:
        cursor = conn.execute("DELETE FROM enquiries WHERE id = ?", (enquiry_id,))
        conn.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Enquiry not found.")
    return {"success": True}


@app.get("/api/admin/export")
def export_enquiries(request: Request):
    require_admin(request)
    with db_connect() as conn:
        rows = conn.execute("SELECT * FROM enquiries ORDER BY id DESC").fetchall()
    import csv
    import io
    from fastapi.responses import StreamingResponse
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["ID", "Name", "Business", "Email", "Phone", "Service", "Budget", "Message", "Created At"])
    for row in rows:
        writer.writerow(list(row))
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="bk_enquiries.csv"'}
    )
