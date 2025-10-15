"""Complete multi-modal RAG pipeline."""

import asyncio
from typing import List, Dict, Any, Optional, Union
from pathlib import Path
import json
from ..core.base import BaseModel, GenerationConfig
from ..core.logging import LoggerMixin
from .retriever import VectorRetriever, HybridRetriever, Document, RetrievalResult
from .generator import RAGGenerator

class MultiModalRAG(LoggerMixin):
    """Complete multi-modal RAG system with advanced capabilities."""
    
    def __init__(self,
                 retriever_type: str = "hybrid",
                 generator_model: str = "microsoft/DialoGPT-medium",
                 embedding_model: str = "all-MiniLM-L6-v2",
                 vector_db: str = "chroma",
                 config: Dict[str, Any] = None):
        
        self.config = config or {}
        
        # Initialize retriever
        if retriever_type == "vector":
            self.retriever = VectorRetriever(
                embedding_model=embedding_model,
                vector_db=vector_db
            )
        elif retriever_type == "hybrid":
            self.retriever = HybridRetriever(
                embedding_model=embedding_model,
                vector_db=vector_db,
                alpha=self.config.get("hybrid_alpha", 0.7)
            )
        else:
            raise ValueError(f"Unknown retriever type: {retriever_type}")
        
        # Initialize generator
        self.generator = RAGGenerator(
            model_name=generator_model,
            device=self.config.get("device", "auto")
        )
        
        # Document processing pipeline
        self.document_processors = {}
        self._setup_processors()
    
    def _setup_processors(self):
        """Setup document processors for different modalities."""
        
        def process_text(content: str, metadata: Dict[str, Any]) -> List[Document]:
            """Process text documents."""
            # Simple chunking strategy
            chunk_size = self.config.get("chunk_size", 512)
            chunks = []
            
            for i in range(0, len(content), chunk_size):
                chunk = content[i:i + chunk_size]
                doc_id = f"{metadata.get('source', 'unknown')}_{i}"
                
                chunks.append(Document(
                    id=doc_id,
                    content=chunk,
                    metadata={**metadata, "chunk_index": i // chunk_size},
                    modality="text"
                ))
            
            return chunks
        
        def process_code(content: str, metadata: Dict[str, Any]) -> List[Document]:
            """Process code documents with function-level chunking."""
            # Simple function-based chunking (can be enhanced)
            functions = []
            current_function = []
            
            for line in content.split('\n'):
                if line.strip().startswith(('def ', 'class ', 'function ')):
                    if current_function:
                        functions.append('\n'.join(current_function))
                    current_function = [line]
                else:
                    current_function.append(line)
            
            if current_function:
                functions.append('\n'.join(current_function))
            
            chunks = []
            for i, func_code in enumerate(functions):
                doc_id = f"{metadata.get('source', 'unknown')}_func_{i}"
                chunks.append(Document(
                    id=doc_id,
                    content=func_code,
                    metadata={**metadata, "function_index": i},
                    modality="code"
                ))
            
            return chunks
        
        self.document_processors = {
            "text": process_text,
            "code": process_code,
            "markdown": process_text,  # Use text processor for markdown
        }
    
    def load_models(self):
        """Load all models."""
        self.generator.load()
        self.logger.info("RAG system loaded successfully")
    
    def add_documents_from_files(self, file_paths: List[str]) -> None:
        """Add documents from file paths."""
        all_documents = []
        
        for file_path in file_paths:
            path = Path(file_path)
            
            if not path.exists():
                self.logger.warning(f"File not found: {file_path}")
                continue
            
            # Determine file type
            file_extension = path.suffix.lower()
            modality = "text"
            
            if file_extension in [".py", ".js", ".ts", ".java", ".cpp", ".c"]:
                modality = "code"
            elif file_extension in [".md", ".txt"]:
                modality = "text"
            
            # Read file content
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    content = f.read()
            except Exception as e:
                self.logger.error(f"Error reading {file_path}: {e}")
                continue
            
            # Process document
            metadata = {
                "source": str(path),
                "file_type": file_extension,
                "modality": modality
            }
            
            processor = self.document_processors.get(modality, self.document_processors["text"])
            documents = processor(content, metadata)
            all_documents.extend(documents)
        
        # Add to retriever
        if all_documents:
            self.retriever.add_documents(all_documents)
            
            # Build keyword index for hybrid retriever
            if hasattr(self.retriever, 'build_keyword_index'):
                self.retriever.build_keyword_index(all_documents)
        
        self.logger.info(f"Added {len(all_documents)} document chunks from {len(file_paths)} files")
    
    def add_documents(self, documents: List[Document]) -> None:
        """Add documents directly."""
        self.retriever.add_documents(documents)
        
        if hasattr(self.retriever, 'build_keyword_index'):
            self.retriever.build_keyword_index(documents)
    
    def query(self, 
             question: str,
             top_k: int = 5,
             system_prompt: str = None,
             generation_config: Optional[GenerationConfig] = None,
             include_metadata: bool = True) -> Dict[str, Any]:
        """Query the RAG system."""
        
        # Retrieve relevant documents
        retrieved_docs = self.retriever.retrieve(question, top_k)
        
        # Generate response
        response = self.generator.generate_with_context(
            query=question,
            retrieved_docs=retrieved_docs,
            system_prompt=system_prompt,
            generation_config=generation_config
        )
        
        # Prepare result
        result = {
            "query": question,
            "response": response,
            "retrieved_documents": len(retrieved_docs)
        }
        
        if include_metadata:
            result["retrieval_details"] = [
                {
                    "document_id": doc.document.id,
                    "content_preview": doc.document.content[:200] + "...",
                    "score": doc.score,
                    "metadata": doc.document.metadata
                }
                for doc in retrieved_docs
            ]
        
        return result
    
    async def query_async(self, 
                         question: str,
                         top_k: int = 5,
                         system_prompt: str = None,
                         generation_config: Optional[GenerationConfig] = None) -> Dict[str, Any]:
        """Async version of query method."""
        # Run in thread pool for CPU-intensive operations
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None, 
            self.query, 
            question, 
            top_k, 
            system_prompt, 
            generation_config
        )
        return result
    
    def batch_query(self, 
                   questions: List[str],
                   top_k: int = 5,
                   system_prompt: str = None) -> List[Dict[str, Any]]:
        """Process multiple queries in batch."""
        results = []
        
        for question in questions:
            result = self.query(
                question=question,
                top_k=top_k,
                system_prompt=system_prompt,
                include_metadata=False  # Reduce memory usage
            )
            results.append(result)
        
        return results
    
    def get_document_stats(self) -> Dict[str, Any]:
        """Get statistics about the document collection."""
        if hasattr(self.retriever, 'collection'):
            try:
                count = self.retriever.collection.count()
                return {
                    "total_documents": count,
                    "vector_db": self.retriever.vector_db_type,
                    "embedding_model": self.retriever.embedding_model_name
                }
            except:
                return {"error": "Could not retrieve stats"}
        
        return {
            "vector_db": self.retriever.vector_db_type,
            "embedding_model": self.retriever.embedding_model_name
        }
    
    def save_configuration(self, config_path: str) -> None:
        """Save RAG configuration to file."""
        config = {
            "retriever_type": type(self.retriever).__name__,
            "generator_model": self.generator.model_name,
            "embedding_model": self.retriever.embedding_model_name,
            "vector_db": self.retriever.vector_db_type,
            "config": self.config
        }
        
        with open(config_path, 'w') as f:
            json.dump(config, f, indent=2)
        
        self.logger.info(f"Configuration saved to {config_path}")
    
    @classmethod
    def from_configuration(cls, config_path: str) -> "MultiModalRAG":
        """Load RAG system from configuration file."""
        with open(config_path, 'r') as f:
            config = json.load(f)
        
        return cls(
            retriever_type="hybrid" if "Hybrid" in config["retriever_type"] else "vector",
            generator_model=config["generator_model"],
            embedding_model=config["embedding_model"],
            vector_db=config["vector_db"],
            config=config["config"]
        )