import sys
import os
import requests

# Ensure backend modules can be imported
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from backend.config import OLLAMA_BASE_URL, LLM_MODEL, EMBEDDING_MODEL
from backend.database import init_db, get_db
from backend.ollama_client import OllamaClient
from backend.vector_store import VectorStoreManager


def run_checks():
    print("=" * 60)
    print(" RAG ACADAMIA - ENVIRONMENT VERIFICATION ")
    print("=" * 60)

    # 1. Check SQLite DB Initialization
    print("\n[1/4] Initializing SQLite Relational Database...")
    try:
        init_db()
        print(" -> SQLite database and schemas initialized successfully.")
    except Exception as e:
        print(f" -> ERROR: SQLite initialization failed: {str(e)}")
        sys.exit(1)

    # 2. Check Ollama Service Connectivity
    print("\n[2/4] Connecting to local Ollama service...")
    client = OllamaClient()
    if not client.check_connection():
        print(f" -> ERROR: Could not connect to Ollama at {OLLAMA_BASE_URL}.")
        print("    Please start the Ollama desktop application or service.")
        sys.exit(1)
    print(" -> Ollama connection verified.")

    # 3. Check Models pulled in Ollama
    print("\n[3/4] Checking required models in Ollama...")
    try:
        res = requests.get(f"{OLLAMA_BASE_URL}/api/tags")
        if res.status_code == 200:
            models = [m["name"] for m in res.json().get("models", [])]
            print(f" -> Available models: {models}")
            
            # Match models (both with/without :latest tag)
            llm_found = any(m.startswith(LLM_MODEL) for m in models)
            embed_found = any(m.startswith(EMBEDDING_MODEL) for m in models)
            
            if not llm_found:
                print(f" -> WARNING: Model '{LLM_MODEL}' is missing. Run: ollama pull {LLM_MODEL}")
            else:
                print(f" -> LLM model '{LLM_MODEL}' verified.")
                
            if not embed_found:
                print(f" -> WARNING: Embedding model '{EMBEDDING_MODEL}' is missing. Run: ollama pull {EMBEDDING_MODEL}")
            else:
                print(f" -> Embedding model '{EMBEDDING_MODEL}' verified.")
                
            if not llm_found or not embed_found:
                print(" -> Running might fail if the model name config is incorrect.")
        else:
            print(" -> Could not retrieve model list from Ollama API tags.")
    except Exception as e:
        print(f" -> WARNING: Failed to query Ollama model lists: {str(e)}")

    # 4. Check Vector Database Embed & Retrieval Check
    print("\n[4/4] Verifying ChromaDB & embedding workflow...")
    try:
        vsm = VectorStoreManager()
        
        # Test inserting a mock chunk
        mock_chunks = [{
            "chunk_index": 9999,
            "text": "Antigravity is a concept of creating a place or object that is free from the force of gravity.",
            "pages": [1],
            "page_label": "Page 1"
        }]
        print(" -> Writing mock chunk to Chroma...")
        vsm.add_document_chunks(document_id=9999, chunks=mock_chunks)
        
        print(" -> Querying back mock chunk...")
        results = vsm.search_similar_chunks(query="What is antigravity?", document_id=9999, top_k=1)
        
        if results and "Antigravity" in results[0]["text"]:
            print(" -> Vector Database embedding & search verified successfully!")
        else:
            print(f" -> ERROR: Search did not return expected mock results. Got: {results}")
            sys.exit(1)
            
        # Clean up mock chunk
        print(" -> Cleaning up mock data...")
        vsm.delete_document_chunks(document_id=9999)
        
    except Exception as e:
        print(f" -> ERROR: Vector database/embedding run failed: {str(e)}")
        sys.exit(1)

    print("\n" + "=" * 60)
    print(" ALL CHECKS PASSED SUCCESSFULLY! Ready to start the app. ")
    print("=" * 60)


if __name__ == "__main__":
    run_checks()
