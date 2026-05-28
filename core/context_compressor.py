"""
上下文压缩器
面试点：如何解决上下文过长？→ 提取关键信息、去除冗余
"""

from typing import List
from langchain_core.documents import Document
from langchain_ollama import OllamaLLM

from app.config import get_settings


class ContextCompressor:
    """
    压缩检索结果，减少 Token 消耗
    策略：
    1. 基于问题的相关性提取
    2. 去除重复信息
    3. 保留关键句子
    """

    def __init__(self):
        settings = get_settings()
        self.llm = OllamaLLM(
            model=settings.OLLAMA_MODEL,
            base_url=settings.OLLAMA_BASE_URL,
            temperature=0.1,  # 低温度，更确定性
        )

    def compress(
            self,
            question: str,
            documents: List[Document],
            max_length: int = 2000
    ) -> List[Document]:
        """
        压缩文档列表
        """
        if not documents:
            return []

        total_length = sum(len(d.page_content) for d in documents)
        if total_length <= max_length:
            return documents

        compressed = []
        remaining_length = max_length
        remaining_docs = len(documents)  # 剩余文档数

        for i, doc in enumerate(documents):
            if remaining_length <= 0:
                break

            # 修复：用剩余长度除以剩余文档数
            doc_quota = min(
                len(doc.page_content),
                remaining_length // remaining_docs
            )

            # 提取关键内容
            key_content = self._extract_key_sentences(
                question,
                doc.page_content,
                max_length=doc_quota
            )

            if key_content:
                compressed_doc = Document(
                    page_content=key_content,
                    metadata=doc.metadata
                )
                compressed.append(compressed_doc)
                remaining_length -= len(key_content)
                remaining_docs -= 1  # 剩余文档数减1

        return compressed

    def _extract_key_sentences(
            self,
            question: str,
            text: str,
            max_length: int
    ) -> str:
        """
        提取与问题最相关的句子
        简单实现：基于关键词匹配提取句子
        """
        import re

        # 分句
        sentences = re.split(r'[。！？\n]', text)
        sentences = [s.strip() for s in sentences if s.strip()]

        if not sentences:
            return text[:max_length]

        # 计算每句与问题的相关性（简单版本）
        question_words = set(question.lower().split())
        scored_sentences = []

        for sent in sentences:
            score = sum(1 for w in question_words if w in sent.lower())
            scored_sentences.append((score, sent))

        # 按相关性排序
        scored_sentences.sort(key=lambda x: x[0], reverse=True)

        # 选取Top句子，拼接
        result = []
        current_length = 0

        for score, sent in scored_sentences:
            if current_length + len(sent) > max_length:
                break
            result.append(sent)
            current_length += len(sent) + 1  # +1 for separator

        return "。".join(result) + "。"

    def map_reduce_compress(
            self,
            question: str,
            documents: List[Document]
    ) -> str:
        """
        Map-Reduce 压缩（高级）
        面试点：如何处理超长文档？→ 分块处理，逐步压缩
        """
        # Map: 每个文档单独总结
        summaries = []

        for doc in documents:
            prompt = f"""
基于以下问题和文档，提取最关键的信息（50字以内）：

问题：{question}

文档：{doc.page_content[:500]}

关键信息：
"""
            summary = self.llm.invoke(prompt)
            summaries.append(summary.strip())

        # Reduce: 合并总结
        combined = "\n".join(summaries)

        if len(combined) > 1000:
            prompt = f"""
将以下信息整合成连贯的段落（200字以内）：

{combined}

整合结果：
"""
            final = self.llm.invoke(prompt)
            return final.strip()

        return combined