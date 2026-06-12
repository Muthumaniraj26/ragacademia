import sys
import os
import traceback

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from backend.database import SessionLocal, Document
from backend.main import process_document_background, DATA_DIR
from backend.pdf_parser import extract_text_and_pages, chunk_text

def reprocess():
    print("Manually reprocessing Document ID: 3...")
    db = SessionLocal()
    try:
        doc = db.query(Document).filter(Document.id == 3).first()
        if not doc:
            print("ERROR: Document ID 3 not found in SQLite.")
            return
            
        file_path = DATA_DIR / doc.filename
        print(f"File path: {file_path}")
        if not file_path.exists():
            print("ERROR: PDF file does not exist in data directory.")
            return
            
        print("Extracting text and chunking...")
        pages_data = extract_text_and_pages(str(file_path))
        chunks = chunk_text(pages_data)
        print(f"Chunks generated: {len(chunks)}")
        
        print("\nCalling process_document_background synchronously...")
        try:
            process_document_background(doc.id, doc.filename, chunks)
            print("Finished process_document_background.")
            
            # Check new status
            db.refresh(doc)
            print(f"New document status: {doc.status}")
        except Exception as e:
            print(f"CRITICAL: process_document_background failed with: {e}")
            traceback.print_exc()
            
    finally:
        db.close()

if __name__ == "__main__":
    reprocess()
