"""
FastAPI 依赖注入
面试点：如何使用依赖注入管理资源？→ 单例模式、生命周期管理
"""

from functools import lru_cache
from typing import Generator

from core.vector_store import SecondBrainStore
from core.rag_pipeline import SecondBrainRAG


@lru_cache()
def get_vector_store() -> SecondBrainStore:
    """
    向量存储单例
    """
    return SecondBrainStore()


@lru_cache()
def get_rag_pipeline() -> SecondBrainRAG:
    """
    RAG Pipeline 单例
    """
    return SecondBrainRAG()


def get_db() -> Generator[SecondBrainStore, None, None]:
    """
    数据库依赖（可用于事务管理）
    """
    db = get_vector_store()
    try:
        yield db
    finally:
        pass  # Qdrant 不需要显式关闭