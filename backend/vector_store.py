import json
from typing import List, Dict, Any, Optional
import chromadb
from backend.config import CHROMA_DB_PATH, TOP_K_RETRIEVAL
from backend.ollama_client import OllamaClient


class VectorStoreManager:
    def __init__(self, db_path: str = CHROMA_DB_PATH):
        self.client = chromadb.PersistentClient(path=db_path)
        self.ollama_client = OllamaClient()
        # Ensure collection exists
        self.collection = self.client.get_or_create_collection(
            name="edtech_pdf_chunks",
            metadata={"hnsw:space": "cosine"}  # Use cosine similarity
        )

    def add_document_chunks(self, document_id: int, chunks: List[Dict[str, Any]]):
        """
        Generates embeddings for chunks in batches and adds them to the ChromaDB collection.
        Each chunk expects: 'chunk_index', 'text', 'pages' (list of ints), 'page_label'.
        """
        if not chunks:
            return

        # Prepare texts list for batch embedding
        texts = [chunk["text"] for chunk in chunks]
        
        # Batch generate embeddings (greatly improves upload speed)
        all_embeddings = self.ollama_client.get_embeddings_batch(texts)

        ids = []
        embeddings = []
        documents = []
        metadatas = []

        for idx, chunk in enumerate(chunks):
            chunk_id = f"doc_{document_id}_chunk_{chunk['chunk_index']}"
            text = chunk["text"]
            
            # Map corresponding embedding from batch results
            embedding = all_embeddings[idx]
            
            # Construct metadata (note: ChromaDB metadata only supports primitive types)
            metadata = {
                "document_id": document_id,
                "chunk_index": chunk["chunk_index"],
                "page_label": chunk["page_label"],
                "pages_json": json.dumps(chunk["pages"])
            }
            
            ids.append(chunk_id)
            embeddings.append(embedding)
            documents.append(text)
            metadatas.append(metadata)

        # Upsert into ChromaDB
        self.collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas
        )

    def search_similar_chunks(
        self, 
        query: str, 
        document_id: Optional[int] = None, 
        top_k: int = TOP_K_RETRIEVAL
    ) -> List[Dict[str, Any]]:
        """
        Searches ChromaDB for chunks similar to the query.
        If document_id is provided, filters results by document.
        """
        query_embedding = self.ollama_client.get_embedding(query)
        
        # Prepare filter
        where_filter = {}
        if document_id is not None:
            where_filter = {"document_id": document_id}
            
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter if where_filter else None
        )
        
        # Format the query results
        formatted_results = []
        if not results or not results["ids"] or not results["ids"][0]:
            return formatted_results

        for idx in range(len(results["ids"][0])):
            metadata = results["metadatas"][0][idx]
            
            # Decode pages list
            pages = []
            if "pages_json" in metadata:
                try:
                    pages = json.loads(metadata["pages_json"])
                except Exception:
                    pass
                    
            formatted_results.append({
                "chunk_id": results["ids"][0][idx],
                "text": results["documents"][0][idx],
                "document_id": metadata["document_id"],
                "chunk_index": metadata["chunk_index"],
                "page_label": metadata.get("page_label", ""),
                "pages": pages,
                "distance": results["distances"][0][idx] if "distances" in results else 0.0
            })
            
        return formatted_results

    def delete_document_chunks(self, document_id: int):
        """Deletes all chunks associated with a specific document ID."""
        self.collection.delete(
            where={"document_id": document_id}
        )
