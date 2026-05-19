"""
检索器模块
面试点：如何优化检索质量？→ 多路召回、重排序、查询扩展
"""

from typing import List, Optional
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from pydantic import Field

from core.vector_store import SecondBrainStore
from core.config import get_settings


class HybridRetriever(BaseRetriever):
    """
    混合检索器（向量 + 关键词）
    面试亮点：继承 LangChain BaseRetriever，符合接口规范
    """

    store: SecondBrainStore = Field(default=None)
    top_k: int = Field(default=10)

    class Config:
        arbitrary_types_allowed = True

    def __init__(self, store: SecondBrainStore, top_k: int = 10):
        super().__init__()
        self.store = store
        self.top_k = top_k

    def _get_relevant_documents(self, query: str) -> List[Document]:
        """同步检索"""
        return self.store.hybrid_search(query, k=self.top_k)

    async def _aget_relevant_documents(self, query: str) -> List[Document]:
        """异步检索"""
        # Qdrant 客户端支持异步，这里简化处理
        return self._get_relevant_documents(query)


class MultiQueryRetriever:
    """
    多查询检索器
    面试点：如何处理查询表述多样性？→ 生成多个查询变体
    """

    def __init__(self, base_retriever: HybridRetriever, llm=None):
        self.retriever = base_retriever
        self.llm = llm

    def retrieve(self, query: str) -> List[Document]:
        """
        生成多个查询变体，合并结果
        """
        if not self.llm:
            return self.retriever._get_relevant_documents(query)

        # 生成查询变体
        prompt = f"""
为以下问题生成3个不同的查询表述，用换行分隔：

问题：{query}

查询变体：
"""
        variations_text = self.llm.invoke(prompt)
        variations = [q.strip() for q in variations_text.split("\n") if q.strip()]
        variations.append(query)  # 包含原始查询

        # 去重合并结果
        all_docs = []
        seen_ids = set()

        for var in variations:
            docs = self.retriever._get_relevant_documents(var)
            for doc in docs:
                doc_id = doc.metadata.get("id", hash(doc.page_content))
                if doc_id not in seen_ids:
                    seen_ids.add(doc_id)
                    all_docs.append(doc)

        # 按原始分数排序
        all_docs.sort(
            key=lambda x: x.metadata.get("score", 0),
            reverse=True
        )

        return all_docs[:self.retriever.top_k]