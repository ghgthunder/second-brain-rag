"""
重排序模块
面试点：为什么需要重排序？→ 粗排召回多，精排提升 TopK 质量
"""

from typing import List
from langchain_core.documents import Document
from app.config import get_settings

class Reranker:
    """
    重排序器
    实现方式：
    1. Cross-Encoder（精度高，速度慢）
    2. 轻量级规则（速度快，精度一般）
    """

    def rerank(
            self,
            query: str,
            documents: List[Document],
            top_k: int = 5
    ) -> List[Document]:
        """
        对检索结果重新排序
        """
        if len(documents) <= top_k:
            return documents

        # 计算每篇文档与查询的相关性分数
        scored_docs = []

        for doc in documents:
            score = self._calculate_score(query, doc)
            scored_docs.append((score, doc))

        # 排序并返回 TopK
        scored_docs.sort(key=lambda x: x[0], reverse=True)
        return [doc for _, doc in scored_docs[:top_k]]

    def _calculate_score(self, query: str, doc: Document) -> float:
        """
        计算相关性分数
        简单实现：基于关键词覆盖度 + 向量分数
        """
        # 基础分数
        base_score = doc.metadata.get("score", 0)

        # 关键词匹配分数
        query_terms = set(query.lower().split())
        content = doc.page_content.lower()

        if not query_terms:
            return base_score

        match_count = sum(1 for term in query_terms if term in content)
        keyword_score = match_count / len(query_terms)

        # 位置加分（关键词出现在开头更相关）
        position_bonus = 0
        for term in query_terms:
            idx = content.find(term)
            if idx != -1 and idx < 100:  # 前100字符
                position_bonus += 0.1

        # 长度惩罚（太短的片段信息量少）
        length_penalty = 1.0
        if len(doc.page_content) < 50:
            length_penalty = 0.8

        # 综合分数
        final_score = (
                              base_score * 0.5 +  # 向量相似度
                              keyword_score * 0.3 +  # 关键词匹配
                              min(position_bonus, 0.3)   # 位置加分（上限0.3）
                      ) * length_penalty

        return final_score


class CrossEncoderReranker:
    def __init__(self):
        # 使用 Xinference 的 BGE-Rerank-Large
        from langchain_openai import OpenAIEmbeddings

        settings = get_settings()
        self.client = OpenAIEmbeddings(
            model="bge-rerank-large",  # Xinference 中注册的 rerank 模型名
            openai_api_base=settings.XINFERENCE_BASE_URL,
            openai_api_key="not-needed",
        )

    def rerank(self, query: str, documents: List[Document], top_k: int = 5) -> List[Document]:
        # 调用 Xinference rerank API
        import requests

        pairs = [[query, doc.page_content] for doc in documents]

        response = requests.post(
            f"{self.client.openai_api_base}/rerank",  # 或实际的 rerank endpoint
            json={
                "model": "bge-rerank-large",
                "query": query,
                "documents": [doc.page_content for doc in documents]
            }
        )

        scores = response.json()["scores"]

        # 按分数排序
        scored_docs = list(zip(scores, documents))
        scored_docs.sort(key=lambda x: x[0], reverse=True)

        return [doc for _, doc in scored_docs[:top_k]]

# class CrossEncoderReranker(Reranker):
#     """
#     Cross-Encoder 重排序（高精度）
#     面试点：为什么比双塔模型好？→ 交互式编码，能捕捉细粒度语义
#     """
#
#     def __init__(self, model_name: str = "BAAI/bge-reranker-base"):
#         try:
#             from sentence_transformers import CrossEncoder
#             self.model = CrossEncoder(model_name)
#             self.available = True
#         except ImportError:
#             print("sentence-transformers 未安装，降级为规则重排序")
#             self.available = False
#
#     def _calculate_score(self, query: str, doc: Document) -> float:
#         if not self.available:
#             return super()._calculate_score(query, doc)
#
#         # Cross-Encoder 打分
#         pairs = [[query, doc.page_content]]
#         scores = self.model.predict(pairs)
#         return float(scores[0])