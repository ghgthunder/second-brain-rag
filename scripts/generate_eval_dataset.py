"""
生成评估数据集
用于准备 RAGAS 测试所需的问答对
"""

import json
from pathlib import Path


def generate_eval_dataset():
    """
    从笔记文件生成评估数据集
    人工标注 ground_truth 后用于测试
    """

    dataset = [
        {
            "question": "什么是RAG技术？",
            "contexts": [],  # 自动填充
            "ground_truth": "RAG（检索增强生成）是一种结合信息检索和文本生成的AI技术，通过从外部知识库检索相关文档来增强LLM的回答质量。",
            "category": "概念解释",
        },
        {
            "question": "RAG和微调有什么区别？",
            "contexts": [],
            "ground_truth": "RAG不需要修改模型参数，通过检索外部知识动态获取信息；微调需要训练数据调整模型权重，知识更新成本高。",
            "category": "对比分析",
        },
        {
            "question": "如何优化RAG的检索效果？",
            "contexts": [],
            "ground_truth": "可以通过混合检索（向量+关键词）、重排序、查询扩展、上下文压缩等方法优化检索效果。",
            "category": "实践方法",
        },
        {
            "question": "向量数据库在RAG中起什么作用？",
            "contexts": [],
            "ground_truth": "向量数据库用于存储文档的向量表示，支持高效的语义相似度搜索，是RAG检索模块的核心组件。",
            "category": "组件说明",
        },
        {
            "question": "LangChain如何实现RAG？",
            "contexts": [],
            "ground_truth": "LangChain通过Document Loader加载文档，Text Splitter分块，Embedding向量化，Vector Store存储，Retriever检索，最后结合LLM生成回答。",
            "category": "工具使用",
        },
    ]

    # 保存
    output = Path("data/eval_dataset.json")
    output.parent.mkdir(exist_ok=True)

    with open(output, "w", encoding="utf-8") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=2)

    print(f"评估数据集已保存: {output}")
    print(f"共 {len(dataset)} 条测试用例")
    print("\n使用说明:")
    print("1. 上传相关文档到知识库")
    print("2. 运行 pytest tests/test_ragas.py -v")
    print("3. 查看评估结果")


if __name__ == "__main__":
    generate_eval_dataset()