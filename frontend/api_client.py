import requests
from typing import List, Dict, Any, Optional

class APIClient:
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url.rstrip('/')

    def _request(self, method: str, path: str, **kwargs) -> Any:
        url = f"{self.base_url}{path}"
        try:
            # Set default timeout of 10s for metadata, 70s for LLM/PDF generation calls
            timeout = kwargs.pop("timeout", 15)
            response = requests.request(method, url, timeout=timeout, **kwargs)
            
            if response.status_code == 404:
                raise Exception("The requested resource was not found on the backend.")
            elif response.status_code == 503:
                # Typically means Ollama is disconnected
                detail = response.json().get("detail", "Local LLM service is offline.")
                raise Exception(f"Ollama Service Unavailable: {detail}")
            elif response.status_code >= 400:
                try:
                    detail = response.json().get("detail", response.text)
                except Exception:
                    detail = response.text
                raise Exception(f"Backend Error: {detail}")
                
            return response.json()
        except requests.exceptions.ConnectionError:
            raise Exception(
                "Unable to connect to the backend server. Is the FastAPI backend running on port 8000?"
            )
        except requests.exceptions.Timeout:
            raise Exception("Request timed out. The local LLM might be loading or busy.")

    def check_ollama(self) -> str:
        """Returns 'connected' or 'disconnected'."""
        try:
            res = self._request("GET", "/check-ollama", timeout=5)
            return res.get("status", "disconnected")
        except Exception:
            return "disconnected"

    def get_documents(self) -> List[Dict[str, Any]]:
        """Retrieves list of parsed documents."""
        return self._request("GET", "/documents")

    def upload_pdf(self, file_name: str, file_bytes: bytes) -> Dict[str, Any]:
        """Uploads a PDF file to the backend."""
        files = {"file": (file_name, file_bytes, "application/pdf")}
        # Uploading and embedding can take time, set a higher timeout (e.g. 300s)
        return self._request("POST", "/upload-pdf", files=files, timeout=300)

    def chat_with_pdf(self, document_id: int, query: str) -> Dict[str, Any]:
        """Sends RAG question to the backend."""
        payload = {"document_id": document_id, "query": query}
        # Chat can take time for llama3, set 600s timeout
        return self._request("POST", "/chat", json=payload, timeout=600)

    def generate_quiz(self, document_id: int, count: int = 5) -> Dict[str, Any]:
        """Requests quiz question generation from backend."""
        payload = {"document_id": document_id, "count": count}
        # Generating quiz can take time, set 600s timeout
        return self._request("POST", "/generate-quiz", json=payload, timeout=600)

    def submit_quiz(self, submission: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Submits user answers to the backend for grading."""
        payload = {"submission": submission}
        # Grading might use LLM, set 600s timeout
        return self._request("POST", "/submit-quiz", json=payload, timeout=600)

    def get_progress_dashboard(self) -> Dict[str, Any]:
        """Retrieves user progress and analytics."""
        return self._request("GET", "/progress-dashboard")

    def generate_roadmap(self) -> Dict[str, Any]:
        """Triggers roadmap generation."""
        return self._request("POST", "/generate-roadmap", timeout=600)

    def get_roadmap(self) -> Dict[str, Any]:
        """Retrieves latest roadmap."""
        return self._request("GET", "/roadmap", timeout=600)

    def get_notebook_notes(self, search_query: Optional[str] = None) -> List[Dict[str, Any]]:
        """Gets summaries and user notes."""
        params = {}
        if search_query:
            params["search"] = search_query
        return self._request("GET", "/notebook", params=params)

    def update_user_notes(self, topic: str, user_notes: str) -> Dict[str, Any]:
        """Updates user-specific notebook notes."""
        payload = {"topic": topic, "user_notes": user_notes}
        return self._request("PUT", "/notebook", json=payload)
