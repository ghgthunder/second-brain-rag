"""
Pipeline 测试
"""

import pytest
from core.rag_pipeline import SecondBrainRAG


class TestRAGPipeline:
    """RAG 链路测试"""

    @pytest.fixture
    def rag(self):
        return SecondBrainRAG()

    def test_basic_query(self, rag):
        """测试基础查询"""
        result = rag.query("什么是 RAG？")

        assert "answer" in result
        assert "sources" in result
        assert len(result["answer"]) > 0

    def test_empty_query(self, rag):
        """测试空查询处理"""
        result = rag.query("")
        assert "answer" in result

    def test_source_attribution(self, rag):
        """测试来源标注"""
        result = rag.query("机器学习")

        # 检查回答中是否包含来源引用
        assert len(result["sources"]) > 0 or "无法确定" in result["answer"]

    def test_confidence_score(self, rag):
        """测试置信度"""
        result = rag.query("测试查询")
        assert result["confidence"] in ["high", "medium", "low"]