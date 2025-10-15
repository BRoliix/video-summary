"""
Advanced Multi-Modal Generative AI System

This package provides a comprehensive framework for building sophisticated AI applications
including multi-modal RAG systems, custom transformer architectures, fine-tuning
pipelines, and intelligent agents.
"""

__version__ = "0.1.0"
__author__ = "Gen AI Developer"

from .core.config import Config
from .core.logging import get_logger

__all__ = ["Config", "get_logger"]