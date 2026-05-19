from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Optional


class Settings(BaseSettings):
    # Ollama
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:7b"

    # Xinference (Embedding)
    XINFERENCE_BASE_URL: str = "http://localhost:9997/v1"
    EMBEDDING_MODEL: str = "bge-m3"
    EMBEDDING_DIM: int = 1024  # BGE-M3 维度

    # Qdrant
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333
    QDRANT_COLLECTION: str = "second_brain"

    # 文本分块
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 50

    # 检索
    TOP_K: int = 8
    RERANK_TOP_K: int = 5
    SCORE_THRESHOLD: float = 0.5

    # 文件监控
    WATCH_DIRS: list[str] = []  # 监控的目录
    SUPPORTED_EXTENSIONS: tuple = (".md", ".pdf", ".txt", ".html", ".docx")

    class Config:
        env_file = ".env"


@lru_cache()
def get_settings() -> Settings:
    return Settings()