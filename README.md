# The Invoice That Almost Got Paid: Shivaram Gundoju

## The problem, in my words

A council accounts team gets invoices as clean PDFs, scanned PDFs and photos taken on a
phone. Someone then reads each one and types the important bits into a payment system.
That job is slow, repetitive and easy to get wrong. A decimal point moves, a due date is
mistyped, or the same invoice gets entered twice.

The part that worries me isn't OCR making a mistake. It's a tool that sounds certain when
it isn't. Three cases should always stop and ask a human:

- an invoice with no invoice number on it;
- a date like `04/03` that could be the 4th of March or the 3rd of April;
- a second copy of an invoice that was already entered.

So I built InvoiceCheck as a review workspace, not an auto-approver. When the app isn't
sure about a value, it leaves the field blank and flags it instead of guessing. A person
still has to look at the original document and mark the invoice as reviewed. Nothing here
ever approves, schedules or pays an invoice.

## Questions I asked (and the answers), and questions I'd still ask

I had no access to council stakeholders or their payment system while building this, so I
haven't made up answers on their behalf. The full list of questions, trade-offs and
working assumptions is in [`docs/QUESTIONS_AND_ASSUMPTIONS.md`](docs/QUESTIONS_AND_ASSUMPTIONS.md).

**The four questions that matter most:**

- **Which payment or ERP system is the source of truth?** The duplicate check only looks
  inside InvoiceCheck's own database, so it cannot know an invoice was already paid
  elsewhere. I say so in the UI rather than implying a check happened.
- **Can supplier documents be sent to a third-party LLM?** No privacy or data-processing
  review has been done. The local parser keeps the text on the server; the LLM path sends
  document text to whichever provider is configured.
- **Who is allowed to sign off, and what audit trail is needed?** "Mark as Reviewed" is
  only a data-quality acknowledgement in this MVP. There's no login, no roles and no
  change history.
- **What are the council's duplicate and retention rules?** I match normalised supplier
  name plus invoice number, and keep records indefinitely.

**Questions I'd still want answered:** which file formats and volumes to expect, how
currency and FX are handled, what OCR quality and languages are realistic, how suppliers
number their invoices, whether purchase orders must be matched, data residency and
retention rules, what deletion requests look like, who owns approval, accessibility
requirements, and where this would be hosted in production.

## Assumptions I made

- The council is UK-based and most invoices are in GBP. I keep the currency code as
  printed and never convert.
- One invoice per file. Multi-page PDFs are fine; a scanned PDF with no text layer gets
  rendered and OCR'd.
- Missing or ambiguous information must not be guessed. `04/03/2026` stays empty and gets
  flagged, because day/month order can't be established.
- Values stay exactly as printed, even when the invoice's own maths is wrong. Reporting
  the mismatch is the validator's job; silently correcting it would hide the bug from
  whoever pays it.
- A 0.02 tolerance covers display rounding. A line total may either include or exclude
  that line's tax, because both layouts show up in practice.
- Duplicates are a warning for a person to investigate, not an automatic rejection. The
  later upload gets flagged. When an older record is revalidated, only earlier records
  are compared, so the original doesn't suddenly become its own duplicate.
- A clerk must compare the values with the source document. Good extraction is not
  approval.
- Without an LLM key, labelled demo mode is acceptable for development, because the
  parser reads the real uploaded text rather than inventing values.
- This is not production-ready for real supplier or personal data until authentication,
  encryption, retention, audit logging, malware scanning and a privacy review exist.

## What I built and how to run it

### What it is

InvoiceCheck is a single-page React app talking to a FastAPI backend. You can:

1. drag in or choose a PDF, JPG or PNG up to 10 MB;
2. see the original document next to the extracted fields;
3. edit any supplier, money or line-item value and save;
4. read explicit pass / review / fail results instead of one misleading green badge;
5. mark the invoice reviewed once you've checked it (editing later reopens it);
6. reopen recent invoices, or upload a duplicate and see which earlier invoice it matches.

There is no payment, approval, scheduling, authentication or external integration.

**Live app:** <https://invoicecheck-nine.vercel.app>
**API health:** <https://invoicecheck-api.onrender.com/api/health>

### Stack

| Layer | What I used |
| --- | --- |
| Frontend | React 18, Vite, JSX, Tailwind CSS 3 |
| Backend | Python, FastAPI, Pydantic 2 |
| PDF text | PyMuPDF |
| OCR | Tesseract 5 via pytesseract and Pillow |
| Extraction | Any OpenAI-compatible chat API (Gemini in the live deployment) |
| Database | SQLAlchemy 2 — SQLite locally, Postgres when deployed |
| Tests | pytest and FastAPI TestClient |

No React Router (one page), no chart library, no component library, no state-management
framework. None of it earned its place.

### How a request flows

```
Browser (React)
   |  fetch JSON / multipart
   v
FastAPI (/api)
   |
   +-- check file extension, size and signature
   +-- hash the file, store it in the database
   +-- get text: PDF text layer, or render pages and run Tesseract
   +-- extract fields: LLM JSON, or the labelled local parser
   +-- normalise and validate with Pydantic and Decimal
   +-- look for duplicates
   +-- save invoice, line items, checks and review status
   |
   v
Postgres (Neon) — or SQLite on your laptop
```

`routes/` handles HTTP and saving. `services/` holds the real work: PDF text, OCR, AI
extraction, text helpers, validation. The browser never computes authoritative totals; it
sends corrections to `PUT /api/invoices/{id}` and the server decides the status.

Duplicate detection runs in this order:

1. SHA-256 hash of the file, to catch the same file uploaded twice;
2. normalised supplier name (case, punctuation, `Ltd` / `Limited`, 0.9 fuzzy match) plus
   the normalised invoice number.

### Project layout

```
invoicecheck/
├── frontend/
│   └── src/
│       ├── components/     # upload, preview, extraction form, results, recent list
│       ├── pages/
│       ├── services/api.js
│       └── utils/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── routes/
│   │   ├── services/       # pdf_extractor, ocr_service, ai_extractor,
│   │   │                   # document_processor, validation_service
│   │   ├── models/
│   │   ├── schemas/
│   │   └── database/
│   ├── scripts/            # install_tesseract.sh, start.sh, unpack_deb.py
│   ├── tests/              # fixtures + API and service tests
│   └── requirements.txt
├── docs/
│   ├── QUESTIONS_AND_ASSUMPTIONS.md
│   └── VERIFICATION_LOG.md
├── render.yaml
├── vercel.json
└── README.md
```

### Running it locally

You need Python 3.11+ (I used 3.14 locally, 3.12 on Render), Node 18+ with npm, and
Tesseract 5.x if you want OCR on scans and photos (the UB Mannheim installer on Windows;
set `TESSERACT_CMD` in `backend/.env` if it isn't on `PATH`).

Backend, from the project root:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

On macOS or Linux, activate with `source .venv/bin/activate` and copy with
`cp .env.example .env`.

Tables are created on startup. Locally that's `backend/invoices.db`. Uploaded documents
live in a `documents` table, not on disk, which is what lets the free hosting work. API
docs are at <http://127.0.0.1:8000/docs>, health at <http://127.0.0.1:8000/api/health>.

If Tesseract is missing the app still runs: digital PDFs extract normally, scans are
stored but fall back to manual entry, and `/api/health` reports `ocr_configured: false`.

Frontend, in a second terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open <http://127.0.0.1:5173>. The default API URL is `http://localhost:8000/api`, and the
frontend origin must appear in the backend's `CORS_ORIGINS`. Production build with
`npm run build`.

### Configuration

Backend (`backend/.env`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./invoices.db` | SQLAlchemy URL. Relative SQLite paths resolve from `backend/`. |
| `UPLOAD_DIR` | `./uploads` | Only for documents saved before they moved into the database. New uploads never touch disk. |
| `MAX_UPLOAD_MB` | `10` | Upload size limit. |
| `CORS_ORIGINS` | local Vite origins | Comma-separated allowed origins. |
| `TESSERACT_CMD` | auto-detected | Explicit path to `tesseract.exe`. |
| `OCR_ZOOM` | `2.0` | PDF page scale before OCR. |
| `LLM_API_KEY` | empty | Turns on real AI extraction. Never commit it. |
| `OPENAI_API_KEY` | empty | Also accepted as a key name. |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | OpenAI-compatible base URL. |
| `LLM_MODEL` | `gpt-4o-mini` | Model name for that provider. |
| `LLM_TIMEOUT_SECONDS` | `45` | LLM timeout. If it expires, extraction falls back to the local parser. |

Frontend (`frontend/.env`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000/api` | Backend base URL, including `/api`. |

Vite inlines that value at build time, so changing the API URL means rebuilding.

With no key the UI shows "Demo mode. No LLM key is configured…" and the API returns
`extraction_mode: "demo_parser"`. That parser reads the real document text; it just
follows rules instead of asking a model.

### Running it against a local model (optional)

Ollama speaks the same API, so no code changes:

```powershell
ollama serve
ollama pull gemma:2b
```

```dotenv
LLM_API_KEY=ollama
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_MODEL=gemma:2b
LLM_TIMEOUT_SECONDS=180
```

The key is a placeholder — Ollama ignores it, but the app needs a non-empty value to
switch AI on.

Local models are slow on CPU, which is why extraction runs as a background task instead
of inside the upload request. The upload returns immediately, the record sits in
`processing`, and the page polls until it's done. On this machine (CPU only) `gemma:2b`
took about 38 seconds cold and 23 seconds warm on the normal fixture, and 50–60 seconds
on a denser invoice, so a 60-second timeout cut off real work and 180 is the setting I'd
recommend. If the model fails or times out you get `extraction_mode: "local_fallback"`
and a note on the review screen telling you to check every field.

### API

| Method | Path | What it does |
| --- | --- | --- |
| `POST` | `/api/invoices/upload` | Validate and store one file. Returns `201` at once with `extraction_mode: "processing"`; extraction continues in the background. |
| `GET` | `/api/invoices?limit=25` | Recent invoices, newest first. |
| `GET` | `/api/invoices/{id}` | One invoice with validation results. |
| `PUT` | `/api/invoices/{id}` | Save corrections, re-run validation, reset review status. |
| `POST` | `/api/invoices/{id}/review` | Mark reviewed. Not an approval. |
| `GET` | `/api/invoices/{id}/document` | The original document, inline. |
| `GET` | `/api/health` | Health, OCR availability, whether AI is configured. |

Failures are specific rather than generic: `415` unsupported type, `413` too large, `400`
bad file signature, `404` missing invoice, `500` processing failure. Uploads are checked
by extension, size *and* real file signature, not just the MIME type the browser claims.

To regenerate the six fixtures: `cd backend && .venv\Scripts\python.exe tests/create_fixtures.py`.
Every supplier, address and amount is fictional and marked as synthetic on the document.

### Where it's deployed

The frontend is static and the API holds state, so they're hosted separately.

- **Frontend** — Vercel: <https://invoicecheck-nine.vercel.app>
- **API** — Render free instance: <https://invoicecheck-api.onrender.com>
- **Database** — Neon Postgres (free tier)

A free Render instance has an ephemeral filesystem and can't attach a disk, so nothing
important is written to it. Data lives in Neon, and each document is stored as a blob in
the `documents` table there. That's one free service instead of two, and nothing to lose
on the next deploy.

`render.yaml` defines the API as a native Python service (no Docker), root directory
`backend`, with
`buildCommand: bash scripts/install_tesseract.sh && pip install -r requirements.txt`
and `startCommand: bash scripts/start.sh`. Secrets left blank there:

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | Neon connection string, e.g. `postgresql://user:pass@ep-xxx.eu-central-1.aws.neon.tech/neondb?sslmode=require` |
| `CORS_ORIGINS` | The deployed frontend origin |
| `LLM_API_KEY` | Your provider's key |
| `LLM_BASE_URL` | Provider's OpenAI-compatible base URL |
| `LLM_MODEL` | Model name |

`postgres://` and `postgresql://` URLs are rewritten to the installed `psycopg` driver
automatically and tables are created on first startup, so an empty Neon database is
enough. Free instances sleep after about 15 minutes without traffic and take roughly a
minute to wake.

**The LLM.** The live deployment uses Gemini through Google AI Studio's
OpenAI-compatible endpoint, because its free tier doesn't need billing details:

| Variable | Value |
| --- | --- |
| `LLM_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai` |
| `LLM_MODEL` | `gemini-3.5-flash-lite` |
| `LLM_API_KEY` | A key from <https://aistudio.google.com/apikey> |

Two things bit me and are worth knowing. Only free-tier models work without billing, and
a retired id like `gemini-2.5-flash` answers `404` for new accounts — check
`GET {LLM_BASE_URL}/models` with your key instead of trusting a model name from a blog
post. And since the March 2026 Gemini terms, only paid services may serve API clients to
end users in the EEA/CH/UK, so the free tier is fine for internal or non-EEA use.

Any OpenAI-compatible provider works by swapping those three variables. Other free tiers
I checked: Groq (`https://api.groq.com/openai/v1`, `openai/gpt-oss-120b`), OpenRouter
(`https://openrouter.ai/api/v1`, a `:free` model) and Cerebras (`https://api.cerebras.ai/v1`).
If the key is missing or the provider errors, the app falls back to the local parser and
adds an `extraction_warnings` note saying why.

**Vercel.** The project is connected to GitHub, so a push to `master` deploys the site.
The repo root isn't the frontend, so `vercel.json` points the build at it:

```json
{
  "installCommand": "cd frontend && npm install",
  "buildCommand": "cd frontend && npm run build",
  "outputDirectory": "frontend/dist"
}
```

The only environment variable is `VITE_API_BASE_URL=https://invoicecheck-api.onrender.com/api`,
set for Production before the deploy you care about.

**Why the API isn't on Vercel.** Storage isn't the reason any more, since Postgres plus
the `documents` table keeps nothing on local disk. Two other limits still bite: Vercel's
runtime has no Tesseract, so scans and photos would drop to manual entry, and work that
continues after the HTTP response — the background extraction — isn't guaranteed on a
serverless function.

**Two deployment details worth recording.** `requirements.txt` pins exact versions: an
unpinned install pulled a FastAPI build whose `fastapi.telemetry` helper rejected its own
call signature, so every request returned `500` on Render while the same code ran fine
locally. Pinning alone didn't settle it, so the app now constructs `FastAPI` with
`telemetry={"tracing": False, "metrics": False, "logs": False}`. And because Render gives
no root, `scripts/install_tesseract.sh` asks apt which packages `tesseract-ocr` and
`tesseract-ocr-eng` resolve to on the build image, downloads them and unpacks them into
`backend/.tesseract` inside the project — build and runtime don't share a `$HOME` there,
so anywhere else would be invisible to the running app. If that step fails the deploy
still succeeds, `/api/health` reports `ocr_configured: false`, and the installer log is
printed at boot.

## How I checked it works

### Automated

- **Backend:** `19 passed` with `python -m pytest -q`, OCR tests included since Tesseract
  is installed locally.
- **Frontend:** `npm run lint` and `npm run build` both pass.
- **Scripts and config:** `bash -n` clean on the shell scripts, `render.yaml` parses,
  `unpack_deb.py` tested against a synthetic `.deb`.

The tests cover health, upload, PDF text extraction, OCR, editing and persistence, review
reset after a correction, missing fields, bad totals, duplicate detection,
original-versus-later duplicate behaviour, document preview, unsupported and fake files,
and 404s. Service tests cover ambiguous and clear dates, normalisation, validation
semantics, and the LLM path against a mocked HTTP provider.

### The six fixtures

I reset the database and uploads, then uploaded all six through the real HTTP API: normal,
scanned, missing number, incorrect totals, duplicate, blurry/ambiguous. All returned
`201`, and I compared every extracted value with the fixture definition.

| Fixture | What happened | Status |
| --- | --- | --- |
| Normal digital PDF | Every field and line item matched; PDF text source; all checks passed. | Ready for Clerk Review |
| Scanned PNG | OCR source at 95.1% confidence; values and arithmetic matched. | Ready for Clerk Review |
| Missing invoice number | Number left empty, required-fields check failed, duplicate check skipped. | Needs Human Review |
| Incorrect totals | Printed 1,350.00 against calculated 1,200.00; the 150.00 gap was reported. | Needs Human Review |
| Duplicate | Matched invoice #1 by supplier and number; warning linked to #1. | Potential Duplicate |
| Blurry/ambiguous JPG | OCR read it at 93.8% confidence; both ambiguous dates withheld and flagged. | Needs Human Review |

Marking the normal invoice reviewed returned `reviewed`; saving a correction reset it to
`pending_review`; the preview endpoint returned a valid PDF; all six records appeared in
the list. Expected-versus-actual notes are in
[`docs/VERIFICATION_LOG.md`](docs/VERIFICATION_LOG.md).

### On the live deployment

- Uploaded the normal fixture to the deployed API: `201` in about 0.4s, and seconds later
  the invoice came back with `extraction_mode: "ai"`, vendor
  `Northstar Office Supplies Ltd`, number `NS-2026-1042`, total `2784.00`, currency `GBP`,
  two line items, no warnings, and `overall_status: "ready_for_clerk_review"`.
- Uploaded a scanned image and got the vendor and `543.60` total back from OCR at 95.0%
  confidence.
- Redeployed the API and confirmed the invoice was still there. That's the proof Neon is
  doing the storing rather than an ephemeral disk.
- Checked CORS from the deployed origin and confirmed the built JS bundle points at the
  Render API.
- Drove the deployed site in a headless Chrome session: opened the page, attached a
  fixture, clicked **Upload and Process**, watched `POST /api/invoices/upload` return
  `201`, and saw the review screen fill in with the extracted values, "No issues
  detected" and "Ready for Clerk Review", with the invoice in the recent list. No console
  errors.

The test invoices from those runs were deleted afterwards, so the live database starts
empty.

### What I did not test

- No real council invoices. Everything is synthetic, so field-level accuracy on real
  documents is unknown.
- No WCAG audit, load test, penetration test or malware scanning.
- The browser run covered the desktop layout only.
- No authentication or multi-user behaviour, because neither exists yet.
- The duplicate check can't see invoices paid outside this app.

## How I used AI tools

I used an AI coding assistant throughout. It helped scaffold the FastAPI/React app,
suggest parsing and validation edge cases, write and run tests, drive a browser to inspect
the UI, and draft documentation. I reviewed what it produced and kept the implementation
small rather than letting it add frameworks or generated dashboard features. It did not
invent test results: the numbers in the tables above come from actual runs, and the
limitations are listed even where they make the project look weaker.

The product itself only uses AI when you configure a key. Everything else — OCR,
validation, duplicate matching — is deterministic. No real council data was sent to any
provider during testing; only the synthetic fixtures.

## What I'd do next with more time

1. **Measure the AI properly** on redacted, representative invoices with a gold standard,
   reporting field-level accuracy rather than impressions.
2. **Add authentication, roles and an audit trail** — who reviewed what, when, and the
   previous value of every correction, with data entry separated from approval.
3. **Read-only integration with the payment/ERP system**, so duplicate checks can include
   paid invoices and purchase orders without this tool being able to pay anything.
4. **Harden operations:** managed storage, a real job queue with retries, virus scanning,
   backups, structured monitoring, and a retention/deletion policy.
5. **Improve document handling:** more input types, invoice bundles, deskew, stronger OCR
   preprocessing, per-field confidence.
6. **Run privacy, accessibility and security reviews** before any real data is uploaded.
7. **Add proper end-to-end tests** for the browser flow in CI, replacing the ad-hoc script
   I used.

## Demo: <link to a 3–5 minute video>

**No video link is included, because I didn't record one.** I'd rather leave this blank
than add a link that doesn't work.

The walkthrough I'd record: start both services, upload the normal PDF and compare the
extracted fields with the preview, then upload the wrong-totals, missing-number, duplicate
and blurry fixtures to show each warning in turn, and finish by editing a field and
marking the invoice reviewed.

Until then, the live app, the fixtures and the commands above let you reproduce the whole
workflow in a few minutes.
