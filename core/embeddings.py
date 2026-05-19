"""
Embedding 封装：支持 Xinference / Ollama / 本地模型
"""

from typing import List
from langchain_core.embeddings import Embeddings
from langchain_openai import OpenAIEmbeddings
from langchain_ollama import OllamaEmbeddings

from app.config import get_settings


class EmbeddingFactory:
    """Embedding 工厂"""

    @staticmethod
    def create(provider: str = "xinference") -> Embeddings:
        settings = get_settings()

        if provider == "xinference":
            return OpenAIEmbeddings(
                model=settings.EMBEDDING_MODEL,
                openai_api_base=settings.XINFERENCE_BASE_URL,
                openai_api_key="not-needed",
                # BGE-M3 支持多语言，不需要额外处理
            )

        elif provider == "ollama":
            return OllamaEmbeddings(
                model=settings.EMBEDDING_MODEL,
                base_url=settings.OLLAMA_BASE_URL,
            )

        else:
            raise ValueError(f"未知 provider: {provider}")