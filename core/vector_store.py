"""
Qdrant 向量数据库封装
面试点：为什么选择 Qdrant？→ 本地部署、Rust 高性能、支持混合检索
"""

from typing import List, Optional, Dict, Any
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue
)
from langchain_core.documents import Document
import uuid
import hashlib

from app.config import get_settings
from core.embeddings import EmbeddingFactory


class SecondBrainStore:
    """
    个人知识库向量存储
    面试亮点：去重检测、增量更新、多字段过滤
    """

    def __init__(self):
        self.settings = get_settings()
        self.client = QdrantClient(
            host=self.settings.QDRANT_HOST,
            port=self.settings.QDRANT_PORT,
        )
        self.embeddings = EmbeddingFactory.create("xinference")
        self.collection = self.settings.QDRANT_COLLECTION

        self._ensure_collection()

    def _ensure_collection(self):
        """创建集合（支持多向量、全文索引）"""
        collections = [c.name for c in self.client.get_collections().collections]

        if self.collection not in collections:
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(
                    size=self.settings.EMBEDDING_DIM,
                    distance=Distance.COSINE,
                ),
                # 启用全文搜索（需要 Qdrant 1.10+）
                # sparse_vectors_config={...}
            )
            print(f"创建集合: {self.collection}")

    def _generate_id(self, content: str, source: str) -> str:
        """基于内容生成确定性 ID（用于去重）"""
        return hashlib.md5(f"{source}:{content}".encode()).hexdigest()

    def add_documents(
            self,
            documents: List[Document],
            skip_duplicates: bool = True
    ) -> List[str]:
        """
        添加文档（支持增量更新）
        面试点：如何实现增量同步？→ 内容哈希去重
        """
        texts = [doc.page_content for doc in documents]
        vectors = self.embeddings.embed_documents(texts)

        points = []
        ids = []

        for doc, vector in zip(documents, vectors):
            doc_id = self._generate_id(doc.page_content, doc.metadata.get("source", ""))

            if skip_duplicates:
                # 检查是否已存在
                existing = self.client.retrieve(
                    collection_name=self.collection,
                    ids=[doc_id],
                )
                if existing:
                    continue

            point = PointStruct(
                id=doc_id,
                vector=vector,
                payload={
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "timestamp": doc.metadata.get("timestamp", ""),
                }
            )
            points.append(point)
            ids.append(doc_id)

        if points:
            self.client.upsert(
                collection_name=self.collection,
                points=points
            )

        return ids

    def search(
            self,
            query: str,
            k: int = 10,
            score_threshold: Optional[float] = None,
            filters: Optional[Dict] = None
    ) -> List[Document]:
        """
        向量相似度搜索
        """
        query_vector = self.embeddings.embed_query(query)

        # qdrant-client 1.12.0+ 用 query_points
        results = self.client.query_points(
            collection_name=self.collection,
            query=query_vector,
            limit=k,
            score_threshold=score_threshold,
        ).points

        return [
            Document(
                page_content=r.payload["content"],
                metadata={
                    **r.payload["metadata"],
                    "score": r.score,
                    "id": r.id,
                }
            )
            for r in results
        ]


    def hybrid_search(
            self,
            query: str,
            k: int = 10
    ) -> List[Document]:
        """
        混合检索：向量 + 关键词
        面试亮点：如何解决向量检索的语义漂移？
        """
        # 1. 向量检索
        vector_results = self.search(query, k=k * 2)

        # 2. 关键词匹配（简单实现，可用 BM25）
        query_terms = set(query.lower().split())

        # 3. 融合排序（RRF - Reciprocal Rank Fusion）
        from collections import defaultdict

        scores = defaultdict(float)
        doc_map = {}

        # 向量分数
        for rank, doc in enumerate(vector_results):
            scores[doc.metadata["id"]] += 1.0 / (rank + 60)  # RRF 公式
            doc_map[doc.metadata["id"]] = doc

        # 关键词分数（用 scroll 获取所有文档）
        all_points = self.client.scroll(
            collection_name=self.collection,
            limit=1000,
        )[0]

        # # 关键词分数
        # keyword_hits = self.client.scroll(
        #     collection_name=self.collection,
        #     limit=100,
        # )[0]

        for rank, point in enumerate(all_points):
            content = point.payload["content"].lower()
            match_count = sum(1 for term in query_terms if term in content)
            if match_count > 0:
                scores[point.id] += 1.0 / (rank + 60) * (match_count / len(query_terms))
                if point.id not in doc_map:
                    doc_map[point.id] = Document(
                        page_content=point.payload["content"],
                        metadata=point.payload["metadata"]
                    )

        # 排序
        sorted_ids = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)

        results = []
        for doc_id in sorted_ids[:k]:
            doc = doc_map[doc_id]
            doc.metadata["hybrid_score"] = scores[doc_id]
            results.append(doc)

        return results

    def delete_by_source(self, source: str):
        """按来源删除"""
        # qdrant-client 1.12.0+ 的删除语法
        from qdrant_client.models import Filter, FieldCondition, MatchValue

        self.client.delete(
            collection_name=self.collection,
            points_selector=Filter(
                must=[FieldCondition(
                    key="metadata.source",
                    match=MatchValue(value=source)
                )]
            )
        )
