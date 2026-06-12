import json
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func
from backend.database import QuizAttempt, QuizQuestion, StudyRoadmap
from backend.ollama_client import OllamaClient


class RoadmapService:
    def __init__(self, db: Session):
        self.db = db
        self.ollama_client = OllamaClient()

    def get_topic_analytics(self) -> List[Dict[str, Any]]:
        """
        Gathers accuracy, scores, and total attempts grouped by topic from the database.
        """
        # Query results grouped by topic
        query = (
            self.db.query(
                QuizQuestion.topic,
                func.count(QuizAttempt.id).label("total_attempts"),
                func.sum(QuizAttempt.score).label("total_score")
            )
            .join(QuizAttempt, QuizQuestion.id == QuizAttempt.question_id)
            .group_by(QuizQuestion.topic)
            .all()
        )
        
        analytics = []
        for topic, total_attempts, total_score in query:
            # Prevent divide by zero
            accuracy = (total_score / total_attempts) * 100 if total_attempts > 0 else 0.0
            analytics.append({
                "topic": topic,
                "total_attempts": total_attempts,
                "accuracy": round(accuracy, 1),
                "is_weak": accuracy < 70.0
            })
            
        return analytics

    def generate_personalized_roadmap(self) -> Dict[str, Any]:
        """
        Generates a personalized study roadmap using the LLM, based on the user's quiz analytics.
        Saves the resulting roadmap to the SQLite database.
        """
        analytics = self.get_topic_analytics()
        
        if not analytics:
            # Default roadmap if user has no quiz history yet
            default_roadmap = {
                "summary": "Upload a PDF, take a quiz, and achieve some score to generate your first personalized roadmap!",
                "priority_topics": [],
                "roadmap_steps": [
                    {
                        "step_number": 1,
                        "topic": "Initial Quiz Verification",
                        "status": "Pending",
                        "recommended_time": "15 minutes",
                        "suggested_actions": [
                            "Upload a learning PDF or study document.",
                            "Navigate to the Quizzes tab and generate a quiz.",
                            "Submit your quiz answers."
                        ],
                        "study_tips": "Quizzes help the AI gauge your baseline knowledge and pinpoint subject gaps."
                    }
                ]
            }
            return default_roadmap

        # Build performance summary text for the LLM prompt
        performance_summary = ""
        weak_topics = []
        strong_topics = []
        
        for item in analytics:
            status = "WEAK" if item["is_weak"] else "STRONG"
            performance_summary += f"- Topic: {item['topic']}, Attempts: {item['total_attempts']}, Accuracy: {item['accuracy']}% ({status})\n"
            if item["is_weak"]:
                weak_topics.append(item["topic"])
            else:
                strong_topics.append(item["topic"])

        # Construct LLM prompt
        prompt = f"""
        You are an elite academic learning advisor. Generate a personalized learning roadmap based on the student's quiz history.
        
        Here is their performance summary by topic:
        {performance_summary}
        
        Recommend a sequential, step-by-step revision order. Prioritize weaker topics first to bridge knowledge gaps, but include stronger topics at the end for reinforcement.
        
        You MUST return the roadmap strictly as a JSON object matching this structure:
        {{
          "summary": "A warm, personalized AI assessment of their overall progress, highlighting their main strengths and weaknesses.",
          "priority_topics": ["List of topics that need immediate attention"],
          "roadmap_steps": [
            {{
              "step_number": 1,
              "topic": "Topic Name",
              "status": "Priority (Weak Area)" or "Reinforce (Strong Area)",
              "recommended_time": "Estimated revision time (e.g., '45 minutes')",
              "suggested_actions": [
                "Specific sub-action 1 (e.g. read core definitions)",
                "Specific sub-action 2 (e.g. review formulas)"
              ],
              "study_tips": "A highly actionable memory technique or custom tip for studying this topic."
            }}
          ]
        }}
        
        Ensure the output contains ONLY valid JSON.
        """
        
        try:
            response_str = self.ollama_client.generate(
                prompt=prompt,
                system_prompt="You are a strict JSON generator. You must return ONLY a JSON object and nothing else.",
                json_format=True
            )
            
            roadmap_data = json.loads(response_str)
            
            # Save to database (overwrite existing roadmaps to keep it updated)
            # Remove previous roadmap records
            self.db.query(StudyRoadmap).delete()
            
            db_roadmap = StudyRoadmap(
                roadmap_json=json.dumps(roadmap_data)
            )
            self.db.add(db_roadmap)
            self.db.commit()
            
            return roadmap_data
            
        except Exception as e:
            # Fallback error response or return the last stored roadmap
            last_saved = self.db.query(StudyRoadmap).order_by(StudyRoadmap.id.desc()).first()
            if last_saved:
                try:
                    return json.loads(last_saved.roadmap_json)
                except Exception:
                    pass
            
            return {
                "summary": "AI roadmap generator encountered an error, but here is a basic summary: review your weak areas first.",
                "priority_topics": weak_topics,
                "roadmap_steps": [
                    {
                        "step_number": idx + 1,
                        "topic": topic,
                        "status": "Weak Area",
                        "recommended_time": "30 minutes",
                        "suggested_actions": ["Review source chapters and re-take quizzes."],
                        "study_tips": "Focus on understanding basic terminologies before proceeding to advanced queries."
                    }
                    for idx, topic in enumerate(weak_topics + strong_topics)
                ]
            }
            
    def get_latest_roadmap(self) -> Dict[str, Any]:
        """Gets the most recent roadmap stored in SQLite."""
        last_saved = self.db.query(StudyRoadmap).order_by(StudyRoadmap.id.desc()).first()
        if last_saved:
            try:
                return json.loads(last_saved.roadmap_json)
            except Exception:
                pass
        return self.generate_personalized_roadmap()
