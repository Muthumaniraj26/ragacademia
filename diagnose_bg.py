import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from backend.database import SessionLocal, Document
from backend.vector_store import VectorStoreManager

def diagnose():
    db = SessionLocal()
    try:
        print("--- Relational Database Check (SQLite) ---")
        docs = db.query(Document).all()
        if not docs:
            print("No documents found in SQLite database.")
            return
            
        for doc in docs:
            print(f"Document ID: {doc.id}")
            print(f"  Filename: {doc.filename}")
            print(f"  Uploaded At: {doc.uploaded_at}")
            print(f"  Status: {doc.status}")
            
            # Check ChromaDB
            print("--- Vector Database Check (ChromaDB) ---")
            vsm = VectorStoreManager()
            try:
                results = vsm.collection.get(where={"document_id": doc.id})
                chunks_count = len(results["ids"]) if results and "ids" in results else 0
                print(f"  Chunks found in ChromaDB: {chunks_count}")
                if chunks_count > 0:
                    print(f"  Sample Chunk ID: {results['ids'][0]}")
                    print(f"  Sample Metadata: {results['metadatas'][0]}")
            except Exception as ve:
                print(f"  Error reading ChromaDB chunks: {ve}")
            print("-" * 40)
            
    finally:
        db.close()

if __name__ == "__main__":
    diagnose()
