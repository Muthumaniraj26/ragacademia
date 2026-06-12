import datetime
import json
from typing import List, Optional
from sqlalchemy import (
    create_engine, Column, Integer, String, Boolean, Float, DateTime, ForeignKey, Text
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from backend.config import SQLITE_URL

# Create engine and sessionmaker
engine = create_engine(
    SQLITE_URL, 
    connect_args={"check_same_thread": False}  # Needed for SQLite in FastAPI multi-thread context
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, unique=True, index=True, nullable=False)
    uploaded_at = Column(DateTime, default=datetime.datetime.utcnow)
    status = Column(String, default="processing")  # 'processing', 'completed', 'failed'

    # Relationships
    questions = relationship("QuizQuestion", back_populates="document", cascade="all, delete-orphan")


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    id = Column(String(64), primary_key=True, index=True)  # MD5/SHA256 hash of question text
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    chunk_id = Column(String, nullable=True)  # ChromaDB document chunk ID for source tracking
    topic = Column(String, index=True, nullable=False)
    question_type = Column(String, nullable=False)  # 'mcq' or 'short_answer'
    question_text = Column(Text, nullable=False)
    options = Column(Text, nullable=True)  # JSON-serialized list of choices for MCQ
    correct_answer = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    document = relationship("Document", back_populates="questions")
    attempts = relationship("QuizAttempt", back_populates="question", cascade="all, delete-orphan")

    def get_options_list(self) -> List[str]:
        if self.options:
            try:
                return json.loads(self.options)
            except Exception:
                return []
        return []

    def set_options_list(self, options_list: List[str]):
        self.options = json.dumps(options_list)


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"

    id = Column(Integer, primary_key=True, index=True)
    question_id = Column(String(64), ForeignKey("quiz_questions.id", ondelete="CASCADE"), nullable=False)
    user_answer = Column(Text, nullable=False)
    is_correct = Column(Boolean, nullable=False)
    score = Column(Float, nullable=False)  # 1.0 for correct MCQ, float score for short answer
    feedback = Column(Text, nullable=True)  # Explanation from grading
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    time_spent = Column(Integer, default=0)  # Time spent in seconds

    # Relationships
    question = relationship("QuizQuestion", back_populates="attempts")


class NotebookNote(Base):
    __tablename__ = "notebook_notes"

    id = Column(Integer, primary_key=True, index=True)
    topic = Column(String, unique=True, index=True, nullable=False)
    ai_summary = Column(Text, nullable=False)
    user_notes = Column(Text, default="")
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)


class StudyRoadmap(Base):
    __tablename__ = "study_roadmap"

    id = Column(Integer, primary_key=True, index=True)
    roadmap_json = Column(Text, nullable=False)  # JSON representation of the roadmap
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)


# Helper to initialize all tables
def init_db():
    Base.metadata.create_all(bind=engine)
    # Automatic migration: add status column to documents if it does not exist
    from sqlalchemy import text
    try:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE documents ADD COLUMN status VARCHAR DEFAULT 'completed'"))
    except Exception:
        # Column already exists or another startup state
        pass


# Dependency for FastAPI endpoints
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
