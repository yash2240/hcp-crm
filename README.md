# AI-First CRM – HCP Log Interaction Module

An AI-first CRM module that lets pharmaceutical/life-science field representatives log their interactions with Healthcare Professionals (HCPs) through either a **structured form** or a **conversational chat interface**, powered by a LangGraph agent and Groq-hosted LLMs.

---

## 1. Overview

Field reps currently spend significant time manually filling out interaction logs after every HCP visit or call. This module solves that by offering two equally valid ways to capture the same interaction:

- **Structured Form** — traditional fields (HCP name, interaction type, date/time, attendees, sentiment, topics discussed, materials/samples shared, outcomes, follow-up actions).
- **Conversational Chat** — the rep simply describes the interaction in natural language, and a LangGraph-orchestrated agent extracts, structures, and logs the same data using an LLM, calling backend "tools" to persist and modify records.

Both paths write to the same underlying data model, so a rep can start in chat and finish in the form (or vice versa) without losing data.

---

## 2. Tech Stack

| Layer            | Technology                                              |
|-------------------|----------------------------------------------------------|
| Frontend          | React + Redux (state management)                        |
| Styling           | Custom CSS, Google Fonts **Inter**                       |
| Backend           | Python + FastAPI                                          |
| AI Agent Framework| LangGraph                                                  |
| LLMs              | Groq — `gemma2-9b-it` (primary), `llama-3.3-70b-versatile` (fallback/context) |
| Database          | PostgreSQL / MySQL                                         |

---

## 3. LangGraph Agent & Tools

### Role of the Agent
The LangGraph agent acts as the orchestration layer between the rep's natural-language input (chat) and the structured CRM data model. It interprets intent, decides which tool(s) to invoke, calls the Groq LLM for extraction/summarization/reasoning, and returns both a structured result (written to the DB) and a conversational confirmation back to the rep.

### Tools

1. **Log Interaction**
   Captures a new HCP interaction from either free-text chat or form submission. Uses the LLM to perform entity extraction (HCP name, date, attendees, sentiment) and summarization (key topics, outcomes) from unstructured chat text, then persists a structured record to the database.

2. **Edit Interaction**
   Allows modification of a previously logged interaction (e.g., "Change the sentiment of my meeting with Dr. Sharma to positive"). The agent identifies the target record, applies the requested field-level update, and confirms the change back to the user.

3. **Search Interaction History**
   Retrieves past interactions for a given HCP, date range, or topic, so reps can quickly recall prior context before a follow-up visit.

4. **Suggest Materials/Samples**
   Recommends relevant marketing materials or samples to share based on the HCP's specialty, past interactions, and topics discussed, using the LLM to reason over interaction history.

5. **Generate Follow-up Actions**
   Analyzes the logged interaction (via LLM summarization) and proposes concrete follow-up actions/reminders (e.g., "Send updated dosage study to Dr. Sharma by Friday"), which the rep can accept, edit, or discard.

---

## 4. Project Structure

```
├── frontend/               # React + Redux app
│   ├── src/
│   │   ├── components/     # Form panel, Chat panel, shared UI
│   │   ├── redux/          # Store, slices/reducers, actions
│   │   ├── App.jsx
│   │   ├── App.css
│   │   └── index.css
│   ├── package.json
│   └── vite.config.js
│
├── backend/                # FastAPI + LangGraph app
│   ├── app/
│   │   ├── main.py         # FastAPI entrypoint
│   │   ├── agent/          # LangGraph agent + tool definitions
│   │   ├── models/          # DB models (SQLAlchemy)
│   │   ├── routes/          # API routes (chat, form, interactions)
│   │   └── db.py            # DB session/connection
│   ├── requirements.txt
│   └── .env.example
│
└── README.md
```

*(Adjust the tree above if your actual folder names differ.)*

---

## 5. Setup & Running Locally

### Prerequisites
- Node.js (v18+) and npm
- Python 3.10+
- PostgreSQL or MySQL running locally (or a hosted instance)
- A Groq API key ([console.groq.com](https://console.groq.com))

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Fill in: GROQ_API_KEY, DATABASE_URL (optional; the app falls back to SQLite locally)

uvicorn main:api --reload --port 8000
```

If no Groq API key is configured, the LangGraph agent will still run using a lightweight rule-based fallback so the form/chat workflow can be exercised locally.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

App will be available at `http://localhost:5173`, with the backend running at `http://localhost:8000`.

### Environment Variables (`backend/.env`)

```
GROQ_API_KEY=your_groq_api_key_here
DATABASE_URL=postgresql://user:password@localhost:5432/hcp_crm
```

---

## 6. Demo Video

A 10–15 minute walkthrough covering the frontend (form + chat), all 5 LangGraph tools in action, a code structure explanation, and a summary of the task understanding is included separately as per submission requirements.

---

## 7. Notes

- Built with the assistance of AI coding tools (Gemini 2.5 Pro / ChatGPT-5) as permitted by the assignment.
- Font: **Google Inter**, loaded via `@import` in `App.css` and applied through CSS custom properties (`--sans`, `--heading`) in `index.css`.