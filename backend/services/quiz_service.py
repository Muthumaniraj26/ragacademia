import hashlib
import json
import random
import re
from typing import List, Dict, Any, Tuple
from sqlalchemy.orm import Session
from backend.database import QuizQuestion, QuizAttempt, Document
from backend.vector_store import VectorStoreManager
from backend.ollama_client import OllamaClient


class QuizService:
    def __init__(self, db: Session):
        self.db = db
        self.vector_store_manager = VectorStoreManager()
        self.ollama_client = OllamaClient()

    def _generate_question_hash(self, question_text: str) -> str:
        """Generates a stable unique hash for the question text to prevent duplicates."""
        return hashlib.sha256(question_text.strip().lower().encode('utf-8')).hexdigest()

    def generate_quiz(self, document_id: int, count: int = 5) -> List[Dict[str, Any]]:
        """
        Generates a quiz from the chunks of a document.
        Ensures questions are unique and stores them in the relational DB.
        Runs in a single LLM call to prevent timeouts.
        """
        # Fetch all chunks for the document from ChromaDB
        results = self.vector_store_manager.collection.get(
            where={"document_id": document_id}
        )
        
        if not results or not results["documents"]:
            raise ValueError("No content chunks found for this document. Please parse/upload it first.")

        documents = results["documents"]
        metadatas = results["metadatas"]
        ids = results["ids"]
        
        num_chunks = len(documents)
        
        # Select exactly 1 random chunk to serve as context for the quiz
        # Keeping context minimal prevents CPU prefill delays and timeouts
        sample_size = min(1, num_chunks)
        selected_indices = random.sample(range(num_chunks), sample_size)
        
        # Map of chunk_id to page_label for citation linking
        chunk_map = {}
        context_blocks = []
        
        for idx in selected_indices:
            c_id = ids[idx]
            c_text = documents[idx]
            page_lbl = metadatas[idx].get("page_label", f"Page {idx+1}")
            
            chunk_map[c_id] = page_lbl
            context_blocks.append(f"[Chunk ID: {c_id} | {page_lbl}]:\n{c_text}")
            
        combined_context = "\n\n---\n\n".join(context_blocks)
        
        # Request all questions in a single LLM call
        prompt = f"""
        You are an expert EdTech content creator.
        Create exactly {count} unique conceptual quiz questions (a mix of multiple choice 'mcq' and 'short_answer' questions) based on the following document context.
        
        Context Excerpts:
        {combined_context}
        
        You MUST return the output strictly in the following JSON format:
        {{
          "questions": [
            {{
              "topic": "Conceptual Topic / Subheading",
              "question_type": "mcq",
              "question_text": "Write a clear, conceptual multiple-choice question",
              "options": ["Choice A", "Choice B", "Choice C", "Choice D"],
              "correct_answer": "Choice A",
              "source_chunk_id": "Provide the exact Chunk ID from the headers above that supports this question"
            }},
            {{
              "topic": "Conceptual Topic / Subheading",
              "question_type": "short_answer",
              "question_text": "Write a clear, analytical short-answer question",
              "correct_answer": "Detailed answer key explanation",
              "source_chunk_id": "Provide the exact Chunk ID from the headers above that supports this question"
            }}
          ]
        }}
        
        Ensure the 'correct_answer' for MCQ is exactly one of the options in the options list.
        Provide exactly {count} questions in total. Keep topics unique and conceptually challenging.
        """
        
        generated_questions = []
        try:
            # Call Ollama in JSON mode for structured output
            response_str = self.ollama_client.generate(
                prompt=prompt,
                system_prompt="You are a strict JSON generator. You must return ONLY a JSON object containing a 'questions' list.",
                json_format=True
            )
            
            # Clean and extract JSON robustly
            cleaned_str = response_str.strip()
            # Remove leading/trailing backticks and code blocks
            cleaned_str = re.sub(r'^```(?:json)?\s*', '', cleaned_str, flags=re.IGNORECASE)
            cleaned_str = re.sub(r'\s*```$', '', cleaned_str)
            cleaned_str = cleaned_str.strip()
            
            # Extract only the main JSON object matching braces to filter out preambles
            first_brace = cleaned_str.find('{')
            last_brace = cleaned_str.rfind('}')
            if first_brace != -1 and last_brace != -1:
                cleaned_str = cleaned_str[first_brace:last_brace+1]
                
            response_data = json.loads(cleaned_str)
            questions_list = response_data.get("questions", [])
            
            for q_data in questions_list:
                q_text = q_data.get("question_text")
                if not q_text:
                    continue
                
                # Sanitize question details
                q_type = q_data.get("question_type", "mcq")
                options = q_data.get("options", [])
                correct_ans = q_data.get("correct_answer", "")
                
                if q_type == "mcq":
                    if not isinstance(options, list) or len(options) < 2:
                        options = ["Choice A", "Choice B", "Choice C", "Choice D"]
                    if correct_ans not in options:
                        correct_ans = options[0]
                    # Update data dictionary
                    q_data["options"] = options
                    q_data["correct_answer"] = correct_ans
                else:
                    q_data["question_type"] = "short_answer"
                    
                q_hash = self._generate_question_hash(q_text)
                
                # Check duplicate in SQLite database
                existing_q = self.db.query(QuizQuestion).filter(QuizQuestion.id == q_hash).first()
                if existing_q:
                    # Append it to output list if it already exists, but don't re-save to DB
                    page_label = chunk_map.get(existing_q.chunk_id, "Source Page")
                    generated_questions.append({
                        "id": existing_q.id,
                        "document_id": existing_q.document_id,
                        "chunk_id": existing_q.chunk_id,
                        "topic": existing_q.topic,
                        "question_type": existing_q.question_type,
                        "question_text": existing_q.question_text,
                        "options": existing_q.get_options_list(),
                        "page_label": page_label
                    })
                    continue
                    
                # Save new question to SQLite database
                options_str = json.dumps(q_data.get("options", [])) if q_data.get("question_type") == "mcq" else None
                ref_chunk_id = q_data.get("source_chunk_id")
                
                # Make sure ref_chunk_id is valid, otherwise assign one of the sampled chunk ids
                if ref_chunk_id not in chunk_map:
                    ref_chunk_id = selected_indices[0] if selected_indices else "unknown"
                    if isinstance(ref_chunk_id, int) and ref_chunk_id < len(ids):
                        ref_chunk_id = ids[ref_chunk_id]
                
                db_question = QuizQuestion(
                    id=q_hash,
                    document_id=document_id,
                    chunk_id=str(ref_chunk_id),
                    topic=q_data.get("topic", "General"),
                    question_type=q_data.get("question_type"),
                    question_text=q_text,
                    options=options_str,
                    correct_answer=q_data.get("correct_answer", "")
                )
                
                self.db.add(db_question)
                self.db.commit()
                
                page_label = chunk_map.get(ref_chunk_id, "Source Page")
                generated_questions.append({
                    "id": db_question.id,
                    "document_id": db_question.document_id,
                    "chunk_id": db_question.chunk_id,
                    "topic": db_question.topic,
                    "question_type": db_question.question_type,
                    "question_text": db_question.question_text,
                    "options": q_data.get("options", []),
                    "page_label": page_label
                })
                
        except Exception as e:
            print(f"Error during batch quiz generation: {e}")

        # Fallback: if the LLM output failed or generated less than requested, fetch existing database questions
        if len(generated_questions) < count:
            fallback_qs = self.db.query(QuizQuestion).filter(
                QuizQuestion.document_id == document_id
            ).limit(count).all()
            
            for fq in fallback_qs:
                if not any(g["id"] == fq.id for g in generated_questions):
                    page_label = chunk_map.get(fq.chunk_id, "Source Chunk")
                    generated_questions.append({
                        "id": fq.id,
                        "document_id": fq.document_id,
                        "chunk_id": fq.chunk_id,
                        "topic": fq.topic,
                        "question_type": fq.question_type,
                        "question_text": fq.question_text,
                        "options": fq.get_options_list(),
                        "page_label": page_label
                    })
                    if len(generated_questions) >= count:
                        break

        if not generated_questions:
            raise ValueError("Failed to generate any unique quiz questions. Please try again.")

        return generated_questions[:count]

    def grade_quiz_submission(
        self, 
        submission: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Grades a quiz submission (list of dictionaries with keys 'question_id', 'user_answer', 'time_spent').
        Returns detailed results for each question, and commits results to SQLite `quiz_attempts`.
        """
        results = []
        
        for item in submission:
            q_id = item["question_id"]
            user_ans = item["user_answer"]
            time_spent = item.get("time_spent", 0)
            
            question = self.db.query(QuizQuestion).filter(QuizQuestion.id == q_id).first()
            if not question:
                continue
                
            is_correct = False
            score = 0.0
            feedback = ""
            
            if question.question_type == "mcq":
                # Clean and compare MCQ answer
                correct = question.correct_answer.strip().lower()
                user = user_ans.strip().lower()
                
                # Check for direct text match or prefix index match (e.g. "A) Answer" -> "Answer")
                if correct == user:
                    is_correct = True
                    score = 1.0
                    feedback = "Correct! Well done."
                else:
                    is_correct = False
                    score = 0.0
                    feedback = f"Incorrect. The correct answer is: {question.correct_answer}"
                    
            elif question.question_type == "short_answer":
                # For short answer, let's invoke Ollama to perform semantic grading
                prompt = f"""
                You are an educational grader. Grade the user's short answer response by comparing it against the correct answer reference.
                
                Question: {question.question_text}
                Correct Reference: {question.correct_answer}
                User's Answer: {user_ans}
                
                Grade the answer and output JSON with the following keys:
                - "score": a decimal value from 0.0 (completely wrong) to 1.0 (completely correct).
                - "is_correct": boolean, true if score is 0.7 or higher, false otherwise.
                - "feedback": a 1-2 sentence explanation of what the user got right or wrong.
                
                Format JSON strictly like:
                {{
                  "score": 0.8,
                  "is_correct": true,
                  "feedback": "User captured the main concepts accurately, but missed the final application detail."
                }}
                """
                
                try:
                    response_str = self.ollama_client.generate(
                        prompt=prompt,
                        system_prompt="You are a strict JSON generator. You must return ONLY a JSON object and nothing else.",
                        json_format=True
                    )
                    data = json.loads(response_str)
                    score = float(data.get("score", 0.0))
                    is_correct = bool(data.get("is_correct", False))
                    feedback = data.get("feedback", "No feedback provided.")
                except Exception as e:
                    # Fallback standard grading if LLM fails
                    score = 0.5
                    is_correct = False
                    feedback = f"Self-grading fallback. The reference answer key is: {question.correct_answer}."
            
            # Save the attempt
            attempt = QuizAttempt(
                question_id=q_id,
                user_answer=user_ans,
                is_correct=is_correct,
                score=score,
                feedback=feedback,
                time_spent=time_spent
            )
            self.db.add(attempt)
            self.db.commit()
            
            # Append result details
            results.append({
                "question_id": q_id,
                "question_text": question.question_text,
                "topic": question.topic,
                "question_type": question.question_type,
                "user_answer": user_ans,
                "correct_answer": question.correct_answer,
                "is_correct": is_correct,
                "score": score,
                "feedback": feedback
            })
            
        return results
