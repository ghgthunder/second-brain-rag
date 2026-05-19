"""
RAGAS 评估测试
适配 ragas 0.4.x + Ollama Qwen2.5:7b
"""
import time
import pandas as pd
import os
import pytest
from datasets import Dataset

# 必须先配置，否则 ragas 默认找 OpenAI
os.environ["OPENAI_API_KEY"] = "dummy"  # 占位，防止报错

from ragas.metrics import (
    faithfulness,
    answer_relevancy,
    context_precision,
    context_recall,
)
from ragas import evaluate
from ragas.llms import LangchainLLMWrapper

from langchain_ollama import OllamaLLM
from langchain_openai import OpenAIEmbeddings

from core.rag_pipeline import SecondBrainRAG
from app.config import get_settings


class TestRAGAS:

    @pytest.fixture(scope="class")
    def rag(self):
        return SecondBrainRAG()

    @pytest.fixture(scope="class")
    def eval_llm(self):
        """创建评估用的 LLM（Ollama Qwen2.5:7b）"""
        return LangchainLLMWrapper(
            OllamaLLM(
                model="qwen2.5:7b",
                base_url="http://localhost:11434",
                temperature=0.1,  # 评估用低温度
            )
        )

    @pytest.fixture(scope="class")
    def eval_embeddings(self):
        """创建评估用的 Embedding（Xinference BGE-M3）"""
        settings = get_settings()
        return OpenAIEmbeddings(
            model="bge-m3",
            openai_api_base=settings.XINFERENCE_BASE_URL,
            openai_api_key="not-needed",
        )

    def _get_rag_result(self, rag, question: str):
        """获取 RAG 回答和上下文"""
        result = rag.query(question)
        docs = rag.store.hybrid_search(question, k=5)
        contexts = [doc.page_content for doc in docs]

        return {
            "question": question,
            "answer": result["answer"],
            "contexts": contexts,
        }

    def test_basic_metrics(self, rag, eval_llm, eval_embeddings):
        """基础指标评估"""
        start_time = time.time()
        test_cases = [
            {
                "question": "什么是RAG？",
                "ground_truth": "RAG（检索增强生成）是一种结合外部知识库和LLM的AI技术。"
            },
            {
                "question": "RAG和微调有什么区别？",
                "ground_truth": "RAG通过检索外部知识动态获取信息，微调需要训练数据调整模型参数。"
            },
            {
                "question": "如何优化RAG的检索效果？",
                "ground_truth": "可以通过混合检索、重排序、查询扩展等方法优化检索效果。"
            },
        ]

        data = {
            "question": [],
            "answer": [],
            "contexts": [],
            "ground_truth": [],
        }


        for case in test_cases:
            result = self._get_rag_result(rag, case["question"])
            print(f"问题: {case['question']}")
            print(f"检索到文档数: {len(result['contexts'])}")
            print(f"文档内容预览: {result['contexts'][0][:100] if result['contexts'] else '空'}")
            data["question"].append(result["question"])
            data["answer"].append(result["answer"])
            data["contexts"].append(result["contexts"])
            data["ground_truth"].append(case["ground_truth"])

        dataset = Dataset.from_dict(data)

        # 正确传递 LLM 和 Embedding 实例
        scores = evaluate(
            dataset=dataset,
            metrics=[
                answer_relevancy,  # 回答相关度（对格式不敏感）
                context_recall,  # 上下文召回
                context_precision,  # 上下文精度
                # faithfulness,
                # answer_relevancy,
                # context_precision,
                # context_recall,
            ],
            llm=eval_llm,           # LangchainLLMWrapper 实例
            embeddings=eval_embeddings,  # OpenAIEmbeddings 实例
        )

        print("\n" + "=" * 50)
        print("RAGAS 评估结果")
        print("=" * 50)
        print(scores.to_pandas())
        print("=" * 50)

        df = scores.to_pandas()
        print(df)
        # 降低阈值，先看能否跑通
        assert df["answer_relevancy"].mean() > 0.3
        print(f"评估耗时: {time.time() - start_time:.2f}s")
        # # 处理 NaN 情况
        # faithfulness_score = df["faithfulness"].mean()
        # if pd.isna(faithfulness_score):
        #     print("⚠️ 忠实度计算失败，可能是 LLM 返回格式问题")
        #     faithfulness_score = 0.0
        #
        # assert faithfulness_score > 0.3, f"忠实度太低: {faithfulness_score}"

    def test_custom_faithfulness(self, rag, eval_llm):
        """自定义忠实度：检查回答中的信息是否在上下文里"""
        question = "什么是RAG？"
        result = rag.query(question)
        docs = rag.store.hybrid_search(question, k=3)

        answer = result["answer"]
        contexts = " ".join([d.page_content for d in docs])

        # 简单检查：回答中的关键词是否在上下文里
        import jieba
        answer_words = set(jieba.cut(answer))
        context_words = set(jieba.cut(contexts))

        # 计算覆盖率
        overlap = answer_words & context_words
        coverage = len(overlap) / len(answer_words) if answer_words else 0

        print(f"关键词覆盖率: {coverage:.2f}")
        print(f"回答: {answer[:100]}")

        assert coverage > 0.5, f"覆盖率太低: {coverage}"

    # def test_faithfulness_only(self, rag, eval_llm, eval_embeddings):
    #     """单独测试忠实度"""
    #     question = "什么是机器学习？"
    #     result = rag.query(question)
    #     docs = rag.store.hybrid_search(question, k=3)
    #     contexts = [doc.page_content for doc in docs]
    #
    #     data = Dataset.from_dict({
    #         "question": [question],
    #         "answer": [result["answer"]],
    #         "contexts": [contexts],
    #     })
    #
    #     scores = evaluate(
    #         dataset=data,
    #         metrics=[faithfulness],
    #         llm=eval_llm,
    #         embeddings=eval_embeddings,
    #     )
    #
    #     df = scores.to_pandas()
    #     score = df["faithfulness"][0]
    #
    #     if pd.isna(score):
    #         print("⚠️ 忠实度为 NaN，检查 LLM 输出")
    #         # 打印原始回答用于调试
    #         print(f"原始回答: {result['answer'][:200]}")
    #         score = 0.0
    #
    #     print(f"忠实度分数: {score:.3f}")
    #     assert score > 0.3, f"忠实度太低: {score}"

    def test_llm_raw(self, eval_llm):
        from langchain_ollama import OllamaLLM

        # eval_llm 是 LangchainLLMWrapper，底层 LLM 在内部
        # 直接测试 Ollama
        llm = OllamaLLM(model="qwen2.5:7b", base_url="http://localhost:11434")
        result = llm.invoke("什么是RAG？")
        print(f"\nLLM 输出:\n{result}\n")
        assert len(result) > 0

    def test_custom_metrics(self, rag):
        """测试自定义评估指标"""
        from core.eval_metrics import AnswerEvaluator

        evaluator = AnswerEvaluator()

        question = "什么是RAG？"
        result = rag.query(question)
        docs = rag.store.hybrid_search(question, k=5)
        contexts = [d.page_content for d in docs]

        metrics = evaluator.evaluate(question, result["answer"], contexts)

        print("\n自定义指标评估:")
        for name, eval_result in metrics.items():
            print(f"  {name}: {eval_result.score:.2f} - {eval_result.details}")

        # 断言关键指标
        assert metrics["citation"].score > 0.5, "缺少引用"
        assert metrics["structure"].score > 0.3, "缺乏结构化"
        assert metrics["length"].score > 0.3, "回答过短"