import os
import shutil
from typing import List, Optional
from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

# Import backend modules
from backend.config import DATA_DIR, TOP_K_RETRIEVAL, LLM_MODEL
from backend.database import init_db, get_db, Document, QuizQuestion, QuizAttempt, NotebookNote, SessionLocal
from backend.pdf_parser import extract_text_and_pages, chunk_text, PDFParsingError
from backend.vector_store import VectorStoreManager
from backend.ollama_client import OllamaClient, OllamaConnectionError
from backend.services.quiz_service import QuizService
from backend.services.roadmap_service import RoadmapService
from backend.services.notebook_service import NotebookService

# Initialize FastAPI app
app = FastAPI(
    title="RAG EdTech Learning API",
    description="Backend services for local RAG-based PDF study assistant with quiz and progress tracking.",
    version="1.0.0"
)

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Relational DB
@app.on_event("startup")
def startup_event():
    init_db()

# Pydantic schemas
class ChatRequest(BaseModel):
    document_id: int
    query: str

class QuizGenerateRequest(BaseModel):
    document_id: int
    count: int = 5

class QuizSubmissionItem(BaseModel):
    question_id: str
    user_answer: str
    time_spent: int = 0

class QuizSubmissionRequest(BaseModel):
    submission: List[QuizSubmissionItem]

class NotebookUpdateRequest(BaseModel):
    topic: str
    user_notes: str


# Vector database and Ollama client instances
vector_store = VectorStoreManager()
ollama = OllamaClient()


def process_document_background(doc_id: int, filename: str, chunks: List[dict]):
    """Background task to embed document chunks and generate study notes using a fresh SQLite session."""
    db_session = SessionLocal()
    try:
        # 1. Generate embeddings and save to ChromaDB
        vector_store.add_document_chunks(doc_id, chunks)
        
        # 2. Generate study notes via LLM
        notebook_service = NotebookService(db_session)
        notebook_service.generate_topics_and_notes(filename, chunks)
        
        # 3. Update status to completed in SQLite
        db_doc = db_session.query(Document).filter(Document.id == doc_id).first()
        if db_doc:
            db_doc.status = "completed"
            db_session.commit()
    except Exception as e:
        print(f"Background document processing error: {str(e)}")
        # Update status to failed
        try:
            db_doc = db_session.query(Document).filter(Document.id == doc_id).first()
            if db_doc:
                db_doc.status = "failed"
                db_session.commit()
        except Exception as db_err:
            print(f"Failed to set document status to failed: {db_err}")
    finally:
        db_session.close()


@app.get("/check-ollama")
def check_ollama_status():
    """Checks if Ollama is running and accessible."""
    is_running = ollama.check_connection()
    return {"status": "connected" if is_running else "disconnected"}


@app.get("/documents")
def list_documents(db: Session = Depends(get_db)):
    """Retrieves list of uploaded documents."""
    docs = db.query(Document).order_by(Document.uploaded_at.desc()).all()
    return [
        {
            "id": doc.id,
            "filename": doc.filename,
            "uploaded_at": doc.uploaded_at.isoformat(),
            "status": doc.status or "processing"
        }
        for doc in docs
    ]


@app.post("/upload-pdf")
async def upload_pdf(
    file: UploadFile = File(...), 
    background_tasks: BackgroundTasks = None,
    db: Session = Depends(get_db)
):
    """
    Accepts PDF upload, saves to disk, extracts text, 
    chunks it, and spawns a background worker to embed and summarize it.
    """
    # Verify file format
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    file_path = DATA_DIR / file.filename
    try:
        # Save file to local data directory
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save uploaded file: {str(e)}")

    try:
        # Extract text and page mappings
        pages_data = extract_text_and_pages(str(file_path))
        
        # Chunk extracted text
        chunks = chunk_text(pages_data)
        if not chunks:
            raise PDFParsingError("Chunk generation resulted in no readable text segments.")
            
        # Check if document already exists in SQLite
        db_doc = db.query(Document).filter(Document.filename == file.filename).first()
        if db_doc:
            # Reset status and delete old chunks in vector database to avoid duplicates
            db_doc.status = "processing"
            db.commit()
            vector_store.delete_document_chunks(db_doc.id)
            doc_id = db_doc.id
        else:
            # Create new document record in SQLite with processing status
            db_doc = Document(filename=file.filename, status="processing")
            db.add(db_doc)
            db.commit()
            db.refresh(db_doc)
            doc_id = db_doc.id

        # Offload both embedding and note generation to a background task
        if background_tasks:
            background_tasks.add_task(process_document_background, doc_id, file.filename, chunks)
        else:
            # Synchronous fallback if no background task manager exists
            process_document_background(doc_id, file.filename, chunks)

        return {
            "message": "File uploaded successfully. Embedding and note generation are running in the background.",
            "document_id": doc_id,
            "filename": file.filename,
            "chunks_count": len(chunks)
        }

    except PDFParsingError as ppe:
        # Clean up file on failure
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(status_code=400, detail=str(ppe))
    except OllamaConnectionError as oce:
        # Clean up file on failure
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(status_code=503, detail=f"Ollama server error: {str(oce)}")
    except Exception as e:
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(status_code=500, detail=f"Internal processing error: {str(e)}")


@app.post("/chat")
def chat_with_pdf(request: ChatRequest, db: Session = Depends(get_db)):
    """
    RAG endpoint: retrieve context chunks from ChromaDB, 
    ask Ollama, and return answer with sources.
    """
    # 1. Verify document exists
    doc = db.query(Document).filter(Document.id == request.document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    try:
        # 2. Retrieve top-k relevant chunks
        chunks = vector_store.search_similar_chunks(
            query=request.query, 
            document_id=request.document_id,
            top_k=TOP_K_RETRIEVAL
        )

        if not chunks:
            # Fallback when no context is found
            context_text = "No relevant context found in the document."
            sources = []
        else:
            # Construct retrieval context for the LLM
            context_blocks = []
            sources = []
            for chunk in chunks:
                context_blocks.append(f"[{chunk['page_label']}]:\n{chunk['text']}")
                sources.append({
                    "chunk_id": chunk["chunk_id"],
                    "page_label": chunk["page_label"],
                    "text_snippet": chunk["text"][:150] + "...",
                    "pages": chunk["pages"]
                })
            context_text = "\n\n---\n\n".join(context_blocks)

        # 3. Perform RAG completion
        system_prompt = (
            "You are a helpful educational assistant. Answer the user's question using ONLY the provided document context. "
            "If the answer cannot be found in the context, say that the context does not contain sufficient details to answer. "
            "Keep your answer clear, informative, and fully grounded in the text. Always cite page numbers or chunk labels "
            "where you retrieved the information to explain your findings."
        )
        
        prompt = f"""
        Document Context:
        {context_text}
        
        Question:
        {request.query}
        
        Provide your grounded, cite-rich response below:
        """
        
        answer = ollama.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=0.2
        )

        return {
            "answer": answer,
            "sources": sources
        }

    except OllamaConnectionError as oce:
        raise HTTPException(status_code=503, detail=f"Ollama server is unavailable: {str(oce)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate chat response: {str(e)}")


@app.post("/generate-quiz")
def generate_quiz(request: QuizGenerateRequest, db: Session = Depends(get_db)):
    """Generates quiz questions from document contents."""
    doc = db.query(Document).filter(Document.id == request.document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    try:
        quiz_service = QuizService(db)
        questions = quiz_service.generate_quiz(request.document_id, count=request.count)
        return {"questions": questions}
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except OllamaConnectionError as oce:
        raise HTTPException(status_code=503, detail=f"Ollama connection error: {str(oce)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate quiz: {str(e)}")


@app.post("/submit-quiz")
def submit_quiz(request: QuizSubmissionRequest, db: Session = Depends(get_db)):
    """Submits quiz responses, grades them, and saves the attempts."""
    if not request.submission:
        raise HTTPException(status_code=400, detail="Submission cannot be empty.")

    try:
        quiz_service = QuizService(db)
        results = quiz_service.grade_quiz_submission([item.dict() for item in request.submission])
        return {"results": results}
    except OllamaConnectionError as oce:
        raise HTTPException(status_code=503, detail=f"Ollama grading is unavailable: {str(oce)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to submit quiz: {str(e)}")


@app.get("/progress-dashboard")
def get_progress_dashboard(db: Session = Depends(get_db)):
    """Retrieves analytics and metrics for progress visualization."""
    roadmap_service = RoadmapService(db)
    topic_analytics = roadmap_service.get_topic_analytics()
    
    # Retrieve quiz attempts ordered by time to plot progress
    attempts = (
        db.query(
            QuizAttempt.timestamp,
            QuizAttempt.score,
            QuizAttempt.is_correct,
            QuizAttempt.time_spent,
            QuizQuestion.topic
        )
        .join(QuizQuestion, QuizQuestion.id == QuizAttempt.question_id)
        .order_by(QuizAttempt.timestamp.asc())
        .all()
    )

    # Format attempt history for line chart
    history = []
    cumulative_score = 0.0
    for idx, (ts, score, is_correct, time_spent, topic) in enumerate(attempts):
        cumulative_score += score
        avg_score = (cumulative_score / (idx + 1)) * 100
        history.append({
            "attempt_number": idx + 1,
            "timestamp": ts.isoformat(),
            "score": score * 100,  # 0 or 100 for MCQ, partial for short answer
            "average_score": avg_score,
            "time_spent": time_spent,
            "topic": topic
        })

    # Find weak topics (accuracy < 70%) and strong topics
    weak_areas = [item["topic"] for item in topic_analytics if item["is_weak"]]
    strong_areas = [item["topic"] for item in topic_analytics if not item["is_weak"]]
    
    total_questions_answered = len(attempts)
    correct_answers = sum(1 for a in attempts if a[2])
    overall_accuracy = (correct_answers / total_questions_answered * 100) if total_questions_answered > 0 else 0.0
    total_time_spent = sum(a[3] for a in attempts)

    return {
        "summary": {
            "total_quizzes_answered": total_questions_answered,
            "overall_accuracy": round(overall_accuracy, 1),
            "total_time_spent_seconds": total_time_spent,
            "weak_areas_count": len(weak_areas)
        },
        "topic_analytics": topic_analytics,
        "history": history,
        "weak_areas": weak_areas,
        "strong_areas": strong_areas
    }


@app.post("/generate-roadmap")
def generate_new_roadmap(db: Session = Depends(get_db)):
    """Triggers generation of a new study roadmap based on current performance."""
    try:
        roadmap_service = RoadmapService(db)
        roadmap = roadmap_service.generate_personalized_roadmap()
        return roadmap
    except OllamaConnectionError as oce:
        raise HTTPException(status_code=503, detail=f"Ollama connection error: {str(oce)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate study roadmap: {str(e)}")


@app.get("/roadmap")
def get_current_roadmap(db: Session = Depends(get_db)):
    """Retrieves the latest roadmap or generates a default if none exists."""
    roadmap_service = RoadmapService(db)
    return roadmap_service.get_latest_roadmap()


@app.get("/notebook")
def get_notebook_notes(search: Optional[str] = None, db: Session = Depends(get_db)):
    """Retrieves list of topic notes, optional search query."""
    notebook_service = NotebookService(db)
    return notebook_service.get_notes(search_query=search)


@app.put("/notebook")
def update_notebook_notes(request: NotebookUpdateRequest, db: Session = Depends(get_db)):
    """Updates user notes for a specific topic."""
    try:
        notebook_service = NotebookService(db)
        updated_note = notebook_service.update_user_notes(request.topic, request.user_notes)
        return updated_note
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update note: {str(e)}")
