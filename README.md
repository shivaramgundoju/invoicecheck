# InvoiceCheck

A small review tool for supplier invoices. You upload a PDF or a picture of an invoice,
the app pulls out the important fields (supplier, invoice number, dates, totals, line
items), runs some arithmetic and duplicate checks, and puts everything next to a preview
of the original document so a person can check it.

It does not approve, schedule or pay anything. It only helps someone read the invoice
faster and notice the mistakes before they enter it somewhere else.

**Live app:** <https://invoicecheck-nine.vercel.app>
**API:** <https://invoicecheck-api.onrender.com/api/health>

---

## Why I built it

Accounts teams get invoices in every shape imaginable: clean digital PDFs, scanned
copies, photos taken on a phone. Someone then retypes the numbers into a payment system.
That is slow, repetitive, and easy to get wrong. A decimal point moves, a due date is
mistyped, or the same invoice gets entered twice.

The real danger isn't bad OCR. It's a tool that sounds confident when it shouldn't. Some
things should always stop and ask a human:

- an invoice with no invoice number on it;
- a date like `04/03` that could be April or March;
- a second copy of an invoice that was already entered.

So this app is a review workspace, not an auto-approver. Every uncertain value is left
blank and flagged, rather than guessed.

## What it does

- Reads text out of digital PDFs with PyMuPDF, and out of scans/photos with Tesseract OCR.
- Sends the text to an LLM (when a key is configured) and asks for strict JSON back.
- Falls back to a clearly labelled local rule-based parser when there's no key or the
  LLM fails.
- Runs deterministic checks using `Decimal` arithmetic: required fields, date order,
  line-item maths, subtotal/tax/total reconciliation, duplicates.
- Compares each new invoice against earlier ones by file hash and by supplier + invoice
  number.
- Shows the original document side by side with editable extracted fields.
- Lets a clerk mark an invoice as reviewed. Editing it afterwards reopens it.
- Never pays, approves or schedules anything.

## How it works

```
Browser (React)
   |  fetch JSON / multipart form
   v
FastAPI  (/api)
   |
   +-- check file type, size and signature
   +-- hash the file, store it in Postgres
   +-- get text: PDF text layer, or render pages + Tesseract OCR
   +-- extract fields: LLM JSON, or the labelled local parser
   +-- normalise and validate the values (Pydantic + Decimal)
   +-- look for duplicates
   +-- save invoice, line items, check results and review status
   |
   v
Postgres (Neon)
```

The API splits neatly: `routes/` handles HTTP and saving, `services/` holds the real
logic (PDF text, OCR, AI extraction, validation). The browser never calculates
authoritative totals; it sends corrections to `PUT /api/invoices/{id}` and the server
decides the status.

Duplicate detection checks two things, in order:

1. the SHA-256 hash of the file (identical upload);
2. normalised supplier name (ignoring case, punctuation, `Ltd`/`Limited`, with a 0.9
   fuzzy threshold) plus the normalised invoice number.

It can only see invoices inside this app. It has no idea whether the council already
paid something in its own system, and the UI says so.

## Tech stack

| Layer | What I used |
| --- | --- |
| Frontend | React 18, Vite, plain JSX, Tailwind CSS 3 |
| Backend | Python, FastAPI, Pydantic 2 |
| PDF text | PyMuPDF |
| OCR | Tesseract 5 via pytesseract + Pillow |
| Extraction | Any OpenAI-compatible chat API (Gemini in the live deployment) |
| Database | SQLAlchemy 2 — SQLite locally, Postgres (Neon) when deployed |
| Tests | pytest + FastAPI TestClient |

There's no React Router because the app is one page. No chart library, no component
library, no state-management framework — none of it was needed.

## Project structure

```
invoicecheck/
├── frontend/
│   └── src/
│       ├── components/      # upload panel, preview, extraction form, results, list
│       ├── pages/
│       ├── services/api.js
│       ├── utils/
│       ├── App.jsx
│       └── main.jsx
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── routes/
│   │   ├── services/        # pdf_extractor, ocr_service, ai_extractor,
│   │   │                    # document_processor, validation_service
│   │   ├── models/
│   │   ├── schemas/
│   │   └── database/
│   ├── scripts/             # install_tesseract.sh, start.sh, unpack_deb.py
│   ├── tests/
│   │   ├── fixtures/        # six synthetic invoices
│   │   ├── create_fixtures.py
│   │   ├── test_api.py
│   │   └── test_services.py
│   └── requirements.txt
├── docs/
│   ├── QUESTIONS_AND_ASSUMPTIONS.md
│   └── VERIFICATION_LOG.md
├── render.yaml
├── vercel.json
└── README.md
```

## Running it locally

You'll need:

- Python 3.11 or newer (I used 3.14 locally, 3.12 on Render);
- Node.js 18+ and npm;
- Tesseract 5.x if you want OCR on scans and photos. On Windows, the UB Mannheim
  installer is the usual choice. If it isn't on your `PATH`, set `TESSERACT_CMD` in
  `backend/.env`.

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

On macOS or Linux use `source .venv/bin/activate` and `cp .env.example .env`.

Tables are created automatically on startup. Locally the database is just
`backend/invoices.db`. Uploaded documents go into the `documents` table, not onto the
disk, which is what makes the free hosted setup possible.

API docs: <http://127.0.0.1:8000/docs> · health: <http://127.0.0.1:8000/api/health>

If Tesseract isn't installed the app still works: digital PDFs extract normally, scans
are stored but fall back to manual entry, and `/api/health` reports
`ocr_configured: false`.

### Frontend

In a second terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open <http://127.0.0.1:5173>. The default API URL is `http://localhost:8000/api`, and the
frontend origin must be listed in the backend's `CORS_ORIGINS`.

Production build: `npm run build`.

### Environment variables

Backend (`backend/.env`):

| Variable | Default | What it's for |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./invoices.db` | SQLAlchemy URL. Relative SQLite paths resolve from `backend/`. |
| `UPLOAD_DIR` | `./uploads` | Only used for documents saved before they moved into the database. New uploads never touch disk. |
| `MAX_UPLOAD_MB` | `10` | Upload size limit in MB. |
| `CORS_ORIGINS` | local Vite origins | Comma-separated allowed frontend origins. |
| `TESSERACT_CMD` | auto-detected | Optional explicit path to `tesseract.exe`. |
| `OCR_ZOOM` | `2.0` | How much to scale a PDF page before OCR. |
| `LLM_API_KEY` | empty | Turns on real AI extraction. Never commit it. |
| `OPENAI_API_KEY` | empty | Also accepted as a key name. |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | Any OpenAI-compatible base URL. |
| `LLM_MODEL` | `gpt-4o-mini` | Model name for that provider. |
| `LLM_TIMEOUT_SECONDS` | `45` | LLM request timeout. If it expires the app falls back to the local parser, so for slow local models set it higher. |

Frontend (`frontend/.env`):

| Variable | Default | What it's for |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000/api` | Backend base URL, including `/api`. |

Vite bakes this value into the bundle at build time, so changing it means rebuilding.

With no key the UI says "Demo mode. No LLM key is configured…" and the API returns
`extraction_mode: "demo_parser"`. That parser reads the real document text — it doesn't
return hardcoded values — it just follows rules instead of asking a model.

### Using a local Ollama model instead

Ollama speaks the same API, so nothing in the code changes. Start it with `ollama serve`,
pull a small model (`ollama pull gemma:2b`), then set:

```dotenv
LLM_API_KEY=ollama
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_MODEL=gemma:2b
LLM_TIMEOUT_SECONDS=180
```

The key is a placeholder because Ollama doesn't check it; the app just needs something
non-empty to switch AI extraction on.

Local models are slow on CPU, which is why extraction runs in a background task instead
of inside the upload request. The upload returns immediately, the record sits in
`processing`, and the page polls until it's done. On this machine (CPU only) `gemma:2b`
took about 38 seconds cold and 23 seconds warm on the normal fixture, and up to about
50–60 seconds on a denser invoice — a 60-second timeout cut real invoices off, so 180 is
the safer setting. When AI fails or times out you get
`extraction_mode: "local_fallback"` and a note on the review screen telling you to check
every field by hand.

### API endpoints

| Method | Path | What it does |
| --- | --- | --- |
| `POST` | `/api/invoices/upload` | Check and store one PDF/JPG/PNG. Returns `201` straight away with `extraction_mode: "processing"`; extraction and validation continue in the background. |
| `GET` | `/api/invoices?limit=25` | Recent invoices, newest first. |
| `GET` | `/api/invoices/{id}` | One invoice with its validation results. |
| `PUT` | `/api/invoices/{id}` | Save clerk corrections, re-run validation, reset review status to pending. |
| `POST` | `/api/invoices/{id}/review` | Mark as reviewed. Doesn't approve or pay anything. |
| `GET` | `/api/invoices/{id}/document` | The original document, inline. |
| `GET` | `/api/health` | Health, OCR availability and whether AI is configured. |

Errors come back with a reason: `415` unsupported type, `413` too large, `400` bad file
signature, `404` missing invoice, `500` processing failure. Uploads are checked by
extension, size *and* actual file signature, not just the MIME type the browser claims.

### Regenerating the test invoices

The six fixtures in `backend/tests/fixtures/` are committed. To rebuild them:

```powershell
cd backend
.venv\Scripts\python.exe tests/create_fixtures.py
```

Every supplier, address and amount in them is made up, and the documents say so.

## Deployment

The app is two pieces: a static frontend and a stateful API. They're hosted separately.

- **Frontend** — Vercel, at <https://invoicecheck-nine.vercel.app>
- **API** — Render free instance, at <https://invoicecheck-api.onrender.com>
- **Database** — Neon Postgres (free tier)

### Why there's no disk

A free Render instance has an ephemeral filesystem and can't attach a persistent disk. So
nothing important is written to it. The database lives in Neon, and each uploaded
document is stored as a blob in the `documents` table in that same database. One free
service instead of two, and no file system to lose on the next deploy.

### API on Render

`render.yaml` in the repo root defines the service: native Python runtime (no Docker),
root directory `backend`,

```
buildCommand: bash scripts/install_tesseract.sh && pip install -r requirements.txt
startCommand: bash scripts/start.sh
```

To set it up yourself: **New + → Blueprint**, pick this repo (or use the deploy button
below), then fill in the secrets `render.yaml` leaves blank.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/shivaramgundoju/invoicecheck)

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | Neon connection string, e.g. `postgresql://user:pass@ep-xxx.eu-central-1.aws.neon.tech/neondb?sslmode=require` |
| `CORS_ORIGINS` | The deployed frontend origin |
| `LLM_API_KEY` | Key for your provider |
| `LLM_BASE_URL` | Provider's OpenAI-compatible base URL |
| `LLM_MODEL` | Model name |

`postgres://` and `postgresql://` URLs are rewritten to the installed `psycopg` driver
automatically, and tables are created on first startup, so an empty Neon database is
enough. Free instances sleep after about 15 minutes without traffic and take roughly a
minute to wake; the first request after a nap is slow for that reason.

### AI provider

The live deployment uses **Gemini** through Google AI Studio's OpenAI-compatible
endpoint, because the free tier doesn't need billing details:

| Variable | Value |
| --- | --- |
| `LLM_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai` |
| `LLM_MODEL` | `gemini-3.5-flash-lite` |
| `LLM_API_KEY` | A key from <https://aistudio.google.com/apikey> |

Two things I ran into, in case you're setting this up:

- Only free-tier models work without billing enabled. `gemini-3.5-flash-lite` is one of
  them. A retired id like `gemini-2.5-flash` answers `404` for new accounts, so it's
  worth checking `GET {LLM_BASE_URL}/models` with your key before trusting a model name
  you found in a blog post.
- Since the March 2026 Gemini terms, only paid services may serve API clients to end
  users in the EEA/CH/UK. The free tier is fine for internal or non-EEA use.

Any OpenAI-compatible provider works the same way — swap the three variables. Other free
tiers I checked: Groq (`https://api.groq.com/openai/v1`, model `openai/gpt-oss-120b`),
OpenRouter (`https://openrouter.ai/api/v1`, any `:free` model), Cerebras
(`https://api.cerebras.ai/v1`). If the key is missing or the provider errors out, the app
falls back to the local parser and adds an `extraction_warnings` note explaining why.

### Frontend on Vercel

The Vercel project is connected to this GitHub repo, so a push to `master` deploys the
site. Because the repo root isn't the frontend, `vercel.json` tells Vercel where the real
app is:

```json
{
  "installCommand": "cd frontend && npm install",
  "buildCommand": "cd frontend && npm run build",
  "outputDirectory": "frontend/dist"
}
```

You only need one environment variable:

| Variable | Value |
| --- | --- |
| `VITE_API_BASE_URL` | `https://invoicecheck-api.onrender.com/api` |

Set it for the Production environment *before* the deploy you care about — it's inlined
into the JS at build time.

### Why the API isn't on Vercel

Storage is no longer the reason, since Postgres plus the `documents` table keeps nothing
on local disk. Two other limits still apply: Vercel's runtime has no Tesseract, so scans
and photos would fall back to manual entry, and work that continues after the HTTP
response (the background extraction) isn't guaranteed on a serverless function. Render
avoids both.

### Pinned dependencies and no telemetry

`backend/requirements.txt` pins exact versions. An unpinned install pulled a FastAPI build
whose `fastapi.telemetry` helper rejected its own call signature, so every request
returned `500` on Render while the same code was fine locally. Pinning alone didn't fix
it, so the app now builds `FastAPI` with
`telemetry={"tracing": False, "metrics": False, "logs": False}`. No telemetry goes out,
and the broken code path isn't reached.

### Tesseract without root

Render's native runtime gives you no root, so `apt-get install tesseract-ocr` isn't an
option. `scripts/install_tesseract.sh` asks apt which packages `tesseract-ocr` and
`tesseract-ocr-eng` actually resolve to on the build image (`apt-get -s install`), so it
works on both Ubuntu and Debian without hardcoded library names. It downloads those
packages and unpacks them into `backend/.tesseract`, inside the project on purpose: the
build and the runtime don't share a `$HOME` on Render, so a binary put there would be
invisible to the running app. The script writes `env.sh` with `PATH`,
`LD_LIBRARY_PATH`, `TESSERACT_CMD` and `TESSDATA_PREFIX`, and `scripts/start.sh` sources
it before starting uvicorn.

If vendoring fails the deploy still succeeds — `/api/health` reports
`ocr_configured: false`, scans fall back to manual entry, digital PDFs keep working.
Build output isn't reachable through the Render API, so every step is logged to
`backend/.tesseract/install.log`, and `scripts/start.sh` prints that log at boot if the
binary is missing. Packages are unpacked with `dpkg-deb` when it exists, and with
`scripts/unpack_deb.py` (stdlib `ar` + `tarfile`) otherwise.

## How I checked it works

### Automated

- **Backend:** `19 passed` with `python -m pytest -q` (OCR tests included, since
  Tesseract is installed locally).
- **Frontend:** `npm run lint` and `npm run build` both pass.
- **Shell scripts:** `bash -n` clean on `install_tesseract.sh`, `start.sh` and
  `unpack_deb.py`'s wrapper; `render.yaml` parses.

The tests cover health, upload, PDF text extraction, OCR, editing and persistence, review
status reset after a correction, missing fields, wrong totals, duplicate detection,
original-vs-later duplicate behaviour, document preview, unsupported and fake files, and
404s. Service tests cover ambiguous and clear dates, normalisation, validation semantics,
and the LLM path against a mocked HTTP provider.

### The six test invoices

I reset the local database and uploaded all six fixtures through the real HTTP API:
normal, scanned, missing number, wrong totals, duplicate, blurry/ambiguous. All returned
`201`, and I compared every extracted value against the fixture definitions.

| Fixture | What happened | Status |
| --- | --- | --- |
| Normal digital PDF | All fields and line items matched; PDF text source; every check passed. | Ready for Clerk Review |
| Scanned PNG | OCR source at 95.1% confidence; all values and maths matched. | Ready for Clerk Review |
| Missing invoice number | Number left empty, required-fields check failed, duplicate check skipped. | Needs Human Review |
| Incorrect totals | Printed total 1,350.00 vs calculated 1,200.00; the 150.00 gap was reported. | Needs Human Review |
| Duplicate | Matched invoice #1 by supplier + number, warning linked to #1. | Potential Duplicate |
| Blurry/ambiguous JPG | OCR read it at 93.8% confidence; both ambiguous dates withheld and flagged. | Needs Human Review |

Also checked: marking an invoice reviewed returns `reviewed`, saving a correction resets
it to `pending_review`, the preview endpoint returns a valid PDF, and all six records show
in the list. Expected-versus-actual notes are in
[`docs/VERIFICATION_LOG.md`](docs/VERIFICATION_LOG.md).

### The live deployment

- Uploaded the normal fixture to the deployed API and got `201` in about 0.4s; the
  background job finished and the invoice came back with
  `extraction_mode: "ai"`, `vendor_name: Northstar Office Supplies Ltd`,
  `invoice_number: NS-2026-1042`, `total_amount: 2784.00`, `currency: GBP`, two line
  items, no warnings, and `overall_status: "ready_for_clerk_review"`.
- Uploaded a scanned image and got the vendor and `543.60` total back from OCR at 95.0%
  confidence.
- Redeployed the API and confirmed the invoice was still there — that's the proof Neon
  Postgres is doing the storing, not the ephemeral disk.
- Checked CORS from the deployed origin (`access-control-allow-origin` matched), and
  confirmed the built JS bundle points at the Render API.
- Drove the deployed site in a headless Chrome session: opened the page, attached a
  fixture, clicked **Upload and Process**, watched `POST /api/invoices/upload` return
  `201`, and saw the review screen fill in with the extracted values, "No issues
  detected" and "Ready for Clerk Review", plus the invoice in the recent list. No console
  errors.

The test invoices created during these checks were deleted afterwards, so the live
database starts empty.

### What I did *not* test

- No real council invoices — everything is synthetic. Field-level accuracy on real
  documents is unknown.
- No WCAG audit, no load test, no penetration test, no malware scanning.
- The browser check covered the desktop layout only.
- No authentication or multi-user behaviour, because neither exists yet.
- The duplicate check can't see paid invoices outside this app.

## Assumptions and open questions

I didn't have access to council staff or their payment system, so I haven't invented
answers on their behalf. The full list is in
[`docs/QUESTIONS_AND_ASSUMPTIONS.md`](docs/QUESTIONS_AND_ASSUMPTIONS.md). The big ones:

- **Which system is the source of truth for payments?** The duplicate check only sees
  this app's database.
- **Is it acceptable to send supplier documents to a third-party LLM?** No privacy or
  data-processing review has been done. The local parser keeps everything on the server;
  the LLM path sends the document text to the provider.
- **Who can sign off, and what audit trail is required?** "Mark as Reviewed" is a
  data-quality acknowledgement, nothing more. There's no login, no roles, no history.
- **What are the duplicate and retention rules?** I compare normalised supplier + invoice
  number and keep records indefinitely.

Working assumptions I did make:

- UK council, mostly GBP. Currency codes are stored, no FX conversion.
- One invoice per file. Multi-page PDFs are fine; a scanned PDF with no text layer gets
  rendered and OCR'd.
- Never guess a missing or ambiguous value — `04/03/2026` stays empty and gets flagged.
- Keep values exactly as printed, even when the invoice's own maths is wrong. Reporting
  the mismatch is the validator's job, not silently "fixing" it.
- A 0.02 tolerance covers display rounding, and a line total may or may not include the
  line's tax, because both layouts exist in the wild.
- Duplicates are a warning, not a rejection. The later upload is flagged; when an older
  record is revalidated only earlier records are compared, so the original doesn't
  retroactively become a duplicate.
- A clerk must compare the values against the document. Good extraction is not approval.
- Demo mode is fine for development as long as it's labelled, because it parses the real
  document rather than making values up.

## What I'd do next

1. **Measure the AI properly.** Run it over redacted, representative invoices with a gold
   standard and report field-level accuracy, not vibes.
2. **Add auth, roles and an audit trail.** Who reviewed what, when, and what changed.
   Separate data entry from approval.
3. **Read-only integration with the payment/ERP system**, so duplicate checks can include
   paid invoices and purchase orders without this tool ever being able to pay.
4. **Harden the ops side:** managed Postgres/object storage, a real job queue with
   retries, virus scanning, backups, monitoring and a retention policy.
5. **Better document handling:** more input types, bundled invoices, deskew, stronger OCR
   preprocessing, per-field confidence.
6. **Privacy, accessibility and security review** before any real data is uploaded.
7. **Real end-to-end tests in CI**, instead of the ad-hoc browser script I used.

## Demo video

There isn't one. I'd rather leave this blank than link something broken. If I recorded
it, it would show: starting both services, uploading the normal PDF, then the
wrong-totals, missing-number, duplicate and blurry fixtures to show each warning, and
finally editing a field and marking the invoice reviewed.

Everything above can be reproduced from this repo without a video.

## Note on AI tools

I used an AI coding assistant while building this. It helped scaffold the FastAPI/React
app, suggest edge cases, write and run the tests, drive a browser to check the UI, and
draft documentation. I read the code it produced and kept the implementation small
instead of letting it add frameworks. No test result in here is invented: the statuses in
the tables came from actual runs, and the limitations are listed even where they make the
project look worse. The only AI in the product itself is the extraction step, and it only
runs when you configure a key.
