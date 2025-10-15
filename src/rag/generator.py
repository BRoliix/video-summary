"""RAG generation component with advanced prompting."""

import torch
from typing import List, Dict, Any, Optional
from transformers import AutoTokenizer, AutoModelForCausalLM, GenerationConfig
from ..core.base import BaseModel, GenerationConfig as BaseGenConfig
from ..core.logging import LoggerMixin
from .retriever import RetrievalResult

class RAGGenerator(BaseModel):
    """Generator component for RAG system with advanced prompting strategies."""
    
    def __init__(self, 
                 model_name: str = "microsoft/DialoGPT-medium",
                 device: str = "auto"):
        super().__init__({"model_name": model_name, "device": device})
        self.model_name = model_name
        self.device_str = device
        
    def load(self) -> None:
        """Load the generation model and tokenizer."""
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
        self.model = AutoModelForCausalLM.from_pretrained(
            self.model_name,
            torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
            device_map=self.device_str if self.device_str != "auto" else None
        )
        
        # Add padding token if not present
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token
        
        self.logger.info(f"Loaded model {self.model_name}")
    
    def create_rag_prompt(self, 
                         query: str, 
                         retrieved_docs: List[RetrievalResult],
                         system_prompt: str = None) -> str:
        """Create a sophisticated RAG prompt with retrieved context."""
        
        default_system = """You are an AI assistant that provides accurate, helpful responses based on the given context. 
Use the retrieved information to answer questions, but also apply your knowledge to provide comprehensive answers.
If the context doesn't contain relevant information, say so clearly."""
        
        system = system_prompt or default_system
        
        # Format retrieved documents
        context_parts = []
        for i, result in enumerate(retrieved_docs, 1):
            doc = result.document
            context_parts.append(
                f"Document {i} (relevance: {result.score:.3f}):\n"
                f"Content: {doc.content}\n"
                f"Metadata: {doc.metadata}\n"
            )
        
        context = "\n".join(context_parts)
        
        prompt = f"""System: {system}

Retrieved Context:
{context}

User Question: {query}

Please provide a comprehensive answer based on the retrieved context above."""
        
        return prompt
    
    def generate(self, 
                prompt: str, 
                generation_config: Optional[BaseGenConfig] = None) -> str:
        """Generate response using the model."""
        if not self.model or not self.tokenizer:
            raise ValueError("Model not loaded. Call load() first.")
        
        gen_config = generation_config or BaseGenConfig()
        
        # Tokenize input
        inputs = self.tokenizer(
            prompt, 
            return_tensors="pt", 
            padding=True, 
            truncation=True,
            max_length=gen_config.max_length
        )
        
        # Move to device
        inputs = {k: v.to(self.model.device) for k, v in inputs.items()}
        
        # Generate
        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_length=gen_config.max_length,
                temperature=gen_config.temperature,
                top_p=gen_config.top_p,
                top_k=gen_config.top_k,
                repetition_penalty=gen_config.repetition_penalty,
                do_sample=gen_config.do_sample,
                pad_token_id=self.tokenizer.pad_token_id,
                eos_token_id=self.tokenizer.eos_token_id
            )
        
        # Decode response
        response = self.tokenizer.decode(
            outputs[0][inputs['input_ids'].shape[1]:], 
            skip_special_tokens=True
        )
        
        return response.strip()
    
    def generate_with_context(self,
                            query: str,
                            retrieved_docs: List[RetrievalResult],
                            system_prompt: str = None,
                            generation_config: Optional[BaseGenConfig] = None) -> str:
        """Generate response using RAG context."""
        prompt = self.create_rag_prompt(query, retrieved_docs, system_prompt)
        return self.generate(prompt, generation_config)
    
    def encode(self, text: str) -> torch.Tensor:
        """Encode text to embeddings (using last hidden state)."""
        if not self.model or not self.tokenizer:
            raise ValueError("Model not loaded. Call load() first.")
        
        inputs = self.tokenizer(
            text, 
            return_tensors="pt", 
            padding=True, 
            truncation=True
        )
        
        inputs = {k: v.to(self.model.device) for k, v in inputs.items()}
        
        with torch.no_grad():
            outputs = self.model(**inputs, output_hidden_states=True)
            
        # Use the last hidden state of the last token
        last_hidden = outputs.hidden_states[-1]
        embeddings = last_hidden[:, -1, :]  # Last token
        
        return embeddings