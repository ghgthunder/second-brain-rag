"""
检索测试
面试点：如何评估 RAG 检索质量？→ Recall@K, MRR, NDCG
"""

import pytest
from core.vector_store import SecondBrainStore
from core.embeddings import EmbeddingFactory


class TestRetrieval:
    """检索质量测试"""

    @pytest.fixture
    def store(self):
        return SecondBrainStore()

    def test_basic_search(self, store):
        """测试基础检索"""
        results = store.search("机器学习", k=5)
        assert len(results) <= 5
        assert all(hasattr(r, "page_content") for r in results)

    def test_hybrid_search(self, store):
        """测试混合检索"""
        results = store.hybrid_search("深度学习框架", k=5)
        assert len(results) > 0
        # 检查是否包含混合分数
        assert all("hybrid_score" in r.metadata for r in results)

    def test_score_threshold(self, store):
        """测试分数阈值"""
        results = store.search("不存在的查询xyz123", k=5, score_threshold=0.8)
        # 应该返回很少或没有结果
        assert len(results) <= 2

    def test_embedding_consistency(self):
        """测试 Embedding 一致性"""
        embed = EmbeddingFactory.create("xinference")

        v1 = embed.embed_query("测试文本")
        v2 = embed.embed_query("测试文本")

        # 相同文本应该产生相同向量
        assert len(v1) == len(v2) == 1024  # BGE-M3 维度
        assert all(abs(a - b) < 1e-5 for a, b in zip(v1, v2))