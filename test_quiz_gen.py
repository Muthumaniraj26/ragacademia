import sys
import os
import traceback

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from backend.database import SessionLocal, Document
from backend.services.quiz_service import QuizService

def diagnose():
    print("Starting Quiz Generation Diagnostic Test...")
    db = SessionLocal()
    try:
        # Find the first document in the database
        doc = db.query(Document).first()
        if not doc:
            print("ERROR: No documents found in database. Please upload a PDF file first in the app.")
            return
            
        print(f"Testing on Document ID: {doc.id}, Filename: {doc.filename}")
        
        # Instantiate QuizService
        service = QuizService(db)
        
        # We will manually duplicate generate_quiz logic to print raw outputs
        # Fetch chunks
        results = service.vector_store_manager.collection.get(
            where={"document_id": doc.id}
        )
        
        if not results or not results["documents"]:
            print("ERROR: No vector chunks found in ChromaDB for this document.")
            return
            
        documents = results["documents"]
        metadatas = results["metadatas"]
        ids = results["ids"]
        
        num_chunks = len(documents)
        print(f"Found {num_chunks} chunks in ChromaDB.")
        
        import random
        sample_size = min(1, num_chunks)
        selected_indices = random.sample(range(num_chunks), sample_size)
        
        chunk_map = {}
        context_blocks = []
        for idx in selected_indices:
            c_id = ids[idx]
            c_text = documents[idx]
            page_lbl = metadatas[idx].get("page_label", f"Page {idx+1}")
            chunk_map[c_id] = page_lbl
            context_blocks.append(f"[Chunk ID: {c_id} | {page_lbl}]:\n{c_text}")
            
        combined_context = "\n\n---\n\n".join(context_blocks)
        
        prompt = f"""
        You are an expert EdTech content creator.
        Create exactly 3 unique conceptual quiz questions (a mix of multiple choice 'mcq' and 'short_answer' questions) based on the following document context.
        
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
        Provide exactly 3 questions in total. Keep topics unique and conceptually challenging.
        """
        
        print("\nCalling local Ollama LLM to generate quiz questions (this can take 15-45 seconds)...")
        try:
            response_str = service.ollama_client.generate(
                prompt=prompt,
                system_prompt="You are a strict JSON generator. You must return ONLY a JSON object containing a 'questions' list.",
                json_format=True
            )
            print("\n--- RAW LLM RESPONSE START ---")
            print(response_str)
            print("--- RAW LLM RESPONSE END ---\n")
        except Exception as oe:
            print("ERROR: Failed calling Ollama generate API.")
            traceback.print_exc()
            return
            
        # Try cleaning and parsing
        import re
        import json
        
        try:
            cleaned_str = response_str.strip()
            cleaned_str = re.sub(r'^```(?:json)?\s*', '', cleaned_str, flags=re.IGNORECASE)
            cleaned_str = re.sub(r'\s*```$', '', cleaned_str)
            cleaned_str = cleaned_str.strip()
            
            first_brace = cleaned_str.find('{')
            last_brace = cleaned_str.rfind('}')
            if first_brace != -1 and last_brace != -1:
                cleaned_str = cleaned_str[first_brace:last_brace+1]
            
            print(f"Cleaned String for JSON loads (first 200 chars):\n{cleaned_str[:200]}...\n")
            
            response_data = json.loads(cleaned_str)
            questions_list = response_data.get("questions", [])
            print(f"Successfully parsed JSON. Found {len(questions_list)} questions in JSON.")
            
            for idx, q in enumerate(questions_list):
                print(f"\nQuestion {idx+1}:")
                print(f"  Type: {q.get('question_type')}")
                print(f"  Topic: {q.get('topic')}")
                print(f"  Text: {q.get('question_text')}")
                print(f"  Correct Answer: {q.get('correct_answer')}")
                
        except Exception as pe:
            print("ERROR: Failed to parse LLM response as JSON.")
            traceback.print_exc()
            
    finally:
        db.close()

if __name__ == "__main__":
    diagnose()
