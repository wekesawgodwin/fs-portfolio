# Machine Learning Engineer Portfolio + Editorial CMS

A production-shaped portfolio for a machine learning engineer with a software engineering background. It combines a warm, futuristic résumé, evidence-based ML project case studies, interactive demos, a public technical blog, and a private editorial dashboard.

The full local application runs with one Docker Compose command. Portfolio content, articles, comments, replies, and likes are stored in PostgreSQL. Uploaded blog media is stored in a persistent volume. The repository is also prepared for a two-service Railway deployment.

## Contents

- [Features](#features)
- [Architecture](#architecture)
- [Quick start with Docker](#quick-start-with-docker)
- [Writing and publishing](#writing-and-publishing)
- [Local development without Docker](#local-development-without-docker)
- [Environment variables](#environment-variables)
- [Database model](#database-model)
- [API reference](#api-reference)
- [Project demos and data behavior](#project-demos-and-data-behavior)
- [Deploying on Railway](#deploying-on-railway)
- [Security checklist](#security-checklist)
- [Backups and upgrades](#backups-and-upgrades)
- [Testing and validation](#testing-and-validation)
- [Troubleshooting](#troubleshooting)

## Features

### Portfolio

- Responsive, print-friendly homepage résumé
- Honest positioning around transferable software engineering experience
- Database-backed profile, experience, skills, education, principles, social links, and projects
- Four detailed case studies with architecture, evaluation, limitations, and next steps
- Interactive dashboards for healthcare RAG, fraud detection, gold forecasting, and stock volatility forecasting
- Mobile navigation, motion with reduced-motion support, and a warm futuristic design system

### Public blog

- Searchable, tag-filtered article index at `/blog`
- Rich article pages at `/blog/{slug}`
- Headings, emphasis, links, lists, block quotes, dividers, images, tables, and code areas
- Article view counts and automatic reading-time estimates
- Persistent article likes using an anonymous browser visitor identifier
- Visitor comments, nested replies, and comment likes
- Built-in preview articles when the frontend is intentionally run without an API

### Admin dashboard

- Private sign-in at `/admin/login`
- JWT-protected API routes; the configured password never ships in frontend code
- Metrics for posts, views, likes, and comments
- Create, edit, publish, unpublish, and delete articles
- Draft and published states
- Rich editor with headings, bold, italic, underline, lists, block quotes, links, tables, code blocks, dividers, and inline image upload
- JPG, PNG, WebP, and GIF uploads up to 5 MB
- Comment approval, hiding, and deletion
- Server-side HTML sanitization before content is stored

## Architecture

```mermaid
flowchart TD
    Browser[React portfolio, blog, and admin] -->|JSON and multipart uploads| API[FastAPI application]
    API -->|SQLAlchemy async| DB[(PostgreSQL 16)]
    API --> Media[(Persistent uploads volume)]
    API --> Feeds[Public market data providers]
    Browser --> LocalDocs[Local RAG document parsing]
```

The React application is the only public UI. FastAPI owns authentication, sanitization, persistence, moderation, and uploaded media. PostgreSQL is the system of record.

The frontend includes display fallbacks so a static visual preview remains useful when an API is not configured. Persistent publishing, comments, likes, and uploads require FastAPI and PostgreSQL.

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React 19, JSX, Next-compatible Vinext/Vite routing, CSS |
| Backend | FastAPI, Pydantic, PyJWT, Bleach |
| Data | PostgreSQL 16, SQLAlchemy 2 async, asyncpg |
| Files | Local filesystem with Docker/Railway persistent volume |
| Infrastructure | Docker, Docker Compose, Railway-ready Dockerfiles |

## Quick start with Docker

### Prerequisites

- Docker Desktop or Docker Engine with the Compose plugin
- At least 2 GB of free memory
- Ports `3000` and `8000` available

### 1. Create the environment file

From the repository root:

```bash
cp .env.example .env
```

Edit `.env`. The password embedded in `DATABASE_URL` must match `POSTGRES_PASSWORD`:

```dotenv
POSTGRES_DB=portfolio
POSTGRES_USER=portfolio
POSTGRES_PASSWORD=choose-a-local-database-password
DATABASE_URL=postgresql+asyncpg://portfolio:choose-a-local-database-password@db:5432/portfolio

ADMIN_EMAIL=you@example.com
ADMIN_PASSWORD=choose-a-strong-admin-password
JWT_SECRET=replace-with-a-long-random-value
```

Generate a suitable JWT secret:

```bash
openssl rand -hex 32
```

### 2. Launch the complete stack

```bash
docker compose up --build
```

Compose waits for PostgreSQL to become healthy before starting the API, and for the API to become healthy before starting the web application.

### 3. Open the application

| Destination | URL |
|---|---|
| Portfolio | http://localhost:3000 |
| Blog | http://localhost:3000/blog |
| Admin sign-in | http://localhost:3000/admin/login |
| API health | http://localhost:8000/health |
| Interactive API docs | http://localhost:8000/docs |

Use the `ADMIN_EMAIL` and `ADMIN_PASSWORD` from `.env` on the sign-in page. The API returns a time-limited JWT stored in browser local storage.

### 4. Stop or restart

Stop without deleting data:

```bash
docker compose down
```

Rebuild after source changes:

```bash
docker compose up --build
```

Do not add `--volumes` unless you intentionally want to erase this project’s local database and uploaded files.

## Writing and publishing

### Create an article

1. Select **New article** in the dashboard.
2. Enter a title and excerpt.
3. Optionally enter a slug. If omitted, the API derives one from the title. Duplicate slugs receive a numeric suffix.
4. Enter comma-separated tags.
5. Write and format the article.
6. Choose **Save as draft** or **Publish now**.

Draft posts only appear in the admin dashboard. Published posts appear in the public blog immediately.

### Add images

Use the **Image** toolbar button to upload an image. The API authenticates the request, checks the type and 5 MB limit, assigns a collision-resistant name, writes the file to `UPLOAD_DIR`, stores its metadata, and returns a `/uploads/{filename}` URL.

You may set a featured-image URL in article metadata. A relative `/uploads/...` URL is resolved against `NEXT_PUBLIC_API_BASE_URL`.

### Insert code and tables

- **`</>`** inserts a `<pre><code>` code area.
- **Table** inserts a two-column starter table whose placeholder cells can be replaced.
- The API sanitizes the final HTML with a strict allowlist. Scripts, event handlers, iframes, and unsafe attributes are removed.

### Moderate discussion

Open **Comments** to approve, hide, or permanently delete a comment. Public comments are approved immediately in this MVP; the moderation status is already present if you later switch creation to `pending`.

Deleting a top-level comment removes its replies through database cascading. Emails are visible only to the administrator and are never returned by public comment endpoints.

## Local development without Docker

Run PostgreSQL separately, or keep only the Compose database running:

```bash
docker compose up db
```

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env`. When the backend runs on the host, the database host is `localhost`, not `db`:

```dotenv
DATABASE_URL=postgresql+asyncpg://portfolio:your-password@localhost:5432/portfolio
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
PUBLIC_BASE_URL=http://localhost:8000
UPLOAD_DIR=./uploads
ADMIN_EMAIL=you@example.com
ADMIN_PASSWORD=your-admin-password
JWT_SECRET=your-long-random-secret
```

Start FastAPI:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend

In another terminal, from the repository root:

```bash
npm ci
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000 npm run dev
```

Open the URL printed by Vite, normally `http://localhost:3000`.

## Environment variables

### Database and API

| Variable | Required | Example | Purpose |
|---|---:|---|---|
| `DATABASE_URL` | Yes | `postgresql+asyncpg://user:pass@db:5432/portfolio` | PostgreSQL connection. Railway `postgresql://` and `postgres://` URLs are normalized automatically. |
| `CORS_ORIGINS` | Yes | `http://localhost:3000` | Comma-separated browser origins. Do not add paths or trailing slashes. |
| `ENVIRONMENT` | No | `production` | Environment label. |
| `PUBLIC_BASE_URL` | Yes for uploads | `http://localhost:8000` | Public API origin used in absolute media URLs. |
| `UPLOAD_DIR` | Yes | `/app/uploads` | Uploaded blog-media directory. |
| `PORT` | Platform-provided | `8000` | Runtime port; both Dockerfiles respect Railway’s value. |

### Admin authentication

| Variable | Required | Guidance |
|---|---:|---|
| `ADMIN_EMAIL` | Yes | Single administrator account for this MVP. |
| `ADMIN_PASSWORD` | Yes | Use a unique, randomly generated password. |
| `JWT_SECRET` | Yes | At least 32 random bytes; never commit the production value. |
| `JWT_EXPIRE_MINUTES` | No | Defaults to 720 minutes. |

### Frontend

| Variable | Required | Example | Purpose |
|---|---:|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | Yes for full functionality | `http://localhost:8000` | Public FastAPI origin baked into the browser build. |

`NEXT_PUBLIC_API_BASE_URL` is public and must never contain credentials or tokens.

## Database model

The API creates tables automatically on startup and inserts sample content only when the relevant tables are empty.

### Portfolio tables

- `profiles`
- `social_links`
- `principles`
- `experiences`
- `projects`
- `project_details`
- `skill_groups`
- `education`

### Blog tables

| Table | Purpose |
|---|---|
| `blog_posts` | Title, slug, excerpt, sanitized HTML, tags, state, metrics, and timestamps |
| `blog_comments` | Reader comments and self-referencing nested replies |
| `blog_post_likes` | Unique post/visitor likes |
| `blog_comment_likes` | Unique comment/visitor likes |
| `media_assets` | Uploaded file metadata and URL |

Likes use a unique constraint on `(content_id, visitor_id)`. Clicking a liked item again removes the like.

For a mature production system, add Alembic migrations before changing existing columns. `create_all()` creates missing tables but does not migrate altered columns.

## API reference

FastAPI’s live OpenAPI UI is available at `/docs`.

### Public portfolio and demos

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/health` | Database-backed health check |
| `GET` | `/api/v1/portfolio` | Aggregated résumé and project content |
| `GET` | `/api/v1/projects/{slug}` | One project case study and demo configuration |
| `POST` | `/api/v1/rag/query` | Grounded healthcare reference question |
| `POST` | `/api/v1/fraud/receipt` | Claims receipt intake and extraction |

### Public blog

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/api/v1/blog/posts` | Published articles; supports `limit`, `offset`, and `search` |
| `GET` | `/api/v1/blog/posts/{slug}` | Published article; increments its view count |
| `GET` | `/api/v1/blog/posts/{slug}/comments` | Approved comments as a nested reply tree |
| `POST` | `/api/v1/blog/posts/{slug}/comments` | Create a comment or reply |
| `POST` | `/api/v1/blog/posts/{slug}/like` | Toggle a post like |
| `POST` | `/api/v1/blog/comments/{id}/like` | Toggle a comment like |

### Protected admin API

Except for login, these require `Authorization: Bearer {token}`.

| Method | Route | Purpose |
|---|---|---|
| `POST` | `/api/v1/admin/login` | Exchange configured credentials for a JWT |
| `GET` | `/api/v1/admin/me` | Validate a token |
| `GET` | `/api/v1/admin/stats` | Editorial metrics |
| `GET` | `/api/v1/admin/posts` | List drafts and published articles |
| `POST` | `/api/v1/admin/posts` | Create an article |
| `PUT` | `/api/v1/admin/posts/{id}` | Replace editable article fields |
| `DELETE` | `/api/v1/admin/posts/{id}` | Delete an article and its discussion |
| `GET` | `/api/v1/admin/comments` | List comments with private metadata |
| `PATCH` | `/api/v1/admin/comments/{id}` | Change moderation status |
| `DELETE` | `/api/v1/admin/comments/{id}` | Delete a comment |
| `POST` | `/api/v1/admin/media` | Upload an article image |

## Project demos and data behavior

Current slugs are `healthcare-rag`, `fraud-detection`, `gold-forecast`, and `stock-volatility-forecast`. Each case study is at `/projects/{slug}` and its dashboard at `/projects/{slug}/demo`.

### Healthcare RAG

The browser indexes multiple text-bearing files without uploading them to the API. Supported formats include PDF, DOCX, ODT, ODP, PPTX, XLSX, EPUB, RTF, HTML, Markdown, CSV, TSV, JSON, YAML, XML, logs, and plain text. Images and scanned PDFs without a text layer are rejected because OCR is outside this MVP.

### Claims receipt review

The API accepts PNG, JPEG, WebP, PDF, TXT, CSV, and JSON receipts up to 8 MB. Structured text receives deterministic extraction. Image and PDF receipts are accepted for review without presenting the preview as medically reliable OCR.

### Gold and stock monitoring

Market dashboards use public feeds with independent fallbacks and a bounded stale cache. They preserve chronological train/test order, evaluate on the newest holdout period, and display actual observations beside model predictions and a naive baseline. Macro publication delays and market-closed states are labeled.

These dashboards are demonstrations, not investment advice or trading systems.

## Deploying on Railway

Use one Railway project with PostgreSQL and two services built from this repository.

### 1. Push the repository

Push the project to a private Git repository. Do not commit `.env`, production secrets, database dumps, or user uploads.

### 2. Add PostgreSQL

Create a Railway project and add PostgreSQL. Keep its generated `DATABASE_URL`; FastAPI accepts Railway’s standard URL format.

### 3. Create the backend service

1. Add a service from the repository.
2. Set **Root Directory** to `/backend`.
3. Railway will use `backend/Dockerfile` and `backend/railway.toml`.
4. Add a public domain, for example `https://portfolio-api.example.up.railway.app`.
5. Add variables:

```dotenv
DATABASE_URL=${{Postgres.DATABASE_URL}}
ADMIN_EMAIL=your-real-email@example.com
ADMIN_PASSWORD=a-unique-random-password
JWT_SECRET=a-long-random-secret
JWT_EXPIRE_MINUTES=720
UPLOAD_DIR=/app/uploads
PUBLIC_BASE_URL=https://portfolio-api.example.up.railway.app
CORS_ORIGINS=https://portfolio-web.example.up.railway.app
ENVIRONMENT=production
```

Use Railway’s variable-reference selector for PostgreSQL rather than copying a rotating secret.

6. Add a persistent volume mounted at `/app/uploads`.
7. Deploy and verify `https://your-api-domain/health`.

Without a volume, uploaded images can disappear when Railway replaces the container. For higher scale, replace filesystem media with S3-compatible object storage.

### 4. Create the frontend service

1. Add another service from the same repository.
2. Keep **Root Directory** at `/`.
3. Railway will use the root `Dockerfile` and `railway.toml`.
4. Set this public value before building:

```dotenv
NEXT_PUBLIC_API_BASE_URL=https://portfolio-api.example.up.railway.app
```

5. Deploy and add a public domain.

Because `NEXT_PUBLIC_*` values are compiled into the browser bundle, redeploy the frontend after changing the API domain.

### 5. Finalize CORS

Set the backend `CORS_ORIGINS` to the exact frontend origin. Multiple origins are comma-separated:

```dotenv
CORS_ORIGINS=https://www.example.com,https://portfolio-web.example.up.railway.app
```

Do not include paths or trailing slashes. Redeploy the backend, then test sign-in, image upload, publishing, commenting, replies, and likes.

### 6. Custom domains

For `www.example.com` and `api.example.com`:

```dotenv
# frontend
NEXT_PUBLIC_API_BASE_URL=https://api.example.com

# backend
PUBLIC_BASE_URL=https://api.example.com
CORS_ORIGINS=https://www.example.com
```

Wait for Railway’s certificates before diagnosing browser CORS errors.

## Security checklist

Before public deployment:

- Replace every placeholder credential.
- Generate a random `JWT_SECRET` of at least 32 bytes.
- Use HTTPS only.
- Restrict `CORS_ORIGINS` to real frontend domains.
- Do not expose PostgreSQL publicly unless necessary.
- Mount and back up persistent upload storage.
- Keep dependencies and base images updated.
- Add rate limiting for login, comments, and likes.
- Add CAPTCHA or stronger spam protection if needed.
- Consider password hashing and a user table when expanding beyond one environment-configured administrator.
- Consider pending-by-default comments for a high-traffic site.
- Review privacy requirements before retaining commenter emails.

The MVP includes a honeypot for simple bots, allowlist HTML sanitization, React text rendering for comments, restricted media types/sizes, and signed-token admin protection.

## Backups and upgrades

### Local database backup

```bash
docker compose exec -T db pg_dump -U portfolio -d portfolio > portfolio-backup.sql
```

Back up the upload volume separately if it contains media you need.

### Local restore

Restore only into the intended database:

```bash
cat portfolio-backup.sql | docker compose exec -T db psql -U portfolio -d portfolio
```

### Reset disposable sample data

```bash
docker compose down --volumes
docker compose up --build
```

This permanently removes this project’s local PostgreSQL and upload volumes.

### Schema migrations

This MVP uses `Base.metadata.create_all()` so fresh deployments start automatically. Before breaking schema changes on valuable data, add Alembic, generate and review a migration, back up PostgreSQL, and run the migration as a release step.

## Testing and validation

### Frontend

```bash
npm ci
npm run lint
npm run build
npm test
```

### Backend syntax

```bash
python3 -m compileall backend/app
```

### Container smoke test

```bash
docker compose up --build -d
docker compose ps
curl --fail http://localhost:8000/health
curl --fail http://localhost:8000/api/v1/blog/posts
curl --fail http://localhost:3000/blog
```

### Login API smoke test

```bash
curl -X POST http://localhost:8000/api/v1/admin/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@example.com","password":"your-configured-password"}'
```

Do not paste real production tokens into issue trackers or shared shell history.

## Troubleshooting

### The blog shows preview articles

The browser cannot reach `NEXT_PUBLIC_API_BASE_URL`. Confirm FastAPI is healthy, the frontend was built with the correct API URL, both use HTTPS in production, and the frontend origin is in `CORS_ORIGINS`.

### Admin sign-in says the API is unavailable

Inspect `/api/v1/admin/login` in the browser Network tab. A missing request usually means the build lacks `NEXT_PUBLIC_API_BASE_URL`. A CORS error means the exact frontend origin is absent from `CORS_ORIGINS`. A `401` means credentials do not match the backend environment.

### An uploaded image disappears after deployment

The upload directory is not persistent. In Compose, confirm `portfolio_uploads:/app/uploads`. In Railway, attach a volume at `/app/uploads` and set `UPLOAD_DIR=/app/uploads`.

### PostgreSQL authentication fails locally

The `DATABASE_URL` password must match `POSTGRES_PASSWORD`. Changing `.env` does not rewrite an initialized volume. Restore the old password or reset disposable volumes.

### Railway health check fails

- Confirm the backend service root is `/backend`.
- Confirm `DATABASE_URL` references Railway PostgreSQL.
- Inspect logs for connection retries.
- Do not include quotes around variable values.
- The Dockerfile already listens on Railway’s `PORT`.

### The browser reports mixed content

An HTTPS frontend cannot call HTTP. Use the Railway HTTPS API domain and rebuild the frontend.

### A rich-text element disappears after saving

The API strips tags and attributes outside the allowlist in `backend/app/blog.py`. Extend `ALLOWED_TAGS` or `ALLOWED_ATTRIBUTES` deliberately; never allow scripts, inline events, or unrestricted iframes.

## Personalization checklist

- Replace identity and contact placeholders in `backend/app/seed_data.py`.
- Keep the display fallback in `app/data.js` aligned with database seed content.
- Update project narratives in `backend/app/project_data.json`.
- Replace repository and social URLs.
- Change the `YN` initials in blog/admin branding if needed.
- Replace or edit the sample blog posts.
- Remove any measured claim you cannot substantiate.
- Set production credentials and CORS values.
- Add analytics, privacy information, and monitoring appropriate to your audience.

## Repository map

```text
app/
  admin/                  Admin routes
  blog/                   Public blog routes
  AdminDashboard.jsx      Editorial dashboard and moderation
  RichTextEditor.jsx      Rich editor and media upload
  BlogIndex.jsx           Public article index
  BlogPost.jsx            Article, likes, comments, and replies
  Portfolio.jsx           Homepage résumé
backend/
  app/blog.py             Blog/admin API, auth, sanitization, uploads
  app/blog_seed.py        First-run sample articles
  app/models.py           SQLAlchemy models
  app/main.py             FastAPI application
  Dockerfile              API image
Dockerfile                Frontend image
docker-compose.yml        PostgreSQL + API + frontend
.env.example              Safe configuration template
```

## License and data-use note

Add your preferred license before redistribution. Market providers may impose attribution, caching, or commercial-use requirements; review each provider’s terms before using the demos commercially.
