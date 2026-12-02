# MailFlow – Agentic AI Email Agent

> **Autonomous multi-account email monitoring, AI triage, policy-driven auto-replies, and human-in-the-loop approval governance.**

![Python](https://img.shields.io/badge/Python-3.14-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-8-646CFF?style=for-the-badge&logo=vite&logoColor=white)
![TailwindCSS](https://img.shields.io/badge/Tailwind_CSS-4-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-Agentic_Tools-1C3C3C?style=for-the-badge)
![Tests](https://img.shields.io/badge/Pytest-51_Passed-22C55E?style=for-the-badge)

---

## Project Overview

**MailFlow – Agentic AI Email Agent** is an enterprise-ready full-stack autonomous email management platform. It connects to multiple email providers, monitors inboxes on configurable schedules, sanitizes untrusted email payloads against prompt-injection and XSS, classifies incoming messages using a multi-step LangChain agent, drafts context-aware responses grounded in a local knowledge base, and enforces strict safety guardrails—automatically sending only permitted low-risk replies while routing sensitive, financial, legal, or high-risk emails to a **Human-in-the-Loop Approval Queue**.

---

## Key Features

- **Multi-Account Email Integration**: Connect Gmail (App Password or Google OAuth 2.0), Outlook / Microsoft 365 (OAuth 2.0), Yahoo Mail, Custom IMAP/SMTP (with SSRF & TLS enforcement), or a built-in Mock provider for offline testing.
- **Autonomous LangChain Agent Pipeline**: 13 specialized tools covering email fetching, thread inspection, cached classification (21 categories), intent detection, knowledge base retrieval, tone/length selection, draft generation, rule evaluation, and activity logging.
- **Policy-Driven Auto-Reply & Safety Engine**: Whole-word and contextual sensitive-keyword detection (preventing false positives such as `"agenda"` triggering `"nda"`), working-hours enforcement, rate limits, duplicate/loop prevention, and SHA-256 `approval_hash` verification before any send.
- **Human-in-the-Loop Governance**: Dedicated Pending Approvals queue with response preview, inline editing (which safely invalidates stale approvals), rejection, retry handling for failed deliveries, and global **Emergency Stop** / per-account Pause & Resume controls.
- **Interactive Analytics Dashboard**: 9 clickable KPI drill-down cards, Recharts category/priority/activity visualizations, and live agent execution status.
- **Dual-Theme Modern UI**: Dark Cyan cyber-glass theme and Light Huckleberry gradient theme with persistent theme preference, custom animated modal dialogs, and toast notifications.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 19, Vite 8, React Router, Tailwind CSS v4, Framer Motion, Recharts, Lucide Icons, Axios |
| **Backend** | Python 3.14, FastAPI, SQLAlchemy ORM, Pydantic v2, APScheduler, Cryptography (Fernet), PyJWT |
| **AI / Agentic** | LangChain, Google Gemini (`langchain-google-genai`), Ollama (local open-source LLM), Mock LLM provider |
| **Email & Auth** | `imaplib` / `smtplib` (TLS), Google OAuth 2.0, Microsoft OAuth 2.0, PBKDF2-HMAC-SHA256 |
| **Database** | SQLite (default local dev) / MySQL-compatible via SQLAlchemy `DATABASE_URL` |
| **Testing** | Pytest (51 automated backend tests), Vite production build verification |

---

## System Architecture

```mermaid
flowchart LR
    UI["React + Vite Frontend<br/>(Dark Cyan / Light Huckleberry)"] -->|JWT Bearer API| API["FastAPI Backend<br/>REST & Auth Routers"]
    API --> SEC["Security Layer<br/>PBKDF2 · Fernet · SSRF · Sanitizer"]
    API --> DB[("SQLAlchemy DB<br/>SQLite / MySQL")]
    SCHED["APScheduler<br/>Background Poller"] --> AGENT["LangChain Email Agent<br/>(13 Tools)"]
    AGENT --> LLM["LLM Factory<br/>Gemini / Ollama / Mock"]
    AGENT --> KB["Knowledge Base<br/>(JSON Policies & FAQs)"]
    AGENT --> SAFE["Safety Engine<br/>Rules · Whole-Word Guardrails · Hash"]
    SAFE -->|Low-Risk Permitted| PROV["Email Provider Adapters<br/>Gmail · Outlook · IMAP/SMTP · Mock"]
    SAFE -->|Requires Review| DB
```

---

## Agentic AI Email Processing Workflow

```mermaid
flowchart TD
    A["Incoming Email Synced"] --> B["Sanitize HTML & Frame Untrusted Content"]
    B --> C["Analyze & Classify<br/>(Category, Priority, Sentiment, Intent)"]
    C --> D["Check Reply History & Loop Prevention"]
    D --> E["Search Knowledge Base & Select Tone"]
    E --> F["Generate Draft Response via LLM"]
    F --> G["Evaluate Automation Rules & Safety Engine"]
```

---

## Automatic Reply & Human Approval Workflow

```mermaid
flowchart TD
    S["Safety Engine Evaluation"] --> C1{"High-Risk Category or<br/>Sensitive Keyword Match?"}
    C1 -->|Yes: Legal / Financial / Security / Offer| H["Route to Pending Approvals"]
    C1 -->|No| C2{"Automation Rule Permits<br/>Auto-Send?"}
    C2 -->|No| H
    C2 -->|Yes| C3{"Within Rate Limit &<br/>Working Hours?"}
    C3 -->|No| H
    C3 -->|Yes| AUTO["Auto-Send & Log Activity"]
    H --> REV{"Human Reviewer Action"}
    REV -->|Approve & Send| HASH["Verify SHA-256 approval_hash"]
    HASH --> SEND["Send via Provider & Record Result"]
    REV -->|Edit Draft| INV["Invalidate Old Approval Hash"]
    REV -->|Reject| REJ["Mark Draft Rejected"]
```

---

## Application Modules

| Module | Location | Responsibility |
| :--- | :--- | :--- |
| **API Routers** | `backend/app/api/` | Auth, Users, Accounts, Emails, Drafts/Approvals, Automation Rules, Agent Console, Dashboard, Failed Responses |
| **Core & Security** | `backend/app/core/` | Pydantic Settings, DB session/migrations, Fernet encryption, PBKDF2/JWT, SSRF checks, RFC email header validation |
| **Agent & Tools** | `backend/app/agent/` | LangChain orchestrator, LLM factory (`gemini` / `ollama` / `mock`), prompts, and 13 agent tools |
| **Services & Providers** | `backend/app/services/` | Safety Engine, APScheduler background runner, Knowledge Base service, OAuth service, IMAP/SMTP & Mock adapters |
| **Frontend Pages** | `frontend/src/pages/` | Dashboard, Email Accounts, Inbox, Emails Analyzed, Agent Console, Agent Config, Automation Rules, Drafts, Pending Approvals, Sent Emails, Failed Responses, Active Agents, Knowledge Base, Agent Activity, Settings, Login |
| **UI Components** | `frontend/src/components/` | Responsive `Layout`, animated `UIModals` & toasts, `AddAccountModal`, status `Badges`, `DetailPageControls` |

---

## Project Folder Structure

```text
Agentic Ai/
├── .gitignore
├── README.md
├── backend/
│   ├── .env.example
│   ├── requirements.txt
│   ├── data/
│   │   ├── knowledge_base.json
│   │   └── mock_emails.json
│   ├── app/
│   │   ├── main.py
│   │   ├── agent/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   └── services/
│   │       └── providers/
│   └── tests/
└── frontend/
    ├── index.html
    ├── package.json
    ├── package-lock.json
    ├── vite.config.js
    └── src/
        ├── api/
        ├── components/
        └── pages/
```

---

## Windows Installation Instructions

### Prerequisites
- **Python 3.11+** (tested with Python 3.14)
- **Node.js 20+** and **npm**
- **Git**

### 1. Clone the Repository
```powershell
git clone https://github.com/theakrampasha/Agentic-AI-Email-Agent.git
cd Agentic-AI-Email-Agent
```

### 2. Backend Setup
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

### 3. Frontend Setup
```powershell
cd ..\frontend
npm install
```

---

## Startup Commands

### Start Backend (FastAPI on port `8000`)
```powershell
cd backend
.\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### Start Frontend (Vite on port `5173`)
```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173` in your browser. In local development (`ENVIRONMENT=development`), you can register a new account or use the local development workspace options shown on the sign-in screen.

---

## Environment Variable Configuration

Copy `backend/.env.example` to `backend/.env` and configure values locally (never commit `.env`):

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `ENVIRONMENT` | Runtime mode (`development` or `production`) | `development` |
| `DATABASE_URL` | SQLAlchemy DB connection string | `sqlite:///./email_agent.db` |
| `LLM_PROVIDER` | AI backend (`mock`, `gemini`, or `ollama`) | `mock` |
| `GEMINI_API_KEY` | Google Gemini API key (when `LLM_PROVIDER=gemini`) | *(empty)* |
| `GEMINI_MODEL` | Gemini model identifier | `gemini-3.5-flash-lite` |
| `OLLAMA_BASE_URL` | Local Ollama server URL | `http://localhost:11434` |
| `OLLAMA_MODEL` | Local Ollama model name | `qwen2.5:3b` |
| `EMAIL_PROVIDER` | Default mode (`mock` or `gmail`) | `mock` |
| `GOOGLE_CLIENT_ID` | Google OAuth 2.0 Client ID | *(empty)* |
| `GOOGLE_CLIENT_SECRET` | Google OAuth 2.0 Client Secret | *(empty)* |
| `GOOGLE_REDIRECT_URI` | Google OAuth callback URL | `http://localhost:8000/api/auth/google/callback` |
| `MICROSOFT_CLIENT_ID` | Microsoft OAuth 2.0 Client ID (optional) | *(empty)* |
| `MICROSOFT_CLIENT_SECRET` | Microsoft OAuth 2.0 Client Secret (optional) | *(empty)* |
| `JWT_SECRET_KEY` | JWT signing secret (**required in production**) | *(auto-generated in dev)* |
| `CREDENTIAL_MASTER_KEY` | Fernet encryption key (**required in production**) | *(auto-generated in dev)* |
| `FRONTEND_URL` | Allowed CORS origin & OAuth redirect target | `http://localhost:5173` |

---

## Gmail Integration Setup

MailFlow supports two secure ways to connect Gmail from the **Email Accounts** page:

1. **Gmail App Password (Recommended for quick setup)**:
   - Enable 2-Step Verification on your Google Account.
   - Generate a 16-character Gmail **App Password** in Google Account Security settings.
   - In MailFlow, click **Add Email Account**, choose **Gmail (App Password)**, and enter your address and App Password. Credentials are encrypted with Fernet before storage.
2. **Google OAuth 2.0**:
   - Create OAuth 2.0 credentials in Google Cloud Console with the authorized redirect URI `http://localhost:8000/api/auth/google/callback`.
   - Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `backend/.env`.
   - Click **Connect with Google** in the Email Accounts modal.

---

## Security and Privacy Features

- **Encrypted Credentials at Rest**: App passwords and OAuth tokens are encrypted using Fernet (`CREDENTIAL_MASTER_KEY`), stored separately from the database, never returned in API responses, and never passed to LLMs.
- **Strict Production Fail-Closed Defaults**: In `ENVIRONMENT=production`, missing `JWT_SECRET_KEY` or `CREDENTIAL_MASTER_KEY` raises a startup/runtime error, and local development demo seeding is disabled.
- **Session & Tenant Isolation**: PBKDF2-HMAC-SHA256 (200,000 iterations) password hashing + JWT Bearer authentication with per-user and per-account query isolation.
- **Prompt Injection & XSS Defense**: Untrusted email HTML is sanitized with `bleach` and framed before LLM processing; post-generation safety checks block leaking secrets or unsafe commitments.
- **SSRF & Email Header Hardening**: Custom IMAP/SMTP hosts are validated against private/loopback IP ranges, TLS is enforced, and RFC email headers (`References`, `In-Reply-To`, `Subject`, etc.) are unfolded and validated against CRLF injection.
- **Approval Integrity**: Every approved draft is bound to a SHA-256 `approval_hash`; editing a draft invalidates prior approval until re-approved.

---

## Automated Testing & Build Validation

### Run Backend Test Suite (Mocked Providers — No Real Emails Sent)
```powershell
cd backend
.\venv\Scripts\pytest.exe -v
```

### Run Frontend Production Build
```powershell
cd frontend
npm run build
```

### Latest Verified Results
- **Backend Pytest Suite**: `51 passed, 0 failed` in `24.48s` (`tests/test_api.py`, `tests/test_auto_reply_policies.py`, `tests/test_automation_matrix.py`, `tests/test_dashboard_drilldown.py`, `tests/test_drafts_and_send.py`, `tests/test_email_headers_and_send.py`, `tests/test_enterprise_features.py`, `tests/test_tools.py`).
- **Frontend Production Build (`vite build`)**: Succeeded in `4.25s` (`dist/index.html`, CSS, and JS bundles generated cleanly).

---

## Future Enhancements

- Role-based team workspaces and multi-reviewer approval chains
- Vector-database RAG indexing for large company knowledge bases and PDF attachments
- Webhook and Slack/Microsoft Teams notifications for high-priority approvals
- Docker Compose deployment profile with PostgreSQL / MySQL and Redis

---

## Developer

**Akram Pasha**  
GitHub: [theakrampasha/Agentic-AI-Email-Agent](https://github.com/theakrampasha/Agentic-AI-Email-Agent)

---

## Project Status

**Active / Production-Ready Architecture** — All core backend services, safety guardrails, multi-provider adapters, UI workflows, and automated test suites are implemented and verified.
