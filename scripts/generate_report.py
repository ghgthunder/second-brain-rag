"""
生成可视化评估报告
纯自定义指标版本（完全移除 RAGAS）
"""

import sys
import os
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core.rag_pipeline import SecondBrainRAG
from core.eval_metrics import AnswerEvaluator

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List

import matplotlib

matplotlib.use('Agg')  # 非交互式后端
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import rcParams

rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
rcParams['axes.unicode_minus'] = False


class ReportGenerator:
    """评估报告生成器"""

    def __init__(self, output_dir: str = "data/reports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    def generate(self, results: List[Dict]):
        """生成完整报告"""
        report_file = self.output_dir / f"report_{self.timestamp}.json"

        with open(report_file, "w", encoding="utf-8") as f:
            json.dump({
                "timestamp": datetime.now().isoformat(),
                "results": results,
            }, f, ensure_ascii=False, indent=2)

        self._plot_overall_scores(results)
        self._plot_metric_comparison(results)
        self._plot_radar_chart(results)

        print(f"\n报告已生成: {self.output_dir}")
        return self.output_dir

    def _plot_overall_scores(self, results: List[Dict]):
        """总体分数分布"""
        fig, ax = plt.subplots(figsize=(10, 6))

        questions = [r["question"][:15] + "..." for r in results]
        scores = [r["overall_score"] for r in results]

        colors = plt.cm.RdYlGn(np.array(scores))
        bars = ax.barh(questions, scores, color=colors)

        ax.set_xlim(0, 1)
        ax.set_xlabel("综合评分")
        ax.set_title("RAG 回答质量评估 - 综合得分")
        ax.axvline(x=0.6, color='red', linestyle='--', label="及格线")
        ax.axvline(x=0.8, color='green', linestyle='--', label="优秀线")
        ax.legend()

        for bar, score in zip(bars, scores):
            ax.text(score + 0.01, bar.get_y() + bar.get_height() / 2,
                    f"{score:.2f}", va='center')

        plt.tight_layout()
        plt.savefig(self.output_dir / f"overall_scores_{self.timestamp}.png", dpi=150)
        plt.close()

    def _plot_metric_comparison(self, results: List[Dict]):
        """各指标对比"""
        fig, ax = plt.subplots(figsize=(12, 6))

        metrics = ["length", "structure", "citation", "language", "completeness", "redundancy"]
        metric_names = ["长度", "结构化", "引用", "语言", "完整性", "冗余度"]

        x = np.arange(len(results))
        width = 0.12

        for i, (metric, name) in enumerate(zip(metrics, metric_names)):
            values = [r["metrics"].get(metric, 0) for r in results]
            ax.bar(x + i * width, values, width, label=name, alpha=0.8)

        ax.set_ylabel("分数")
        ax.set_title("各指标详细对比")
        ax.set_xticks(x + width * 2.5)
        ax.set_xticklabels([r["question"][:12] + "..." for r in results], rotation=30)
        ax.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
        ax.set_ylim(0, 1.1)

        plt.tight_layout()
        plt.savefig(self.output_dir / f"metric_comparison_{self.timestamp}.png", dpi=150)
        plt.close()

    def _plot_radar_chart(self, results: List[Dict]):
        """雷达图"""
        fig, axes = plt.subplots(1, min(len(results), 3), figsize=(15, 5),
                                 subplot_kw=dict(projection='polar'))

        if len(results) == 1:
            axes = [axes]

        metrics = ["length", "structure", "citation", "language", "completeness", "redundancy"]
        metric_names = ["长度", "结构化", "引用", "语言", "完整", "冗余"]

        angles = np.linspace(0, 2 * np.pi, len(metrics), endpoint=False).tolist()
        angles += angles[:1]

        for idx, (ax, result) in enumerate(zip(axes, results[:3])):
            values = [result["metrics"].get(m, 0) for m in metrics]
            values += values[:1]

            ax.plot(angles, values, 'o-', linewidth=2, label=result["question"][:15])
            ax.fill(angles, values, alpha=0.25)
            ax.set_xticks(angles[:-1])
            ax.set_xticklabels(metric_names, size=9)
            ax.set_ylim(0, 1)
            ax.set_title(f"Q{idx + 1}", size=12)
            ax.grid(True)

        plt.tight_layout()
        plt.savefig(self.output_dir / f"radar_chart_{self.timestamp}.png", dpi=150)
        plt.close()


def run_full_evaluation():
    """运行完整评估并生成报告"""
    rag = SecondBrainRAG()
    evaluator = AnswerEvaluator()
    generator = ReportGenerator()

    test_cases = [
        "什么是RAG？",
        "RAG和微调有什么区别？",
        "如何优化RAG的检索效果？",
        "RAG有哪些应用场景？",                   # 应用列举
        "向量数据库和关系数据库有什么区别？",      # 技术对比
    ]

    results = []

    for question in test_cases:
        print(f"评估: {question}")

        # RAG 回答
        rag_result = rag.query(question)
        docs = rag.store.hybrid_search(question, k=5)
        contexts = [d.page_content for d in docs]

        print(f"回答: {rag_result['answer'][:300]}")  # 打印回答前300字

        # 自定义指标评估
        custom_metrics = evaluator.evaluate(question, rag_result["answer"], contexts)

        metrics = {}
        for key, eval_result in custom_metrics.items():
            metrics[key] = eval_result.score

        # 计算综合分数
        overall = sum(metrics.values()) / len(metrics) if metrics else 0

        results.append({
            "question": question,
            "answer": rag_result["answer"][:200],
            "metrics": metrics,
            "overall_score": overall,
        })

    # 生成报告
    report_dir = generator.generate(results)

    # 打印摘要
    print("\n" + "=" * 50)
    print("评估摘要")
    print("=" * 50)
    for r in results:
        print(f"\n问题: {r['question']}")
        print(f"综合得分: {r['overall_score']:.2f}")
        for k, v in r["metrics"].items():
            print(f"  {k}: {v:.2f}")


if __name__ == "__main__":
    run_full_evaluation()
















# """
# 生成可视化评估报告
# """
# import sys
# import json
# from pathlib import Path
# # 添加项目根目录到 Python 路径
# project_root = Path(__file__).parent.parent
# sys.path.insert(0, str(project_root))
#
# from datetime import datetime
#
# from typing import Dict, List
#
# from langchain_ollama import OllamaLLM
#
# from app.config import get_settings
# from core import SecondBrainStore, EmbeddingFactory
# from ragas.llms import LangchainLLMWrapper
# from ragas.embeddings import LangchainEmbeddingsWrapper
#
# """运行完整评估并生成报告"""
# from core.rag_pipeline import SecondBrainRAG
# from core.eval_metrics import AnswerEvaluator
#
# import matplotlib.pyplot as plt
# import numpy as np
# from matplotlib import rcParams
#
# import os
# os.environ["RAGAS_DO_NOT_TRACK"] = "true"  # 禁用遥测
# os.environ["OPENAI_API_KEY"] = "dummy"
#
#
# # 设置中文字体
# rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
# rcParams['axes.unicode_minus'] = False
#
#
#
#
# # 根据最新 Ragas 文档，通常建议直接导入具体指标类
# # 注意：不同版本的 Ragas 可能位置略有不同，若 collections 不存在，可尝试直接从 ragas.metrics 导入具体类名（确保版本匹配）
# # 但在 v1.0 过渡期，通常如下使用：
# #from ragas.metrics import AnswerRelevancy, ContextRecall, ContextPrecision, Faithfulness
# # 如果上述依然报错，请检查 ragas 版本，或者尝试：
# # from ragas.metrics._answer_relevancy import AnswerRelevancy
# # 但最稳妥的方式是更新 ragas 库并参考官方最新示例。
# # 鉴于警告明确指向 collections，请尝试：
# try:
#     from ragas.metrics.collections import AnswerRelevancy, ContextRecall, ContextPrecision, Faithfulness
# except ImportError:
#     # 兼容旧版本或中间版本
#     from ragas.metrics import AnswerRelevancy, ContextRecall, ContextPrecision
#
# # # 新导入路径
# # try:
# #
# #     metrics = [
# #         AnswerRelevancy(),
# #         ContextRecall(),
# #         ContextPrecision(),
# #     ]
# # except ImportError:
# #     # 降级方案：不用 RAGAS，只用自定义指标
# #     metrics = None
#
# from ragas import evaluate
# from datasets import Dataset
#
#
# class ReportGenerator:
#     """评估报告生成器"""
#
#     def __init__(self, output_dir: str = "data/reports"):
#         self.output_dir = Path(output_dir)
#         self.output_dir.mkdir(parents=True, exist_ok=True)
#         self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
#         self.settings = get_settings()
#         self.store = SecondBrainStore()
#
#         self.llm = LangchainLLMWrapper(OllamaLLM(
#             model=self.settings.OLLAMA_MODEL,
#             base_url=self.settings.OLLAMA_BASE_URL,
#             temperature=0.3,  # 低温度，更忠实于资料
#             num_ctx=4096,  # 上下文长度
#         ))
#
#         self.embedding = LangchainEmbeddingsWrapper(EmbeddingFactory.create("xinference"))
#
#     def generate(self, results: List[Dict]):
#         """生成完整报告"""
#         report_file = self.output_dir / f"report_{self.timestamp}.json"
#
#         # 保存原始数据
#         with open(report_file, "w", encoding="utf-8") as f:
#             json.dump({
#                 "timestamp": datetime.now().isoformat(),
#                 "results": results,
#             }, f, ensure_ascii=False, indent=2)
#
#         # 生成图表
#         self._plot_overall_scores(results)
#         self._plot_metric_comparison(results)
#         self._plot_radar_chart(results)
#         self._plot_trend_analysis(results)
#
#         print(f"报告已生成: {self.output_dir}")
#         return self.output_dir
#
#     def _plot_overall_scores(self, results: List[Dict]):
#         """总体分数分布"""
#         fig, ax = plt.subplots(figsize=(10, 6))
#
#         questions = [r["question"][:20] + "..." for r in results]
#         scores = [r["overall_score"] for r in results]
#
#         colors = plt.cm.RdYlGn(np.array(scores))
#         bars = ax.barh(questions, scores, color=colors)
#
#         ax.set_xlim(0, 1)
#         ax.set_xlabel("综合评分")
#         ax.set_title("RAG 回答质量评估 - 综合得分")
#         ax.axvline(x=0.6, color='red', linestyle='--', label="及格线")
#         ax.axvline(x=0.8, color='green', linestyle='--', label="优秀线")
#         ax.legend()
#
#         # 添加数值标签
#         for bar, score in zip(bars, scores):
#             ax.text(score + 0.01, bar.get_y() + bar.get_height() / 2,
#                     f"{score:.2f}", va='center')
#
#         plt.tight_layout()
#         plt.savefig(self.output_dir / f"overall_scores_{self.timestamp}.png", dpi=150)
#         plt.close()
#
#     def _plot_metric_comparison(self, results: List[Dict]):
#         """各指标对比"""
#         fig, ax = plt.subplots(figsize=(12, 6))
#
#         metrics = ["answer_relevancy", "context_recall", "context_precision",
#                    "length", "structure", "citation", "language", "completeness"]
#         metric_names = ["回答相关度", "检索召回", "检索精度",
#                         "长度", "结构化", "引用", "语言", "完整性"]
#
#         x = np.arange(len(results))
#         width = 0.1
#
#         for i, (metric, name) in enumerate(zip(metrics, metric_names)):
#             values = [r["metrics"].get(metric, 0) for r in results]
#             ax.bar(x + i * width, values, width, label=name, alpha=0.8)
#
#         ax.set_ylabel("分数")
#         ax.set_title("各指标详细对比")
#         ax.set_xticks(x + width * 3.5)
#         ax.set_xticklabels([r["question"][:15] + "..." for r in results], rotation=45)
#         ax.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
#         ax.set_ylim(0, 1.1)
#
#         plt.tight_layout()
#         plt.savefig(self.output_dir / f"metric_comparison_{self.timestamp}.png", dpi=150)
#         plt.close()
#
#     def _plot_radar_chart(self, results: List[Dict]):
#         """雷达图"""
#         fig, axes = plt.subplots(1, min(len(results), 3), figsize=(15, 5),
#                                  subplot_kw=dict(projection='polar'))
#
#         if len(results) == 1:
#             axes = [axes]
#
#         metrics = ["answer_relevancy", "context_recall", "context_precision",
#                    "structure", "citation", "completeness"]
#         metric_names = ["回答相关", "检索召回", "检索精度", "结构化", "引用", "完整性"]
#
#         angles = np.linspace(0, 2 * np.pi, len(metrics), endpoint=False).tolist()
#         angles += angles[:1]
#
#         for idx, (ax, result) in enumerate(zip(axes, results[:3])):
#             values = [result["metrics"].get(m, 0) for m in metrics]
#             values += values[:1]
#
#             ax.plot(angles, values, 'o-', linewidth=2, label=result["question"][:15])
#             ax.fill(angles, values, alpha=0.25)
#             ax.set_xticks(angles[:-1])
#             ax.set_xticklabels(metric_names, size=8)
#             ax.set_ylim(0, 1)
#             ax.set_title(f"Q{idx + 1}: {result['question'][:15]}...", size=10)
#             ax.grid(True)
#
#         plt.tight_layout()
#         plt.savefig(self.output_dir / f"radar_chart_{self.timestamp}.png", dpi=150)
#         plt.close()
#
#     def _plot_trend_analysis(self, results: List[Dict]):
#         """趋势分析（如果有历史数据）"""
#         history_file = self.output_dir / "history.json"
#
#         if history_file.exists():
#             with open(history_file, "r") as f:
#                 history = json.load(f)
#         else:
#             history = []
#
#         # 添加当前结果
#         current = {
#             "timestamp": datetime.now().isoformat(),
#             "avg_score": sum(r["overall_score"] for r in results) / len(results),
#         }
#         history.append(current)
#
#         # 保存历史
#         with open(history_file, "w") as f:
#             json.dump(history, f, indent=2)
#
#         # 绘制趋势
#         if len(history) > 1:
#             fig, ax = plt.subplots(figsize=(10, 5))
#
#             timestamps = [h["timestamp"][:10] for h in history]
#             scores = [h["avg_score"] for h in history]
#
#             ax.plot(timestamps, scores, 'o-', linewidth=2, markersize=8)
#             ax.fill_between(range(len(scores)), scores, alpha=0.3)
#
#             ax.set_ylabel("平均分数")
#             ax.set_title("RAG 质量趋势")
#             ax.set_ylim(0, 1)
#             ax.grid(True, alpha=0.3)
#             plt.xticks(rotation=45)
#
#             plt.tight_layout()
#             plt.savefig(self.output_dir / f"trend_{self.timestamp}.png", dpi=150)
#             plt.close()
#
#
# def run_full_evaluation():
#
#
#     rag = SecondBrainRAG()
#     evaluator = AnswerEvaluator()
#     generator = ReportGenerator()
#
#     test_cases = [
#         "什么是RAG？",
#         "RAG和微调有什么区别？",
#         "如何优化RAG的检索效果？",
#     ]
#
#     results = []
#
#     for question in test_cases:
#         print(f"评估: {question}")
#
#         # RAG 回答
#         rag_result = rag.query(question)
#         docs = rag.store.hybrid_search(question, k=5)
#         contexts = [d.page_content for d in docs]
#
#         # 自定义指标
#         custom_metrics = evaluator.evaluate(question, rag_result["answer"], contexts)
#
#         dataset = Dataset.from_dict({
#             "question": [question],
#             "answer": [rag_result["answer"]],
#             "contexts": [contexts],
#             "ground_truth": [""],  # 可选
#         })
#
#         metrics_list = [
#             AnswerRelevancy(llm=generator.llm,embeddings=generator.embedding),
#             Faithfulness(llm=generator.llm,embeddings=generator.embedding),  # 建议添加，用于检测幻觉
#             # ContextRecall() 需要 ground_truth，如果没有请注释掉
#             # ContextPrecision() 需要 ground_truth，如果没有请注释掉
#         ]
#
#         # RAGAS 指标（如果可用）
#         try:
#             ragas_scores = evaluate(
#                 dataset=dataset,
#                 metrics=metrics_list,
#             )
#             # ragas_scores = evaluate(
#             #     dataset=dataset,
#             #     metrics=[
#             #         answer_relevancy(),   # 加括号实例化
#             #         context_recall(),
#             #         context_precision(),
#             #     ],
#             # )
#             ragas_df = ragas_scores.to_pandas()
#
#             metrics = {
#                 "answer_relevancy": ragas_df["answer_relevancy"].iloc[0],
#                 "context_recall": ragas_df["context_recall"].iloc[0],
#                 "context_precision": ragas_df["context_precision"].iloc[0],
#             }
#         except Exception as e:
#             print(f"RAGAS 评估失败: {e}")
#             metrics = {}
#
#         # 合并自定义指标
#         for key, eval_result in custom_metrics.items():
#             metrics[key] = eval_result.score
#
#         # 计算综合分数
#         overall = sum(metrics.values()) / len(metrics) if metrics else 0
#
#         results.append({
#             "question": question,
#             "answer": rag_result["answer"][:200],
#             "metrics": metrics,
#             "overall_score": overall,
#         })
#
#     # 生成报告
#     report_dir = generator.generate(results)
#     print(f"\n报告已生成: {report_dir}")
#
#     # 打印摘要
#     print("\n" + "=" * 50)
#     print("评估摘要")
#     print("=" * 50)
#     for r in results:
#         print(f"\n问题: {r['question']}")
#         print(f"综合得分: {r['overall_score']:.2f}")
#         for k, v in r["metrics"].items():
#             print(f"  {k}: {v:.2f}")
#
#
# if __name__ == "__main__":
#     run_full_evaluation()