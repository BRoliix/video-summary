"""Custom attention mechanisms for advanced transformer architectures."""

import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import Optional, Tuple
import math

class MultiHeadAttention(nn.Module):
    """Enhanced multi-head attention with optional relative positional encoding."""
    
    def __init__(self,
                 d_model: int,
                 num_heads: int,
                 dropout: float = 0.1,
                 use_relative_pos: bool = False,
                 max_relative_position: int = 128):
        super().__init__()
        
        assert d_model % num_heads == 0
        
        self.d_model = d_model
        self.num_heads = num_heads
        self.head_dim = d_model // num_heads
        self.scale = math.sqrt(self.head_dim)
        
        self.q_proj = nn.Linear(d_model, d_model)
        self.k_proj = nn.Linear(d_model, d_model)
        self.v_proj = nn.Linear(d_model, d_model)
        self.out_proj = nn.Linear(d_model, d_model)
        
        self.dropout = nn.Dropout(dropout)
        
        # Relative positional encoding
        self.use_relative_pos = use_relative_pos
        if use_relative_pos:
            self.max_relative_position = max_relative_position
            self.relative_position_k = nn.Embedding(
                2 * max_relative_position + 1, self.head_dim
            )
            self.relative_position_v = nn.Embedding(
                2 * max_relative_position + 1, self.head_dim
            )
    
    def get_relative_positions(self, seq_len: int) -> torch.Tensor:
        """Generate relative position matrix."""
        positions = torch.arange(seq_len, dtype=torch.long)
        relative_positions = positions[:, None] - positions[None, :]
        relative_positions = torch.clamp(
            relative_positions,
            -self.max_relative_position,
            self.max_relative_position
        ) + self.max_relative_position
        return relative_positions
    
    def forward(self,
                query: torch.Tensor,
                key: torch.Tensor,
                value: torch.Tensor,
                attention_mask: Optional[torch.Tensor] = None,
                key_padding_mask: Optional[torch.Tensor] = None) -> Tuple[torch.Tensor, torch.Tensor]:
        
        batch_size, seq_len, _ = query.size()
        
        # Linear projections
        q = self.q_proj(query)
        k = self.k_proj(key)
        v = self.v_proj(value)
        
        # Reshape for multi-head attention
        q = q.view(batch_size, seq_len, self.num_heads, self.head_dim).transpose(1, 2)
        k = k.view(batch_size, -1, self.num_heads, self.head_dim).transpose(1, 2)
        v = v.view(batch_size, -1, self.num_heads, self.head_dim).transpose(1, 2)
        
        # Attention scores
        scores = torch.matmul(q, k.transpose(-2, -1)) / self.scale
        
        # Add relative positional encoding
        if self.use_relative_pos:
            relative_positions = self.get_relative_positions(seq_len).to(query.device)
            relative_k = self.relative_position_k(relative_positions)
            
            # Add relative position to scores
            relative_scores = torch.einsum('bhqd,qkd->bhqk', q, relative_k)
            scores = scores + relative_scores / self.scale
        
        # Apply masks
        if attention_mask is not None:
            scores = scores.masked_fill(attention_mask == 0, -1e9)
        
        if key_padding_mask is not None:
            scores = scores.masked_fill(
                key_padding_mask.unsqueeze(1).unsqueeze(2), -1e9
            )
        
        # Attention weights
        attn_weights = F.softmax(scores, dim=-1)
        attn_weights = self.dropout(attn_weights)
        
        # Apply attention to values
        context = torch.matmul(attn_weights, v)
        
        # Add relative positional encoding to values
        if self.use_relative_pos:
            relative_v = self.relative_position_v(relative_positions)
            relative_context = torch.einsum('bhqk,qkd->bhqd', attn_weights, relative_v)
            context = context + relative_context
        
        # Reshape and project output
        context = context.transpose(1, 2).contiguous().view(
            batch_size, seq_len, self.d_model
        )
        output = self.out_proj(context)
        
        return output, attn_weights.mean(dim=1)  # Average over heads

class SparseAttention(nn.Module):
    """Sparse attention mechanism for efficient long sequence processing."""
    
    def __init__(self,
                 d_model: int,
                 num_heads: int,
                 block_size: int = 64,
                 num_random_blocks: int = 3,
                 dropout: float = 0.1):
        super().__init__()
        
        self.d_model = d_model
        self.num_heads = num_heads
        self.head_dim = d_model // num_heads
        self.scale = math.sqrt(self.head_dim)
        self.block_size = block_size
        self.num_random_blocks = num_random_blocks
        
        self.q_proj = nn.Linear(d_model, d_model)
        self.k_proj = nn.Linear(d_model, d_model)
        self.v_proj = nn.Linear(d_model, d_model)
        self.out_proj = nn.Linear(d_model, d_model)
        
        self.dropout = nn.Dropout(dropout)
    
    def create_sparse_mask(self, seq_len: int, device: torch.device) -> torch.Tensor:
        """Create sparse attention mask with local and random patterns."""
        mask = torch.zeros(seq_len, seq_len, device=device, dtype=torch.bool)
        
        # Local attention (diagonal blocks)
        for i in range(0, seq_len, self.block_size):
            end_i = min(i + self.block_size, seq_len)
            mask[i:end_i, i:end_i] = True
        
        # Random attention blocks
        num_blocks = seq_len // self.block_size
        for _ in range(self.num_random_blocks):
            # Random block selection
            rand_i = torch.randint(0, num_blocks, (1,)).item()
            rand_j = torch.randint(0, num_blocks, (1,)).item()
            
            start_i, end_i = rand_i * self.block_size, min((rand_i + 1) * self.block_size, seq_len)
            start_j, end_j = rand_j * self.block_size, min((rand_j + 1) * self.block_size, seq_len)
            
            mask[start_i:end_i, start_j:end_j] = True
        
        return mask
    
    def forward(self,
                query: torch.Tensor,
                key: torch.Tensor,
                value: torch.Tensor,
                attention_mask: Optional[torch.Tensor] = None) -> Tuple[torch.Tensor, torch.Tensor]:
        
        batch_size, seq_len, _ = query.size()
        
        # Linear projections
        q = self.q_proj(query)
        k = self.k_proj(key)
        v = self.v_proj(value)
        
        # Reshape for multi-head attention
        q = q.view(batch_size, seq_len, self.num_heads, self.head_dim).transpose(1, 2)
        k = k.view(batch_size, seq_len, self.num_heads, self.head_dim).transpose(1, 2)
        v = v.view(batch_size, seq_len, self.num_heads, self.head_dim).transpose(1, 2)
        
        # Create sparse attention mask
        sparse_mask = self.create_sparse_mask(seq_len, query.device)
        
        # Attention scores
        scores = torch.matmul(q, k.transpose(-2, -1)) / self.scale
        
        # Apply sparse mask
        scores = scores.masked_fill(~sparse_mask.unsqueeze(0).unsqueeze(0), -1e9)
        
        # Apply additional attention mask if provided
        if attention_mask is not None:
            scores = scores.masked_fill(attention_mask == 0, -1e9)
        
        # Attention weights
        attn_weights = F.softmax(scores, dim=-1)
        attn_weights = self.dropout(attn_weights)
        
        # Apply attention to values
        context = torch.matmul(attn_weights, v)
        
        # Reshape and project output
        context = context.transpose(1, 2).contiguous().view(
            batch_size, seq_len, self.d_model
        )
        output = self.out_proj(context)
        
        return output, attn_weights.mean(dim=1)

class CrossModalAttention(nn.Module):
    """Cross-modal attention for multi-modal transformers."""
    
    def __init__(self,
                 d_model: int,
                 num_heads: int,
                 dropout: float = 0.1):
        super().__init__()
        
        self.d_model = d_model
        self.num_heads = num_heads
        self.head_dim = d_model // num_heads
        self.scale = math.sqrt(self.head_dim)
        
        # Separate projections for different modalities
        self.text_q_proj = nn.Linear(d_model, d_model)
        self.vision_k_proj = nn.Linear(d_model, d_model)
        self.vision_v_proj = nn.Linear(d_model, d_model)
        
        self.out_proj = nn.Linear(d_model, d_model)
        self.dropout = nn.Dropout(dropout)
        
        # Cross-modal fusion
        self.fusion_layer = nn.Sequential(
            nn.Linear(2 * d_model, d_model),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(d_model, d_model)
        )
    
    def forward(self,
                text_features: torch.Tensor,
                vision_features: torch.Tensor,
                attention_mask: Optional[torch.Tensor] = None) -> torch.Tensor:
        
        batch_size, text_len, _ = text_features.size()
        _, vision_len, _ = vision_features.size()
        
        # Project features
        q = self.text_q_proj(text_features)  # Query from text
        k = self.vision_k_proj(vision_features)  # Key from vision
        v = self.vision_v_proj(vision_features)  # Value from vision
        
        # Reshape for multi-head attention
        q = q.view(batch_size, text_len, self.num_heads, self.head_dim).transpose(1, 2)
        k = k.view(batch_size, vision_len, self.num_heads, self.head_dim).transpose(1, 2)
        v = v.view(batch_size, vision_len, self.num_heads, self.head_dim).transpose(1, 2)
        
        # Cross-modal attention scores
        scores = torch.matmul(q, k.transpose(-2, -1)) / self.scale
        
        # Apply mask if provided
        if attention_mask is not None:
            scores = scores.masked_fill(attention_mask == 0, -1e9)
        
        # Attention weights
        attn_weights = F.softmax(scores, dim=-1)
        attn_weights = self.dropout(attn_weights)
        
        # Apply attention to vision values
        context = torch.matmul(attn_weights, v)
        
        # Reshape output
        context = context.transpose(1, 2).contiguous().view(
            batch_size, text_len, self.d_model
        )
        
        # Cross-modal fusion
        fused_features = torch.cat([text_features, context], dim=-1)
        output = self.fusion_layer(fused_features)
        
        return output