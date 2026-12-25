# PosterFy

PosterFy is a lightweight, single-user publishing workspace for manually prepared content. It never generates, rewrites, or enhances user content. The app supports YouTube, LinkedIn, Instagram, Facebook, and Threads through server-side official APIs.

## Stack and setup

- React + Vite + TypeScript + Tailwind CSS
- FastAPI + PyMongo `AsyncMongoClient`
- Native MongoDB at `mongodb://127.0.0.1:27001`
- RustFS/S3-compatible media bucket `posterfy-media` (with a local cache under `backend/uploads/` for provider upload adapters)
- Three MongoDB collections: `connected_accounts`, `posts`, `publish_results`

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. The frontend has only **Create Post**, **Accounts**, and **History** screens and uses a compact responsive layout.

## Security and database

PosterFy uses the authenticated `posterfy_user` MongoDB user with `readWrite` limited to `posterfy` and `posterfy_test`. OAuth tokens are encrypted with an independent Fernet key. No administrator credentials, provider secrets, or source-project encryption keys are exposed to the browser or committed.

## OAuth callbacks

PosterFy derives provider callbacks from one environment base by default:

```text
OAUTH_REDIRECT_BASE=http://127.0.0.1:8000/api/oauth
# Optional public media override; when empty, Instagram/Threads use RustFS presigned URLs.
PUBLIC_MEDIA_BASE_URL=
RUSTFS_ENDPOINT=http://127.0.0.1:9000
RUSTFS_BUCKET=posterfy-media
RUSTFS_CREDENTIALS_FILE=C:\\Users\\4004\\Downloads\\credentials.json
```

For Render, set only `OAUTH_REDIRECT_BASE=https://posterfy-api.onrender.com/api/oauth`. The provider consoles still require each exact generated callback URL to be registered; arbitrary wildcard redirect URLs are not supported.

Media uploads are streamed to RustFS using the credentials file above and are served through short-lived presigned URLs. The local cache is retained for platform adapters that need a filesystem path; deleting media removes the local copy and asynchronously removes the RustFS object. The credentials file is read server-side only and must never be committed or exposed to the frontend.

Backblaze B2 can be used without changing application code because it provides an S3-compatible API. Set `B2_S3_ENDPOINT` to the bucket's exact region endpoint (for example `https://s3.us-east-005.backblazeb2.com`), `B2_BUCKET` to the private bucket name, `B2_APPLICATION_KEY_ID` to a Backblaze **Application Key ID** and `B2_APPLICATION_KEY` to its **Application Key**. Do not use the account ID or the master account password; those authenticate the native B2 API but are rejected by the S3 API. These values are server-side production environment variables; never put them in React code or commit them. See [Backblaze S3-compatible app keys](https://www.backblaze.com/docs/cloud-storage-s3-compatible-app-keys).

PosterFy applies a 30-day retention policy (`MEDIA_RETENTION_DAYS=30`). RustFS receives a bucket lifecycle rule, and the backend performs a startup cleanup of expired media, post history, and publish-result records. The actual published content on social platforms is not deleted by PosterFy.

## Authentication

PosterFy requires a registered user before any account, upload, post, history, or OAuth operation is available. Passwords use Argon2id hashes and are never stored in plaintext. Login sessions use expiring HttpOnly cookies; state-changing requests also require the CSRF token sent by the frontend. Every connected account, media item, post, and publish result is scoped by the authenticated user ID.

`/api/oauth/{platform}/start` returns JSON. The frontend then uses top-level `window.location.assign()`; external provider redirects are never followed by fetch/XHR. Callback state is signed and expires after ten minutes. Successful callbacks return to Accounts; provider failures remain visible as errors.

Threads uses the existing `linkedinpostsai` Threads credentials when present under `THREADS_APP_ID` / `THREADS_APP_SECRET`, requests only `threads_basic` and `threads_content_publish`, exchanges short-lived codes for long-lived tokens, refreshes near-expiry tokens, and verifies the Threads profile.

Read the complete console instructions in [SOCIAL_MEDIA_SETUP.md](./SOCIAL_MEDIA_SETUP.md). Existing `linkedinpostsai` ngrok callbacks were inspected read-only and were not removed or redirected.

## Publishing support

- YouTube: regular videos and Shorts-compatible uploads.
- LinkedIn: text, image, and video posts.
- Instagram: image, carousel, and Reel containers with processing polling.
- Facebook: Page text, image, video, and Reel flows.
- Threads: text, single image, video, and 2-20 item carousel containers with processing polling.

Instagram and Threads media containers use short-lived RustFS presigned URLs by default, so a separate public media hostname is not required. Set `PUBLIC_MEDIA_BASE_URL` only if you intentionally provide an approved public HTTPS media origin.

## Verification

```powershell
cd frontend
npm run typecheck
npm run lint
cd ..\backend
python -m compileall -q app tests
python -m pytest -q
python -m pip check
```

Latest local verification:

- MongoDB authenticated CRUD and indexes: passed against `posterfy_test`.
- Backend tests: **16 passed, 0 skipped** (including Threads OAuth, mocked text/image/video/carousel publishing, processing failure, callback handling, Meta signed-request deletion, and duplicate prevention).
- Frontend TypeScript typecheck and ESLint: passed.
- Backend and frontend HTTP responses: HTTP 200.
- Headed browser: five platform choices, all three screens, media preview, disconnected validation, and responsive layouts exercised. No real social content was published.
- Provider account connection remains dependent on developer-console callback registration, tester/login consent, and required permissions. A generated URL or provider login page is not treated as a connected account.

## Constraints

No AI, Docker, SQLite, Redis, RabbitMQ, scheduling, analytics, inbox, payments, or extra application screens are included.
