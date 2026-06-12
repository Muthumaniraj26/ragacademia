import json
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from backend.database import NotebookNote
from backend.ollama_client import OllamaClient


class NotebookService:
    def __init__(self, db: Session):
        self.db = db
        self.ollama_client = OllamaClient()

    def generate_topics_and_notes(self, document_title: str, chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Extracts key topics from document chunks, auto-generates summaries/tips,
        and saves them as entries in SQLite notebook.
        """
        if not chunks:
            return []

        # Sample chunks to provide enough text without overloading context limits
        sample_size = min(5, len(chunks))
        sampled_chunks = [chunks[i]["text"] for i in range(0, len(chunks), max(1, len(chunks) // sample_size))]
        combined_text = "\n\n".join(sampled_chunks)

        prompt = f"""
        You are an expert curriculum designer. Identify the 3 to 5 core topics or conceptual areas covered in the following text.
        For each topic, write a brief, high-impact summary (2-3 sentences) and a list of 3 concise study tips (key takeaways or shortcuts).
        
        Document Excerpts:
        {combined_text}
        
        You MUST return the output strictly in the following JSON format:
        {{
          "notes": [
            {{
              "topic": "Concise Topic Name (e.g. Neural Networks, Cellular Respiration)",
              "summary": "Concise, conceptual summary explaining what this topic is about.",
              "tips": [
                "Tip or key point 1",
                "Tip or key point 2",
                "Tip or key point 3"
              ]
            }}
          ]
        }}
        
        Keep topics unique and clean. Return only valid JSON.
        """

        generated_notes = []
        try:
            response_str = self.ollama_client.generate(
                prompt=prompt,
                system_prompt="You are a strict JSON generator. You must return ONLY a JSON object and nothing else.",
                json_format=True
            )
            
            data = json.loads(response_str)
            notes_list = data.get("notes", [])

            for item in notes_list:
                topic = item.get("topic")
                summary = item.get("summary")
                tips = item.get("tips", [])
                
                if not topic or not summary:
                    continue

                # Format summary and tips as markdown
                tips_md = "\n".join([f"- {tip}" for tip in tips])
                formatted_ai_summary = f"### Concept Overview\n{summary}\n\n### Key Study Tips\n{tips_md}"

                # Save or update in database
                existing_note = self.db.query(NotebookNote).filter(NotebookNote.topic == topic).first()
                if existing_note:
                    # Update summary but preserve user notes
                    existing_note.ai_summary = formatted_ai_summary
                    db_note = existing_note
                else:
                    db_note = NotebookNote(
                        topic=topic,
                        ai_summary=formatted_ai_summary,
                        user_notes=""  # Default empty user notes
                    )
                    self.db.add(db_note)

                self.db.commit()
                generated_notes.append({
                    "id": db_note.id,
                    "topic": db_note.topic,
                    "ai_summary": db_note.ai_summary,
                    "user_notes": db_note.user_notes
                })

        except Exception as e:
            # Create a generic fallback topic if LLM fails
            fallback_topic = f"General: {document_title}"
            existing_note = self.db.query(NotebookNote).filter(NotebookNote.topic == fallback_topic).first()
            if not existing_note:
                formatted_ai_summary = (
                    "### Concept Overview\n"
                    "Summary generation faced a connection bottleneck with the local model. "
                    "You can study your uploaded documents via Chat and Quizzes in the sidebar.\n\n"
                    "### Key Study Tips\n"
                    "- Ask detailed questions to target exact PDF pages.\n"
                    "- Generate quizzes regularly to build retention.\n"
                    "- Log your study sessions to track progress."
                )
                db_note = NotebookNote(
                    topic=fallback_topic,
                    ai_summary=formatted_ai_summary,
                    user_notes=""
                )
                self.db.add(db_note)
                self.db.commit()
                generated_notes.append({
                    "id": db_note.id,
                    "topic": db_note.topic,
                    "ai_summary": db_note.ai_summary,
                    "user_notes": db_note.user_notes
                })

        return generated_notes

    def get_notes(self, search_query: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieves and searches notes."""
        query = self.db.query(NotebookNote)
        if search_query:
            search_pattern = f"%{search_query}%"
            query = query.filter(
                (NotebookNote.topic.like(search_pattern)) | 
                (NotebookNote.ai_summary.like(search_pattern)) |
                (NotebookNote.user_notes.like(search_pattern))
            )
            
        notes = query.order_by(NotebookNote.topic).all()
        return [
            {
                "id": note.id,
                "topic": note.topic,
                "ai_summary": note.ai_summary,
                "user_notes": note.user_notes,
                "updated_at": note.updated_at.isoformat()
            }
            for note in notes
        ]

    def update_user_notes(self, topic: str, user_notes: str) -> Dict[str, Any]:
        """Updates the user notes portion of a note topic."""
        note = self.db.query(NotebookNote).filter(NotebookNote.topic == topic).first()
        if not note:
            raise ValueError(f"Note topic '{topic}' not found.")
            
        note.user_notes = user_notes
        self.db.commit()
        return {
            "id": note.id,
            "topic": note.topic,
            "ai_summary": note.ai_summary,
            "user_notes": note.user_notes,
            "updated_at": note.updated_at.isoformat()
        }
