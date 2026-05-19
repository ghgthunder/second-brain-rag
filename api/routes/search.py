"""
搜索路由
"""

from fastapi import APIRouter, Query
from api.models.schemas import SearchResponse, DocumentInfo
from app.dependencies import get_vector_store

router = APIRouter()


@router.get("/", response_model=SearchResponse)
async def search(
        q: str = Query(..., description="搜索关键词"),
        k: int = Query(default=5, ge=1, le=20, description="返回数量")
):
    """
    纯检索接口（用于调试）
    """
    store = get_vector_store()
    docs = store.hybrid_search(q, k=k)

    results = [
        DocumentInfo(
            content=d.page_content[:200] + "..." if len(d.page_content) > 200 else d.page_content,
            source=d.metadata.get("filename", "未知"),
            score=d.metadata.get("score"),
            metadata=d.metadata
        )
        for d in docs
    ]

    return SearchResponse(query=q, results=results)


@router.get("/vector")
async def vector_search(
        q: str = Query(..., description="搜索关键词"),
        k: int = Query(default=5, ge=1, le=20)
):
    """
    仅向量检索
    """
    store = get_vector_store()
    docs = store.search(q, k=k)

    return {
        "query": q,
        "results": [
            {
                "content": d.page_content[:200],
                "score": d.metadata.get("score"),
                "source": d.metadata.get("filename")
            }
            for d in docs
        ]
    }