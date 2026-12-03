# Code Health Dashboard

Clone a Git repository, get a code-health analysis, and ask questions about the code with answers that cite their source files and line ranges.

- **Backend:** Django 6 + Django REST Framework, SimpleJWT, SQLite
- **Frontend:** React (Vite) + Bootstrap (react-bootstrap)

## Features

| Area | What it does |
|---|---|
| Auth | Register / log in with JWT (30 min access token, 7 day refresh, auto-refresh in the UI) |
| Permissions | Per-project roles. **Owner**: everything, including delete and sharing. **Editor**: read, re-analyze, chat. **Viewer**: read and chat. Users with no role get 404, so the project's existence isn't revealed |
| Cloning | Shallow `git clone` (http/https only) in a background thread. Status moves pending → cloning → analyzing → ready/failed, and the checkout is deleted afterwards |
| Health analysis | Per file: LOC, comments, functions, cyclomatic complexity (exact for Python via `ast`, heuristic for other languages), longest function, TODO/FIXME count. Each file gets a 0–100 score, and the project score is LOC-weighted |
| Retrieval | Source is split into overlapping 40-line chunks. Questions are matched with BM25, with Markdown down-weighted so code ranks first |
| AI chat | The top 6 chunks go to Claude with instructions to cite `[n]`. The UI shows the answer and expandable sources (`path:start-end` plus snippet) |

## Run it

### Backend
```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows;  source venv/bin/activate on macOS/Linux
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver     # http://127.0.0.1:8000
```
Requires `git` on the PATH.

### Configuration (`backend/.env`)

Settings are read from `backend/.env`, which is git-ignored and must never be committed. Create it from the template:

```powershell
cd backend
Copy-Item .env.example .env
# generate a Django secret key and paste it into DJANGO_SECRET_KEY:
.\venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(50))"
notepad .env     # set DJANGO_SECRET_KEY and ANTHROPIC_AUTH_TOKEN
```

| Variable | Purpose |
|---|---|
| `DJANGO_SECRET_KEY` | **Required.** The server refuses to start without it |
| `DJANGO_DEBUG` | `1` for local development. Defaults to off, so set it to `0` or omit it anywhere hosted |
| `CORS_ALLOWED_ORIGINS` | Defaults to the Vite dev server (`http://localhost:5173`, `http://127.0.0.1:5173`) |
| `ANTHROPIC_BASE_URL` | AI gateway URL (ThoughtLine: `https://ai.thoughtlinetech.com`). There is no default, so the app never falls back to api.anthropic.com |
| `ANTHROPIC_AUTH_TOKEN` | Gateway token, sent as `Authorization: Bearer`. Never logged or returned |
| `ANTHROPIC_MODEL` | Must be a model ID the gateway knows, e.g. `claude-sonnet-5-5` (an alias like `sonnet` is rejected) |

Variables already set in your shell take precedence over `.env`, so a stale `$env:ANTHROPIC_MODEL` will override the file. Clear it with `Remove-Item Env:ANTHROPIC_MODEL`.

If the base URL or token is missing, or the gateway call fails, chat still returns the ranked sources with a note. The frontend holds no keys; all AI calls go through the backend.

### Frontend
```bash
cd frontend
npm install
npm run dev                    # http://localhost:5173
```
Set `VITE_API_URL` if the API is not at `http://127.0.0.1:8000/api`.

## API

All endpoints are under `/api/`. Everything except register and login needs `Authorization: Bearer <access>`.

```
POST /auth/register/   POST /auth/login/   POST /auth/refresh/   GET /auth/me/
GET|POST   /projects/                       list / create (create starts cloning)
GET|DELETE /projects/{id}/                  detail / delete (owner)
POST       /projects/{id}/analyze/          re-run analysis (owner, editor)
GET        /projects/{id}/files/            per-file metrics
GET|POST   /projects/{id}/members/          list / share {username, role} (owner)
DELETE     /projects/{id}/members/{mid}/    revoke (owner)
GET|POST   /projects/{id}/chat/             history / ask {question} -> {answer, sources[]}
```

## Tests
```bash
cd backend && python manage.py test     # 9 tests: auth, roles and isolation, analysis metrics, URL validation, pipeline, chat and sources
cd frontend && npm run build
```
The backend tests patch the clone step, so they don't need network access or an API key.

Besides the tests, I ran the whole backend flow against a live server with a real clone (`pallets/click`): 135 files analyzed and health score 86.8. A nonexistent repo was reported as `failed` with a message, and chat returned code sources.

## Limitations

- Analysis runs in a plain background thread inside the web process. A server restart mid-analysis leaves the project stuck at `cloning` or `analyzing`, and **Re-analyze** is disabled while it's in that state (the project can still be deleted). Use Celery or similar for production.
- Only public repositories are supported, because there is no credential handling.
- Complexity for non-Python languages is regex-based and approximate. Retrieval is lexical (BM25), not embeddings, so a question that shares no words with the code can miss.
- Limits: files over 300 KB and anything past the first 2000 source files are skipped.
- The frontend has no automated tests. It builds and lints cleanly, but I did not click through it in a browser.
- Question text and the retrieved code excerpts are sent to the configured gateway when `ANTHROPIC_BASE_URL` and `ANTHROPIC_AUTH_TOKEN` are set.
- Tokens are kept in `localStorage`, which is simple but exposed to XSS.
