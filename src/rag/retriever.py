"""Advanced retrieval systems for RAG."""

import numpy as np
import torch
from typing import List, Dict, Any, Optional, Union
from dataclasses import dataclass
from sentence_transformers import SentenceTransformer
import chromadb
import faiss
from ..core.base import BaseModel
from ..core.logging import LoggerMixin

@dataclass
class Document:
    """Document structure for RAG system."""
    id: str
    content: str
    metadata: Dict[str, Any]
    embedding: Optional[np.ndarray] = None
    modality: str = "text"  # text, image, code, etc.

@dataclass
class RetrievalResult:
    """Result from retrieval operation."""
    document: Document
    score: float
    explanation: str = ""

class VectorRetriever(LoggerMixin):
    """Vector-based document retriever using embeddings."""
    
    def __init__(self, 
                 embedding_model: str = "all-MiniLM-L6-v2",
                 vector_db: str = "chroma",
                 collection_name: str = "documents"):
        self.embedding_model_name = embedding_model
        self.embedding_model = SentenceTransformer(embedding_model)
        self.vector_db_type = vector_db
        self.collection_name = collection_name
        
        # Initialize vector database
        if vector_db == "chroma":
            self.client = chromadb.Client()
            self.collection = self.client.create_collection(
                name=collection_name,
                get_or_create=True
            )
        elif vector_db == "faiss":
            self.index = None
            self.documents = []
        else:
            raise ValueError(f"Unsupported vector database: {vector_db}")
    
    def embed_text(self, text: str) -> np.ndarray:
        """Generate embedding for text."""
        return self.embedding_model.encode(text, convert_to_numpy=True)
    
    def add_documents(self, documents: List[Document]) -> None:
        """Add documents to the vector database."""
        if self.vector_db_type == "chroma":
            embeddings = []
            texts = []
            metadatas = []
            ids = []
            
            for doc in documents:
                if doc.embedding is None:
                    doc.embedding = self.embed_text(doc.content)
                
                embeddings.append(doc.embedding.tolist())
                texts.append(doc.content)
                metadatas.append(doc.metadata)
                ids.append(doc.id)
            
            self.collection.add(
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas,
                ids=ids
            )
            
        elif self.vector_db_type == "faiss":
            # Initialize FAISS index if needed
            if self.index is None:
                embedding_dim = len(documents[0].embedding or self.embed_text(documents[0].content))
                self.index = faiss.IndexFlatIP(embedding_dim)  # Inner product for similarity
            
            embeddings = []
            for doc in documents:
                if doc.embedding is None:
                    doc.embedding = self.embed_text(doc.content)
                embeddings.append(doc.embedding)
                self.documents.append(doc)
            
            embeddings_array = np.vstack(embeddings).astype('float32')
            # Normalize for cosine similarity
            faiss.normalize_L2(embeddings_array)
            self.index.add(embeddings_array)
        
        self.logger.info(f"Added {len(documents)} documents to vector database")
    
    def retrieve(self, 
                query: str, 
                top_k: int = 5,
                filter_metadata: Optional[Dict[str, Any]] = None) -> List[RetrievalResult]:
        """Retrieve relevant documents for a query."""
        query_embedding = self.embed_text(query)
        
        if self.vector_db_type == "chroma":
            results = self.collection.query(
                query_embeddings=[query_embedding.tolist()],
                n_results=top_k,
                where=filter_metadata
            )
            
            retrieval_results = []
            for i, (doc_id, content, metadata, distance) in enumerate(zip(
                results['ids'][0],
                results['documents'][0], 
                results['metadatas'][0],
                results['distances'][0]
            )):
                doc = Document(
                    id=doc_id,
                    content=content,
                    metadata=metadata
                )
                score = 1.0 - distance  # Convert distance to similarity
                retrieval_results.append(RetrievalResult(
                    document=doc,
                    score=score,
                    explanation=f"Semantic similarity: {score:.3f}"
                ))
            
        elif self.vector_db_type == "faiss":
            query_vector = query_embedding.reshape(1, -1).astype('float32')
            faiss.normalize_L2(query_vector)
            
            scores, indices = self.index.search(query_vector, top_k)
            
            retrieval_results = []
            for score, idx in zip(scores[0], indices[0]):
                if idx >= 0:  # Valid index
                    doc = self.documents[idx]
                    retrieval_results.append(RetrievalResult(
                        document=doc,
                        score=float(score),
                        explanation=f"Vector similarity: {score:.3f}"
                    ))
        
        return retrieval_results

class HybridRetriever(VectorRetriever):
    """Hybrid retriever combining vector search with keyword search."""
    
    def __init__(self, 
                 embedding_model: str = "all-MiniLM-L6-v2",
                 vector_db: str = "chroma",
                 collection_name: str = "documents",
                 alpha: float = 0.7):  # Weight for vector vs keyword search
        super().__init__(embedding_model, vector_db, collection_name)
        self.alpha = alpha
        self.keyword_index = {}  # Simple keyword index
    
    def build_keyword_index(self, documents: List[Document]) -> None:
        """Build keyword index for BM25-style retrieval."""
        for doc in documents:
            words = doc.content.lower().split()
            for word in words:
                if word not in self.keyword_index:
                    self.keyword_index[word] = []
                self.keyword_index[word].append(doc.id)
    
    def keyword_search(self, query: str, top_k: int = 10) -> List[RetrievalResult]:
        """Simple keyword-based search."""
        query_words = query.lower().split()
        doc_scores = {}
        
        for word in query_words:
            if word in self.keyword_index:
                for doc_id in self.keyword_index[word]:
                    doc_scores[doc_id] = doc_scores.get(doc_id, 0) + 1
        
        # Sort by score
        sorted_docs = sorted(doc_scores.items(), key=lambda x: x[1], reverse=True)
        
        # Convert to RetrievalResult format (simplified)
        results = []
        for doc_id, score in sorted_docs[:top_k]:
            # Find document by ID (simplified lookup)
            doc = Document(id=doc_id, content="", metadata={})
            results.append(RetrievalResult(
                document=doc,
                score=score,
                explanation=f"Keyword matches: {score}"
            ))
        
        return results
    
    def retrieve(self, 
                query: str, 
                top_k: int = 5,
                filter_metadata: Optional[Dict[str, Any]] = None) -> List[RetrievalResult]:
        """Hybrid retrieval combining vector and keyword search."""
        # Get vector search results
        vector_results = super().retrieve(query, top_k * 2, filter_metadata)
        
        # Get keyword search results
        keyword_results = self.keyword_search(query, top_k * 2)
        
        # Combine results with weighted scoring
        combined_scores = {}
        
        # Add vector scores
        for result in vector_results:
            combined_scores[result.document.id] = self.alpha * result.score
        
        # Add keyword scores
        for result in keyword_results:
            doc_id = result.document.id
            if doc_id in combined_scores:
                combined_scores[doc_id] += (1 - self.alpha) * result.score
            else:
                combined_scores[doc_id] = (1 - self.alpha) * result.score
        
        # Sort by combined score
        sorted_results = sorted(combined_scores.items(), key=lambda x: x[1], reverse=True)
        
        # Return top results
        final_results = []
        for doc_id, score in sorted_results[:top_k]:
            # Find the original document
            doc = None
            for result in vector_results + keyword_results:
                if result.document.id == doc_id:
                    doc = result.document
                    break
            
            if doc:
                final_results.append(RetrievalResult(
                    document=doc,
                    score=score,
                    explanation=f"Hybrid score: {score:.3f}"
                ))
        
        return final_results