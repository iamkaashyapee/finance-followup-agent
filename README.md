# AI Finance Credit Follow‑Up Email Agent

An **AI-powered finance collections assistant** that reads invoices from CSV, detects overdue payments, decides escalation stage, generates professional follow‑up emails (Gemini + LangChain-style prompts), and logs all actions to **SQLite** — all inside a clean **Streamlit dashboard**.

## Project Overview

Finance teams often spend time manually writing payment reminder emails. This app automates:
- **Overdue detection**
- **Escalation stage classification** (tone-aware)
- **AI email drafting** (or safe offline templates if no API key)
- **Dry‑run “Mock Send” logging** to a local SQLite audit trail

## Features

- **CSV ingestion** via `pandas`
- **Overdue detection** and **stage escalation** (1–5)
- **AI email generation** using **Gemini (`gemini-1.5-flash`)**
- **Prompt safety**: structured prompt + sanitization to reduce hallucinations
- **Real email sending** via **Gmail SMTP (STARTTLS)** with safe **TEST_MODE**
- **SQLite audit logs** for generated emails and delivery results (sent/failed + error)
- **Streamlit dashboard**
  - Metrics cards
  - Stage distribution chart
  - Email preview cards (per invoice)
  - Downloadable logs CSV

## Tech Stack

- Python
- Streamlit
- pandas
- SQLite
- Gemini API (`google-generativeai`)
- LangChain (prompt templating)

## Folder Structure

```
finance-followup-agent/
├── app.py
├── requirements.txt
├── .env.example
├── README.md
├── .gitignore
├── data/
│   └── invoices.csv
├── logs/
│   └── email_logs.db         # created automatically
├── agents/
│   ├── escalation_engine.py  # stage decisions
│   ├── email_generator.py    # Gemini + offline fallback
│   ├── trigger_logic.py      # CSV validation + overdue detection
│   ├── logger.py             # SQLite audit logging
│   ├── utils.py              # sanitization + helpers
│   └── templates.py          # human-readable labels
├── templates/
└── screenshots/
```

## Setup Instructions

### 1) Create a virtual environment (recommended)

```bash
python -m venv .venv
```

Activate:
- PowerShell:

```bash
.venv\Scripts\Activate.ps1
```

### 2) Install dependencies

```bash
pip install -r requirements.txt
```

### 3) Configure Gemini API key (optional but recommended)

Copy `.env.example` to `.env` and set:

- `GEMINI_API_KEY="..."`

If you **do not** set a key, the app still works using safe offline templates.

### 4) Configure Gmail SMTP (required for real sending)

This project uses **Gmail SMTP**:
- Server: `smtp.gmail.com`
- Port: `587`
- TLS: `STARTTLS`

#### Gmail App Password (recommended / required with 2FA)

For secure SMTP auth, use a **Gmail App Password** (not your normal password):
- Enable **2‑Step Verification** on your Google account
- Create an **App Password** for “Mail”
- Put it into `.env` as `EMAIL_PASSWORD`

In your `.env`:

- `EMAIL_ADDRESS="your@gmail.com"`
- `EMAIL_PASSWORD="your_app_password"`

#### Safe TEST_MODE (prevents accidental spam)

Keep this enabled while developing:
- `TEST_MODE="1"`
- `ALLOWED_TEST_EMAILS="your-test@gmail.com,another-test@gmail.com"`

When `TEST_MODE="1"`, the app **will only send** to addresses in `ALLOWED_TEST_EMAILS`.

### 4) Run the app

```bash
streamlit run app.py
```

## How It Works (Architecture Flow)

```text
CSV (pandas)
   |
   v
Validation + Sanitization (agents/trigger_logic.py)
   |
   v
Overdue days + Escalation stage (agents/escalation_engine.py)
   |
   +--> Stage 5 => Legal Review bucket (no email)
   |
   v
Email generation (agents/email_generator.py)
   |
   +--> Gemini (if GEMINI_API_KEY set)
   +--> Offline deterministic template (if no key or OFFLINE_MODE=1)
   |
   v
Real send (Gmail SMTP) + Audit logs (agents/email_sender.py + agents/logger.py -> SQLite)
   |
   v
Streamlit dashboard (app.py)
```

## Escalation Stages

- **Stage 1 (1–7 days)**: Warm & Friendly
- **Stage 2 (8–14 days)**: Polite but Firm
- **Stage 3 (15–21 days)**: Formal & Serious
- **Stage 4 (22–30 days)**: Stern & Urgent
- **Stage 5 (30+ days)**: Flag for Legal Review (**no email generated**)

## Security Mitigations

- **No hardcoded secrets**: API key loaded from `.env` (never committed)
- **Credentials never exposed**: SMTP auth reads from `.env` only; nothing is printed to logs/UI
- **Safe testing mode**: `TEST_MODE=1` restricts recipients to `ALLOWED_TEST_EMAILS`
- **Timeout handling**: SMTP connections use a timeout to avoid UI hangs
- **Input sanitization**: user/CSV text is trimmed and normalized to reduce prompt injection surface
- **Strict date parsing**: `YYYY-MM-DD` format enforced
- **Structured prompts**: model output constrained to `Subject:` + `Body:` format
- **Validation handling**: invalid rows are surfaced in UI instead of silently failing

## Future Improvements

- Role-based access for finance users
- Approval workflow for high-risk or high-value invoices before sending
- Payment link generation from a secure billing system (never from LLM)
- Richer analytics (aging buckets, client-level risk scoring)
- Export logs to PDF / scheduled reports

