"""Base classes for models and agents."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass
import torch
from torch import nn
from .logging import LoggerMixin

@dataclass
class GenerationConfig:
    """Configuration for text generation."""
    max_length: int = 512
    temperature: float = 0.7
    top_p: float = 0.9
    top_k: int = 50
    repetition_penalty: float = 1.1
    do_sample: bool = True

class BaseModel(ABC, LoggerMixin):
    """Base class for all AI models."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.model = None
        self.tokenizer = None
        
    @abstractmethod
    def load(self) -> None:
        """Load the model and tokenizer."""
        pass
    
    @abstractmethod
    def generate(self, 
                prompt: str, 
                generation_config: Optional[GenerationConfig] = None) -> str:
        """Generate text from a prompt."""
        pass
    
    @abstractmethod
    def encode(self, text: str) -> torch.Tensor:
        """Encode text to embeddings."""
        pass
    
    def save(self, path: str) -> None:
        """Save model to disk."""
        if self.model and hasattr(self.model, 'save_pretrained'):
            self.model.save_pretrained(path)
            if self.tokenizer:
                self.tokenizer.save_pretrained(path)
            self.logger.info(f"Model saved to {path}")
    
    def device(self) -> torch.device:
        """Get the device the model is on."""
        if self.model and hasattr(self.model, 'device'):
            return self.model.device
        return torch.device('cpu')

@dataclass
class Memory:
    """Memory structure for agents."""
    episodic: List[Dict[str, Any]]
    semantic: Dict[str, Any]
    working: Dict[str, Any]

class BaseAgent(ABC, LoggerMixin):
    """Base class for AI agents."""
    
    def __init__(self, 
                 name: str, 
                 model: BaseModel,
                 memory: Optional[Memory] = None):
        self.name = name
        self.model = model
        self.memory = memory or Memory(episodic=[], semantic={}, working={})
        self.tools = {}
        
    @abstractmethod
    def plan(self, query: str) -> List[Dict[str, Any]]:
        """Plan actions for a given query."""
        pass
    
    @abstractmethod
    def act(self, action: Dict[str, Any]) -> Any:
        """Execute an action."""
        pass
    
    @abstractmethod
    def reflect(self, 
               query: str, 
               actions: List[Dict[str, Any]], 
               results: List[Any]) -> str:
        """Reflect on actions and generate response."""
        pass
    
    def add_tool(self, name: str, func: callable, description: str) -> None:
        """Add a tool to the agent."""
        self.tools[name] = {
            'function': func,
            'description': description
        }
        self.logger.info(f"Added tool: {name}")
    
    def use_tool(self, tool_name: str, *args, **kwargs) -> Any:
        """Use a registered tool."""
        if tool_name not in self.tools:
            raise ValueError(f"Tool {tool_name} not found")
        
        try:
            return self.tools[tool_name]['function'](*args, **kwargs)
        except Exception as e:
            self.logger.error(f"Error using tool {tool_name}: {e}")
            raise
    
    def update_memory(self, 
                     memory_type: str, 
                     key: str, 
                     value: Any) -> None:
        """Update agent memory."""
        if memory_type == "episodic":
            self.memory.episodic.append({
                'key': key,
                'value': value,
                'timestamp': torch.tensor(0)  # Placeholder
            })
        elif memory_type == "semantic":
            self.memory.semantic[key] = value
        elif memory_type == "working":
            self.memory.working[key] = value
        else:
            raise ValueError(f"Invalid memory type: {memory_type}")

class CustomTransformerLayer(nn.Module):
    """Custom transformer layer with advanced attention mechanisms."""
    
    def __init__(self, 
                 d_model: int, 
                 nhead: int, 
                 dim_feedforward: int = 2048,
                 dropout: float = 0.1):
        super().__init__()
        self.d_model = d_model
        self.nhead = nhead
        
        # Multi-scale attention
        self.attention = nn.MultiheadAttention(d_model, nhead, dropout=dropout)
        self.norm1 = nn.LayerNorm(d_model)
        
        # Feed-forward network
        self.ffn = nn.Sequential(
            nn.Linear(d_model, dim_feedforward),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(dim_feedforward, d_model),
            nn.Dropout(dropout)
        )
        self.norm2 = nn.LayerNorm(d_model)
        
    def forward(self, x: torch.Tensor, mask: Optional[torch.Tensor] = None) -> torch.Tensor:
        # Attention with residual connection
        attn_output, _ = self.attention(x, x, x, attn_mask=mask)
        x = self.norm1(x + attn_output)
        
        # Feed-forward with residual connection
        ffn_output = self.ffn(x)
        x = self.norm2(x + ffn_output)
        
        return x