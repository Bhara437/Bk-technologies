# BK Technologies — Full-stack starter

This project keeps the supplied BK Technologies website design and connects its enquiry form to a FastAPI backend and SQLite database. It includes a password-protected admin dashboard and optional SMTP email notifications.

## Project structure

```text
BK_Technologies_FullStack/
├── main.py
├── requirements.txt
├── .env                  # local configuration; keep private
├── .gitignore
├── static/
│   ├── index.html
│   └── admin.html
└── bk_technologies.db   # created automatically on first run
```

## 1. Requirements

- Python 3.10 or newer
- Windows, macOS, or Linux
- Internet connection for installing Python packages

Check Python in Command Prompt / PowerShell:

```powershell
py --version
```

## 2. Open the project folder

Extract the ZIP. Open the extracted `BK_Technologies_FullStack` folder in VS Code.

## 3. Create and activate a virtual environment (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, run this once in that terminal:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Windows Command Prompt alternative:

```bat
py -m venv .venv
.venv\Scripts\activate.bat
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 4. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 5. Configure your .env file

This workspace has a local `.env` file. Replace its `CHANGE_ME` values with your own. If setting up a fresh copy of the project, create `.env` in the project root using the settings below (make sure it is not named `.env.txt`).

Generate a secret key in PowerShell:

```powershell
py -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the generated value into `APP_SECRET_KEY`. Set a unique admin password of at least 12 characters. Keep `.env` private; do not upload it to GitHub or share it.

Example:

```env
APP_SECRET_KEY=paste-your-generated-secret-here
ADMIN_USERNAME=admin
ADMIN_PASSWORD=your-own-long-unique-password
DATABASE_PATH=bk_technologies.db
SESSION_HOURS=8
COOKIE_SECURE=false
```

## 6. Run the website

From the project folder, with the virtual environment activated:

```powershell
uvicorn main:app --reload
```

Open:

- Website: http://127.0.0.1:8000
- Admin dashboard: http://127.0.0.1:8000/admin
- API health check: http://127.0.0.1:8000/api/health
- Interactive API docs: http://127.0.0.1:8000/docs

The database file is created automatically when the server starts. Submit a test enquiry through the website, then log in at `/admin` to view it.

If you open `static/index.html` through VS Code Live Server on port 5500, keep Uvicorn running as well. The form forwards requests to `http://127.0.0.1:8000`; the enquiry is saved by the API, not by Live Server. If the API is stopped or `.env` is not configured, submissions cannot be processed.

## 7. Enable email notifications (Gmail example)

Email is optional. Enquiries are saved to SQLite even if email is not configured.

For Gmail:
1. Turn on 2-Step Verification for the sending Google account.
2. Create a Google App Password in the Google Account security settings (if App Passwords is available).
3. Use the 16-character App Password, not your normal Gmail password.
4. Put the settings in `.env`:

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USE_SSL=false
SMTP_USERNAME=your-business-gmail@gmail.com
SMTP_PASSWORD=your-16-character-app-password
EMAIL_FROM=your-business-gmail@gmail.com
ENQUIRY_TO_EMAIL=bktechnologies047@gmail.com
```

5. Stop and restart Uvicorn after editing `.env`.

The app sends an email notification to `ENQUIRY_TO_EMAIL` for each new enquiry. A mail delivery error does not discard the saved enquiry; the form reports whether the email was sent, and SMTP exceptions are logged in the server terminal. If the form says the enquiry was saved but email was not sent, verify the SMTP settings and restart Uvicorn. For production, use a dedicated business email provider and its current SMTP instructions.

## 8. Test

1. Open the website and submit a test enquiry.
2. Confirm the success message appears.
3. Open `/admin`, sign in using `ADMIN_USERNAME` and `ADMIN_PASSWORD` from `.env`.
4. Check the enquiry, refresh, export CSV, and test deletion.
5. Check email delivery if SMTP is configured.

## API endpoints

- `POST /api/enquiries` — validate and save a public enquiry
- `POST /api/admin/session` — admin login
- `GET /api/admin/me` — verify admin session
- `POST /api/admin/logout` — log out
- `GET /api/admin/enquiries` — list enquiries (admin only)
- `DELETE /api/admin/enquiries/{id}` — delete an enquiry (admin only)
- `GET /api/admin/export` — export enquiries as CSV (admin only)

## Before public deployment

- Deploy behind HTTPS and set `COOKIE_SECURE=true`.
- Use a strong, unique `APP_SECRET_KEY` and admin password.
- Keep `.env` and the SQLite database private and backed up.
- Configure SMTP and verify the sender/provider limits.
- Add rate limiting, spam protection (e.g. CAPTCHA), database backups, and monitoring before accepting public traffic.
- Use a managed database if you expect concurrent traffic or business-critical records.
- Do not expose `/docs` publicly if you do not want the API schema public.
- This starter is suitable for local development/testing; it is not a substitute for a production security review.


## Deploy to Render

This repository is structured with `main.py`, `requirements.txt`, and the `static/` folder at the repository root.

- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

In Render → Settings → Environment, add these variables:
- `APP_SECRET_KEY`: a newly generated random secret of at least 32 characters
- `ADMIN_USERNAME`: your chosen admin username
- `ADMIN_PASSWORD`: a unique password of at least 12 characters
- `COOKIE_SECURE`: `true`
- `SESSION_HOURS`: `8`

Add SMTP variables only if email notifications are needed. Use a Gmail App Password, never your normal Gmail password. Do not commit `.env`, database files, or passwords to GitHub.

The SQLite database on a free Render instance may not persist across redeploys/restarts. Use a persistent disk or managed database before relying on it for business enquiries.
