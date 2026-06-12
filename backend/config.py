import os
from pathlib import Path

# Base Paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_DIR = BASE_DIR / "db"

# Ensure directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_DIR.mkdir(parents=True, exist_ok=True)

# Database Paths
SQLITE_DB_PATH = DB_DIR / "learning_app.db"
SQLITE_URL = f"sqlite:///{SQLITE_DB_PATH}"
CHROMA_DB_PATH = str(DB_DIR / "chroma")

# Ollama settings
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
LLM_MODEL = os.environ.get("OLLAMA_LLM_MODEL", "llama3")
EMBEDDING_MODEL = os.environ.get("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text")

# Text chunking settings
CHUNK_SIZE_CHAR = 2400      # ~600 tokens (estimating 4 chars per token)
CHUNK_OVERLAP_CHAR = 400    # ~100 tokens overlap
TOP_K_RETRIEVAL = 4         # Number of chunks to retrieve for RAG context
