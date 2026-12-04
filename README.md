# The Invoice That Almost Got Paid: Shivaram Gundoju

## The problem, in my words

A council accounts team receives invoices as digital PDFs, scanned PDFs and phone-style
images. Someone then retypes the key fields into the payment system. That work is slow,
repetitive and easy to get wrong: a decimal point can move, a due date can be mistyped,
or the same invoice can be entered twice.

The dangerous part is not bad OCR by itself. It is a tool that sounds confident when it
should not. The invoice with a missing number, the scan where `04/03` could mean April or
March, and the second copy of an already-entered invoice all need to stop and ask a
person to look.

I built InvoiceCheck as a review workspace, not an auto-approval tool. It:

- extracts invoice text from digital PDFs with PyMuPDF, and from scans/images with
  Tesseract OCR;
- asks an LLM for strict JSON when an API key is configured;
- falls back to a clearly labelled local parser when it is not;
- runs deterministic, `Decimal`-based checks against the extracted values;
- warns about likely duplicates in its own database;
- lets a clerk compare the original document, edit fields and record a human review;
- never approves, schedules or pays an invoice.

## Questions I asked (and the answers), and questions I'd still ask

I did not have access to council stakeholders or the council's payment system while
building this challenge. I have therefore not invented stakeholder answers. The full
list of questions, trade-offs and working assumptions is in
[`docs/QUESTIONS_AND_ASSUMPTIONS.md`](docs/QUESTIONS_AND_ASSUMPTIONS.md).

The most important unresolved questions are:

- **Which payment/ERP system is authoritative?** The current duplicate check only looks
  in InvoiceCheck's own SQLite database, so it cannot know that an invoice was already
  paid elsewhere.
- **Can supplier documents be sent to a third-party LLM?** No privacy or data-processing
  review has been done. The demo parser is local, but the real LLM path sends document
  text to the configured provider.
- **Who is allowed to sign off, and what audit trail is required?** "Mark as Reviewed"
  is only a data-quality acknowledgement in this MVP. There is no authentication,
  role management or immutable change history.
- **What are the council's duplicate and retention rules?** I use normalised supplier
  name plus invoice number, with a fuzzy supplier-name match, and retain records
  indefinitely in local storage.

Questions I would still ask cover accepted formats and volumes, currency/FX handling,
OCR quality and languages, existing supplier numbering conventions, purchase-order
matching, privacy and data residency, document retention, deletion requests, approval
responsibilities, accessibility and production hosting.

## Assumptions I made

- The council is UK-based and most invoices are in GBP. Currency codes are preserved
  but no exchange-rate conversion is attempted.
- One invoice is uploaded per file. Multi-page PDFs are supported; a scanned PDF with no
  usable text layer is rendered and OCR'd.
- Missing or ambiguous information must not be guessed. For example, `04/03/2026` is
  left blank and flagged because day/month order cannot be established.
- Extracted values should stay as printed, even when the invoice's arithmetic is wrong.
  Validation is responsible for reporting the mismatch, not silently correcting it.
- A 0.02 tolerance is reasonable for display rounding. A line total may either exclude
  or include the line's tax, because both layouts occur in practice.
- Duplicate detection is a warning for a person to investigate, not an automatic
  rejection. The later upload is flagged first. When an older record is revalidated,
  only earlier records are compared, so the original does not adopt the duplicate
  warning later.
- A clerk must compare the values with the source document. Successful extraction is
  not payment approval.
- Without an LLM key, local demo mode is acceptable for development as long as it is
  clearly labelled. It parses the actual uploaded document text; it does not insert
  fabricated values.
- The prototype is not production-ready for real supplier or personal data until
  authentication, encryption, retention, audit logging, malware scanning and a privacy
  review are added.

## What I built and how to run it

### Overview

InvoiceCheck is a single-page React workspace backed by a FastAPI API and SQLite.

A user can:

1. drag/drop or choose a PDF, JPG or PNG up to 10 MB;
2. see the original document next to the extracted fields;
3. review or edit supplier, financial and line-item values;
4. see explicit pass/review/fail/not-checked results rather than a misleading green
   "safe" badge;
5. mark the invoice as reviewed after checking it;
6. reopen recent invoices; a correction after sign-off reopens the invoice;
7. upload a duplicate and receive a warning with the matching invoice reference.

There is no payment, approval, scheduling, authentication or external integration
functionality.

### Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React 18, Vite 6, JavaScript/JSX, Tailwind CSS 3 |
| Backend | Python, FastAPI, Pydantic 2 |
| PDF text | PyMuPDF |
| OCR | Tesseract 5 through pytesseract and Pillow |
| Extraction | OpenAI-compatible chat-completions API, or labelled local parser |
| Persistence | SQLite through SQLAlchemy 2 |
| Tests | pytest and FastAPI TestClient |

No React Router is used because the app has one page. No charting, component library or
state-management framework was added.

### Architecture

```text
Browser (React + Vite)
  |
  |  fetch JSON / multipart
  v
FastAPI routes (/api)
  |
  +--> file extension, size and signature validation
  +--> SHA-256 hash, store the original document in the database
  +--> PyMuPDF text layer, or render pages and run Tesseract OCR
  +--> LLM JSON extraction (if configured)
  |      or clearly labelled local parser (demo/no key/labelled fallback)
  +--> Pydantic validation and normalisation
  +--> duplicate lookup in SQLite
  +--> deterministic Decimal validation
  +--> persist invoice, line items, checks and review status
  |
  v
SQLite (backend/invoices.db)
```

The route layer handles HTTP concerns and persistence. Document/OCR, AI extraction,
text helpers and validation live in separate services. The frontend sends all
corrections back to `PUT /api/invoices/{id}`; it never recalculates authoritative totals
locally. The server owns validation status and review status.

Duplicate detection checks, in order:

1. SHA-256 file hash; then
2. normalised supplier name (case, punctuation, `Ltd`/`Limited` and similar suffixes)
   plus normalised invoice number, with a 0.9 fuzzy supplier-name threshold.

It deliberately cannot detect duplicates in the council's payment system. This is shown
in the UI and documented as a limitation.

### Project structure

```text
invoice-verification-system/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── utils/
│   │   ├── App.jsx
│   │   ├── index.css
│   │   └── main.jsx
│   ├── .env.example
│   ├── package.json
│   └── vite.config.js
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── routes/
│   │   ├── services/
│   │   │   ├── pdf_extractor.py
│   │   │   ├── ocr_service.py
│   │   │   ├── ai_extractor.py
│   │   │   ├── document_processor.py
│   │   │   └── validation_service.py
│   │   ├── models/
│   │   ├── schemas/
│   │   └── database/
│   ├── tests/
│   │   ├── fixtures/
│   │   ├── create_fixtures.py
│   │   ├── test_api.py
│   │   └── test_services.py
│   ├── .env.example
│   └── requirements.txt
├── docs/
│   ├── QUESTIONS_AND_ASSUMPTIONS.md
│   └── VERIFICATION_LOG.md
├── .gitignore
└── README.md
```

### Installation

Prerequisites:

- Python 3.11 or newer (tested with 3.14.7);
- Node.js 18 or newer (tested with 26.12.1) and npm;
- Tesseract OCR 5.x for scanned documents/images. On Windows, the UB Mannheim
  installer is typical. If `tesseract` is not on `PATH`, set `TESSERACT_CMD` in
  `backend/.env`.

#### Backend setup

From the project root:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

On macOS/Linux, activate with `source .venv/bin/activate` and copy with
`cp .env.example .env`.

The schema is created automatically on startup. Locally that is SQLite
(`backend/invoices.db`). Uploaded documents are kept in the `documents` table, so no
separate file store or disk is needed. API docs are available at
<http://127.0.0.1:8000/docs> and health at <http://127.0.0.1:8000/api/health>.

If OCR is not installed, the app still accepts and stores a document and switches to
manual-entry mode; `ocr_configured` will be `false`. Digital PDFs continue to work.

#### Frontend setup

In a second terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open <http://127.0.0.1:5173>. The default API URL is `http://localhost:8000/api`.
The frontend origin must appear in the backend's `CORS_ORIGINS` setting.

To build the production bundle:

```powershell
npm run build
```

#### Environment variables

Backend (`backend/.env`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./invoices.db` | SQLAlchemy database URL. Relative SQLite paths resolve from `backend/`. |
| `UPLOAD_DIR` | `./uploads` | Only used for documents stored before they moved into the database; new uploads never touch the disk. |
| `MAX_UPLOAD_MB` | `10` | Maximum upload size in megabytes. |
| `CORS_ORIGINS` | local Vite origins | Comma-separated allowed frontend origins. |
| `TESSERACT_CMD` | auto-detected | Optional explicit path to `tesseract.exe`. |
| `OCR_ZOOM` | `2.0` | PDF page render scale before OCR. |
| `LLM_API_KEY` | empty | Enables real AI extraction when set. Never commit it. |
| `OPENAI_API_KEY` | empty | Accepted as an alternative key name. |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | OpenAI-compatible base URL. |
| `LLM_MODEL` | `gpt-4o-mini` | Model name sent to the provider. |
| `LLM_TIMEOUT_SECONDS` | `45` (local Ollama: `180`) | LLM request timeout. A timeout falls back to the local parser, so it must exceed the slowest expected local generation. |

Frontend (`frontend/.env`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000/api` | Backend API base, including `/api`. |

To try the real AI path, set `LLM_API_KEY`, `LLM_BASE_URL` and `LLM_MODEL` to an
OpenAI-compatible provider. Keep prompts and responses free of real council data until
a privacy review is complete. Without a key, the UI explicitly displays
"Demo mode. No LLM key is configured..." and the API reports
`extraction_mode: "demo_parser"`. The parser reads the actual document text; it is not
a mocked response.

#### Using a local Ollama model

Ollama exposes an OpenAI-compatible endpoint, so no application code change is needed.
Start Ollama and leave it running:

```powershell
ollama serve
```

In another terminal, pull the model if it is not already installed:

```powershell
ollama pull gemma:2b
```

Then set these values in `backend/.env` and restart the backend:

```dotenv
LLM_API_KEY=ollama
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_MODEL=gemma:2b
LLM_TIMEOUT_SECONDS=180
```

The key value is a placeholder because Ollama does not require authentication;
InvoiceCheck requires a non-empty key to enable AI extraction. Local models are slow
on CPU-only machines, so extraction runs in a background task rather than inside the
upload request: the upload returns at once, and the record stays in a `processing`
state until the model answers (or the timeout falls back to the local parser). Keep
the model small enough to answer within the timeout, otherwise every document waits
the full timeout before falling back. On this development machine (CPU-only),
`gemma:2b` took about 38 seconds cold and 23 seconds warm for the normal fixture, and
up to about 52-60 seconds for a denser supplier invoice. A 60-second timeout therefore
cut off some real invoices and fell back to the rules parser, so `180` is the
recommended setting for local models. When AI extraction fails or times out, the
record is stored with `extraction_mode: "local_fallback"` and the review screen shows
"AI extraction was unavailable, so a local rules-based fallback was used."
Model quality and response time vary by model and hardware, so compare every
extracted value with the original.

#### API endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/invoices/upload` | Validate and store one PDF/JPG/PNG. Returns `201` immediately with `extraction_mode: "processing"`; extraction and validation then run in the background. |
| `GET` | `/api/invoices?limit=25` | List recent invoices, newest first. |
| `GET` | `/api/invoices/{id}` | Retrieve one invoice with validation results. |
| `PUT` | `/api/invoices/{id}` | Persist clerk corrections and re-run validation; resets review status to pending. |
| `POST` | `/api/invoices/{id}/review` | Mark the record as reviewed; does not pay or approve it. |
| `GET` | `/api/invoices/{id}/document` | Inline original-document preview/download. |
| `GET` | `/api/health` | Service health, OCR availability and whether AI is configured. |

Common failures return useful messages: unsupported type `415`, too large `413`,
invalid file signature `400`, missing invoice `404`, and processing failure `500`.
Uploaded files are checked by extension, size and actual file signature, not just the
browser-supplied MIME type.

#### Regenerating the fixtures

The six synthetic invoices are committed under `backend/tests/fixtures/`. To regenerate
them from code:

```powershell
cd backend
.venv\Scripts\python.exe tests/create_fixtures.py
```

All supplier names, addresses and amounts are fictional and marked as synthetic on the
documents.

## Deployment

The app splits into a static frontend and a stateful API, so the two halves are hosted
separately.

### API on Render

The backend runs on Render's **free** instance type as a native Python web service
(no Docker). Because a free instance has an ephemeral filesystem and cannot attach a
persistent disk, nothing important is written to it: the data lives in a hosted
Postgres (Neon, free tier) and each uploaded document is stored in that same database
in the `documents` table. `render.yaml` at the repository root defines the service:

- API: <https://invoicecheck-api.onrender.com>
- Frontend: <https://invoicecheck-nine.vercel.app>

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/shivaramgundoju/invoicecheck)

1. In Render, choose **New + → Blueprint** and select this repository, or use the
   button above.
2. Render creates `invoicecheck-api` on the Python runtime (root directory `backend`)
   and runs
   `buildCommand: bash scripts/install_tesseract.sh && pip install -r requirements.txt`
   followed by `startCommand: bash scripts/start.sh`.
3. Fill in the secrets that `render.yaml` leaves unset:

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | Neon connection string, e.g. `postgresql://user:pass@ep-xxx.eu-central-1.aws.neon.tech/invoicecheck?sslmode=require` |
| `CORS_ORIGINS` | The deployed Vercel origin, e.g. `https://invoicecheck.vercel.app` |
| `LLM_API_KEY` | Key for the hosted provider |
| `LLM_BASE_URL` | Provider's OpenAI-compatible base URL |
| `LLM_MODEL` | Model name for that provider |

#### Hosted LLM for extraction

Any provider that speaks the OpenAI `/chat/completions` API works: set `LLM_BASE_URL`,
`LLM_MODEL` and `LLM_API_KEY` and nothing else changes. The deployment uses **Gemini**
through Google AI Studio's OpenAI-compatible endpoint, whose free tier needs no billing
details and supports `response_format: json_object`:

| Variable | Gemini value |
| --- | --- |
| `LLM_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai` |
| `LLM_MODEL` | `gemini-3.5-flash-lite` |
| `LLM_API_KEY` | A key from <https://aistudio.google.com/apikey> |

Only models on Google's free tier work without billing enabled; `gemini-3.5-flash-lite`
is one of them, while a retired id such as `gemini-2.5-flash` answers `404` for new
accounts. `GET {LLM_BASE_URL}/models` with the key lists what the project can actually
call. Since the 2026-03-23 Gemini terms, only paid services may serve API clients to end
users in the EEA/CH/UK, so the free tier is fine for internal or non-EEA use.

Other free tiers that work the same way: Groq (`https://api.groq.com/openai/v1`, model
`openai/gpt-oss-120b`), OpenRouter (`https://openrouter.ai/api/v1`) with a `:free` model,
and Cerebras (`https://api.cerebras.ai/v1`). Leave `LLM_API_KEY` empty and the app cleanly uses its
rules-based parser instead; a provider error (bad key, out of quota) falls back the same
way and the invoice carries an `extraction_warnings` entry explaining why.

`postgres://` and `postgresql://` URLs are rewritten to the installed `psycopg`
driver automatically, and tables are created on first startup, so an empty Neon
database is enough. Free instances sleep after 15 minutes without traffic and take
about a minute to wake, which is expected; background extraction still finishes
because the frontend polls while the service is awake.

#### Pinned dependencies and disabled telemetry

`backend/requirements.txt` pins exact versions. An unpinned install on Render pulled a
build whose `fastapi.telemetry` logging helper rejected its own call signature, so every
request returned `500` while the same code answered normally on a developer machine.
Pinning alone did not settle it, so the app now constructs `FastAPI` with
`telemetry={"tracing": False, "metrics": False, "logs": False}`: it emits no telemetry,
and switching the layer off removes the failing code path.

#### Tesseract without root

Render's native runtime does not grant root, so `apt-get install tesseract-ocr` is not
available. `scripts/install_tesseract.sh` asks apt which packages `tesseract-ocr` and
`tesseract-ocr-eng` resolve to on the build's distribution (`apt-get -s install`), so it
works on both Ubuntu and Debian without hard-coded library names, downloads those
packages, and unpacks them into `backend/.tesseract`. The path is inside the project on
purpose: the build and the runtime do not share a `$HOME` on Render, so a binary placed
there would be invisible to the running app. An `env.sh` with `PATH`,
`LD_LIBRARY_PATH`, `TESSERACT_CMD` and `TESSDATA_PREFIX` is written next to it, and
`scripts/start.sh` sources that before starting uvicorn.

If the vendoring step fails, the deploy still succeeds: `/api/health` then reports
`ocr_configured: false`, and scanned PDFs/images are saved but fall back to manual
entry, while PDFs with a text layer keep working normally. Because build output is not
retrievable through the Render API, every install step is written to
`backend/.tesseract/install.log`, and `scripts/start.sh` prints that log at boot
when the binary is missing. Packages are unpacked with `dpkg-deb` when present and with
`scripts/unpack_deb.py` (standard library, `ar` + `tarfile`) otherwise.

### Frontend on Vercel

Import the repository as a new Vercel project with **Root Directory = `frontend`**.
Vercel detects Vite, runs `npm run build` and serves `dist`. Set one environment
variable before the first deploy:

| Variable | Value |
| --- | --- |
| `VITE_API_BASE_URL` | `https://<your-service>.onrender.com/api` |

Vite inlines that value at build time, so changing the API URL requires a redeploy.

### Why the API is not on Vercel

Storage is no longer the reason — with Postgres and the `documents` table the API keeps
nothing on local disk. Two other limits still apply: the Vercel runtime image has no
Tesseract, so scanned invoices and image uploads would fall back to manual entry; and
work that continues after the HTTP response is not guaranteed on a serverless
function, which is exactly what the background extraction relies on. Keeping the API
on Render avoids both.

## How I checked it works

### Automated checks

The final local test run produced:

- **Backend:** `19 passed` with
  `backend\.venv\Scripts\python.exe -m pytest -q` (including OCR tests, because
  Tesseract is available).
- **Frontend:** `npm run lint` passed and `npm run build` completed successfully.
- **Browser workflow:** a Playwright-driven Chrome session opened the real app against
  the real backend, verified six recent invoices, opened a record, saw "Ready for Clerk
  Review", marked it reviewed, checked the mobile layout at 390 px, and reported no
  console or failed-response errors. This was a manual QA harness outside the committed
  dependencies, not a substitute for a proper end-to-end test suite.

The backend tests cover health, upload, PDF text extraction, OCR, editing and
persistence, review reset after correction, missing fields, bad totals, duplicate
detection, original-vs-later duplicate behaviour, document preview, unsupported/fake
files and 404s. Service tests cover ambiguous and clear dates, normalisation, validation
semantics and the LLM path with a mocked HTTP provider.

### Six-invoice verification

I reset the local database and uploads, then uploaded the six fixtures through the live
HTTP API in this order: normal, scanned, missing number, incorrect totals, duplicate,
blurry/ambiguous. All returned `201`. Actual extracted values were compared with the
fixture definitions and checked arithmetically.

| Fixture | Actual outcome | Overall status |
| --- | --- | --- |
| Normal digital PDF | Every field and line item matched; PDF text source; all checks passed. | Ready for Clerk Review |
| Scanned PNG | OCR source, 95.1% confidence; all values and calculations matched. | Ready for Clerk Review |
| Missing invoice number | Number correctly left empty; required-fields check failed; duplicate check not performed. | Needs Human Review |
| Incorrect totals | Printed total 1,350.00 vs calculated 1,200.00; 150.00 difference reported. | Needs Human Review |
| Duplicate | Matched invoice #1 by normalised supplier and number; warning linked to #1. | Potential Duplicate |
| Blurry/ambiguous JPG | OCR read the values at 93.8% confidence; both ambiguous dates were withheld and flagged; required date check failed. | Needs Human Review |

I also verified that marking the normal invoice reviewed returned `reviewed`, that saving
a correction reset it to `pending_review`, that the PDF preview endpoint returned a valid
PDF, and that all six records appeared in the list. Full expected-versus-actual notes,
including limitations, are in [`docs/VERIFICATION_LOG.md`](docs/VERIFICATION_LOG.md).

### What is not tested

- **No hosted LLM provider was tested** because no hosted API key was available. The AI
  request, response parsing and local fallback are covered by mocked tests. The live
  local Ollama path was checked separately: with `gemma:2b` the normal synthetic fixture
  was extracted in about 38 seconds cold and 23 seconds warm, and the incorrect-totals
  fixture in about 23 seconds; both returned `extraction_mode: "ai"`. On a second run
  `gemma:2b` missed the vendor name and two line items, so validation correctly moved
  the record to Needs Human Review. These are single local runs, not evidence of the
  quality or speed of other models, providers or real invoices.
- The Ollama path has not been run against all six fixtures or real council documents,
  and local-model accuracy can vary substantially.
- No formal WCAG audit, load test, penetration test or real-council-document test was
  performed.
- Deployment to Render and Vercel was not performed; only local services were tested.
- The application-level duplicate check cannot prove whether an invoice was already paid
  outside this app.

## How I used AI tools

I used an AI coding assistant during the build. It helped scaffold the FastAPI/React
application, propose parsing and validation edge cases, write and run tests, inspect the
UI with browser automation, and draft the documentation. I reviewed the code and kept
the implementation deliberately small rather than adding frameworks or generated
dashboard features. AI assistance was not used to invent test results: the values and
statuses in the verification log came from the actual local API run against the six
fixtures, and the live-LLM limitation is recorded explicitly.

The product also uses AI at runtime only when an LLM key is configured. The submitted
default remains the clearly labelled local parser. Live local Ollama requests were also
tested with synthetic invoices and the `gemma:2b` model; no real council data was sent
to any provider.

## What I'd do next with more time

1. **Validate the real LLM path** against redacted, representative council invoices,
   with a gold dataset and measured field-level accuracy. Add confidence reporting and a
   clear comparison between AI and fallback extraction.
2. **Add authentication, roles and an audit trail.** Record who reviewed what, when, and
   retain previous values on every correction. Separate data entry from approval.
3. **Integrate read-only with the payment/ERP system** so duplicate checks can include
   paid invoices and purchase orders without this prototype making payments.
4. **Harden production storage and operations.** Use managed Postgres/object storage,
   background processing, retries, virus scanning, backups, structured monitoring and a
   deletion/retention policy.
5. **Improve document handling.** Support more input types, multi-invoice bundles,
   rotation/deskew, better OCR preprocessing and per-field confidence.
6. **Run a privacy, accessibility and security review** before any real data is uploaded.
7. **Add proper end-to-end tests** for the browser workflow as part of CI.

## Demo: link to a 3–5 minute video

**No video link is included because no demo video was recorded for this submission.**
I did not want to add a broken or misleading link. A short walkthrough would show:

1. starting the backend and frontend;
2. uploading the normal PDF and comparing the extracted fields with the preview;
3. uploading the incorrect-totals and missing-number fixtures to show specific warnings;
4. uploading the duplicate fixture to show the linked duplicate warning;
5. uploading the blurry fixture to show withheld ambiguous dates;
6. editing a field, saving, and marking the invoice as reviewed.

The source, setup instructions and actual test evidence are all available in this
repository so the workflow can be exercised without a recording.
