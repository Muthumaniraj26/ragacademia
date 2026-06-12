import requests
import json
from typing import List, Dict, Any, Optional
from backend.config import OLLAMA_BASE_URL, LLM_MODEL, EMBEDDING_MODEL


class OllamaConnectionError(Exception):
    """Custom exception raised when connection to local Ollama service fails."""
    pass


class OllamaClient:
    def __init__(self, base_url: str = OLLAMA_BASE_URL):
        self.base_url = base_url.rstrip('/')

    def check_connection(self) -> bool:
        """Checks if Ollama service is running and accessible."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=3)
            return response.status_code == 200
        except Exception:
            return False

    def get_embedding(self, text: str, model: str = EMBEDDING_MODEL) -> List[float]:
        """
        Generates embedding vector for the given text using Ollama's API.
        Tries /api/embeddings first, and falls back to /api/embed if needed.
        """
        try:
            # Clean text (remove newlines, replace tabs)
            cleaned_text = text.replace("\n", " ").strip()
            
            # Try /api/embeddings
            url = f"{self.base_url}/api/embeddings"
            payload = {
                "model": model,
                "prompt": cleaned_text
            }
            response = requests.post(url, json=payload, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                if "embedding" in data:
                    return data["embedding"]
            
            # Fallback to newer /api/embed endpoint if /api/embeddings didn't work
            url_embed = f"{self.base_url}/api/embed"
            payload_embed = {
                "model": model,
                "input": cleaned_text
            }
            response_embed = requests.post(url_embed, json=payload_embed, timeout=15)
            if response_embed.status_code == 200:
                data = response_embed.json()
                if "embeddings" in data and len(data["embeddings"]) > 0:
                    return data["embeddings"][0]
                elif "embedding" in data:
                    return data["embedding"]
            
            raise OllamaConnectionError(
                f"Ollama returned status {response.status_code} for embedding generation."
            )
            
        except requests.exceptions.ConnectionError:
            raise OllamaConnectionError(
                f"Could not connect to Ollama server at {self.base_url}. Is Ollama running?"
            )
        except Exception as e:
            if isinstance(e, OllamaConnectionError):
                raise e
            raise OllamaConnectionError(f"Embedding generation failed: {str(e)}")

    def get_embeddings_batch(self, texts: List[str], model: str = EMBEDDING_MODEL) -> List[List[float]]:
        """
        Generates embedding vectors for a list of texts in batches of 20 using /api/embed.
        Falls back to serial requests if batching fails or is unsupported.
        """
        if not texts:
            return []
            
        batch_size = 20
        embeddings_list = []
        
        for i in range(0, len(texts), batch_size):
            chunk_batch = texts[i:i + batch_size]
            cleaned_texts = [t.replace("\n", " ").strip() for t in chunk_batch]
            
            try:
                url = f"{self.base_url}/api/embed"
                payload = {
                    "model": model,
                    "input": cleaned_texts
                }
                response = requests.post(url, json=payload, timeout=180)
                if response.status_code == 200:
                    data = response.json()
                    if "embeddings" in data and len(data["embeddings"]) == len(chunk_batch):
                        embeddings_list.extend(data["embeddings"])
                        continue
                    elif "embeddings" in data and len(data["embeddings"]) > 0:
                        embeddings_list.extend(data["embeddings"])
                        continue
                
                # Fallback to sequential query for this batch if status code is not 200
                for text in chunk_batch:
                    embeddings_list.append(self.get_embedding(text, model))
            except Exception as e:
                # Fallback to sequential query on error
                print(f"Batch embedding fallback for index {i} due to: {e}")
                for text in chunk_batch:
                    embeddings_list.append(self.get_embedding(text, model))
                    
        return embeddings_list

    def chat(
        self, 
        messages: List[Dict[str, str]], 
        model: str = LLM_MODEL, 
        temperature: float = 0.2,
        system_prompt: Optional[str] = None
    ) -> str:
        """
        Performs chat completion with Ollama's chat API.
        """
        try:
            url = f"{self.base_url}/api/chat"
            
            formatted_messages = list(messages)
            if system_prompt:
                formatted_messages.insert(0, {"role": "system", "content": system_prompt})
                
            payload = {
                "model": model,
                "messages": formatted_messages,
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "num_ctx": 2048
                }
            }
            
            response = requests.post(url, json=payload, timeout=600)
            if response.status_code != 200:
                raise OllamaConnectionError(
                    f"Ollama chat completion failed with status {response.status_code}: {response.text}"
                )
                
            result = response.json()
            return result["message"]["content"]
            
        except requests.exceptions.ConnectionError:
            raise OllamaConnectionError(
                f"Could not connect to Ollama server at {self.base_url}. Is Ollama running?"
            )
        except Exception as e:
            if isinstance(e, OllamaConnectionError):
                raise e
            raise OllamaConnectionError(f"Ollama chat invocation failed: {str(e)}")

    def generate(
        self, 
        prompt: str, 
        model: str = LLM_MODEL, 
        system_prompt: Optional[str] = None, 
        temperature: float = 0.2,
        json_format: bool = False
    ) -> str:
        """
        Performs text generation with Ollama's generate API.
        If json_format is True, instructs Ollama to return a JSON object (if supported).
        """
        try:
            url = f"{self.base_url}/api/generate"
            payload = {
                "model": model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "num_ctx": 2048
                }
            }
            
            if system_prompt:
                payload["system"] = system_prompt
                
            if json_format:
                payload["format"] = "json"
                
            response = requests.post(url, json=payload, timeout=600)
            if response.status_code != 200:
                raise OllamaConnectionError(
                    f"Ollama generation failed with status {response.status_code}: {response.text}"
                )
                
            result = response.json()
            return result["response"]
            
        except requests.exceptions.ConnectionError:
            raise OllamaConnectionError(
                f"Could not connect to Ollama server at {self.base_url}. Is Ollama running?"
            )
        except Exception as e:
            if isinstance(e, OllamaConnectionError):
                raise e
            raise OllamaConnectionError(f"Ollama generation invocation failed: {str(e)}")
