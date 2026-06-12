# RAGacadamia - Local RAG-based EdTech Learning App

RAGacadamia is a fully local, privacy-first educational tool that transforms your study PDFs into interactive learning hubs. Powered by a local FastAPI backend and a custom Streamlit frontend, it integrates with **Ollama** (`llama3` & `nomic-embed-text`) to provide RAG-based chat, automated quiz generation, grading, analytics dashboards, personalized roadmap recommendations, and study notebook syncing.

---

## Features

- **Core RAG Chat**: Upload a study PDF, segment and embed text chunks, and query it. Every response includes clickable citation page ranges.
- **Dynamic Quiz Generation**: Automatically creates MCQs and short-answer questions from random PDF chunks. Avoids duplicate questions by hashing, and records all scores.
- **AI-Based Auto-Grading**: Grades multiple-choice questions instantly and uses the LLM to grade short answers (returning scores `0.0`–`1.0` and feedback comments).
- **Progress Tracking & Analytics**: Interactive Plotly line charts plotting accuracy over time, topic mastery bar charts, weak subject diagnosis, and practice time tracking.
- **Personalized Roadmap**: Aggregates topic competencies and asks the LLM to create a priority-ordered study sequence with estimated durations and tips.
- **Study Notebook**: Auto-extracts core topics and summaries from uploaded PDFs. Allows you to write and save personal notes side-by-side with AI tips.

---

## Technical Stack

- **Backend**: Python (FastAPI)
- **Relational DB**: SQLite
- **Vector DB**: ChromaDB (persistent local instance)
- **Local LLM & Embeddings**: Ollama (`llama3` and `nomic-embed-text`)
- **Frontend**: Streamlit (styled with custom CSS/Glassmorphism theme)
- **Charting**: Plotly

---

## Directory Structure

```text
/backend/
  ├── services/
  │   ├── quiz_service.py       # Quiz questions generation & grading
  │   ├── roadmap_service.py    # Analytics compilation & study agenda generator
  │   └── notebook_service.py   # Chapter summary generator & note manager
  ├── config.py                 # File directories & model configurations
  ├── database.py               # SQLite tables & SQLAlchemy schemas
  ├── main.py                   # FastAPI app entry point & routes
  ├── pdf_parser.py             # PDF character-to-page reader & chunker
  ├── vector_store.py           # ChromaDB database & embeddings generator
  └── ollama_client.py          # HTTP wrapper for Ollama generation & embed APIs
/frontend/
  ├── api_client.py             # HTTP API connector to FastAPI
  ├── app.py                    # Streamlit tabs & user interface components
  └── styles.py                 # Premium CSS overrides for glassmorphism styling
/data/                          # Uploaded PDF document storage
/db/                            # SQLite and ChromaDB database directories
requirements.txt                # Exact packages required
verify_services.py              # Environment connectivity tests
run.py                          # Launcher running both servers concurrently
```

---

## Setup Instructions

### 1. Configure local Ollama
1. Download and install [Ollama](https://ollama.com/) for Windows.
2. Ensure Ollama is running in your taskbar.
3. Open a terminal/PowerShell and download the LLM and Embedding models:
   ```bash
   ollama pull llama3
   ollama pull nomic-embed-text
   ```

### 2. Prepare Python Environment
1. Ensure you have Python 3.12+ installed.
2. Create and activate a virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\activate
   ```
3. Install the dependencies:
   ```bash
   pip install -r requirements.txt
   ```

### 3. Verify services
Before running the application, run the verification script to verify that database tables create properly and Ollama is online with the required models:
```bash
python verify_services.py
```

### 4. Run the Application
Start the backend and frontend services concurrently by running:
```bash
python run.py
```
- **FastAPI Documentation**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Streamlit Web Application**: [http://127.0.0.1:8501](http://127.0.0.1:8501)

---

## Troubleshooting

- **Ollama Disconnected**: If the badge in the sidebar displays **Disconnected**, make sure Ollama is launched and running. Verify by opening `http://localhost:11434` in your browser.
- **Port Conflicts**: If port `8000` or `8501` is already in use on your machine, you can change the ports in `run.py`.
- **Empty PDF / Scanner PDF**: If a PDF doesn't return notes or quizzes, it might contain only image scans. Try using a digital textbook or text-based PDF format.
