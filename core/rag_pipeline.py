"""
完整 RAG Pipeline
面试点：如何处理幻觉？→ 引用溯源、不确定性表达、拒绝回答
"""
import logging
import time
from typing import List, Dict, Optional, AsyncGenerator
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, RunnableLambda
from langchain_ollama import OllamaLLM

from app.config import get_settings
from core.vector_store import SecondBrainStore


logger = logging.getLogger(__name__)
class SecondBrainRAG:
    """
    个人知识库 RAG
    核心能力：检索 → 重排序 → 压缩 → 生成（带引用）
    """

    def __init__(self):
        self.settings = get_settings()
        self.store = SecondBrainStore()

        self.llm = OllamaLLM(
            model=self.settings.OLLAMA_MODEL,
            base_url=self.settings.OLLAMA_BASE_URL,
            temperature=0.3,  # 低温度，更忠实于资料
            num_ctx=4096,  # 上下文长度
        )

        # Prompt 工程（面试重点）
        self.prompt = ChatPromptTemplate.from_template("""
你是一个专业的技术文档助手。请基于以下参考资料，用**结构化方式**回答问题。

## 参考资料
{context}

## 历史对话
{history}

## 用户问题
{question}

## 回答要求（必须遵守）
1. **使用 Markdown 格式**：
   - 用 `##` 标记主要观点
   - 用 `1. 2. 3.` 列出要点
   - 每个要点不超过 2 句话

2. **必须标注来源**：
   - 每个观点后标注 `[来源: 文件名]`
   - 如果多个来源，都标注

3. **语言要求**：
   - 使用**纯中文**回答
   - 技术术语保留英文（如 RAG、LLM）
   - 不要重复相同内容

4. **内容要求**：
   - 直接回答问题，不跑题
   - 如果资料不足，明确说"根据现有资料无法确定"
   - 总字数控制在 200-400 字

## 回答格式示例
## 核心概念
1. XXX 是 YYY 技术 [来源: 文件A]
2. 主要应用于 ZZZ 场景 [来源: 文件B]

## 关键区别
1. XXX 与 YYY 的区别在于... [来源: 文件C]

## 回答
""")

    def _format_context(self, docs: List[Dict]) -> str:
        """格式化检索结果（带引用标记）"""
        formatted = []
        for i, doc in enumerate(docs, 1):
            source = doc.metadata.get("filename", "未知")
            score = doc.metadata.get("score", 0)
            heading = doc.metadata.get("heading", "")

            ref = f"[{i}] {source}"
            if heading:
                ref += f" - {heading}"

            # ⚠️ 关键修改：限制每篇文档长度
            content = doc.page_content
            if len(content) > 300:
                content = content[:300] + "..."

            formatted.append(f"{ref}\n{content}\n")

        return "\n---\n".join(formatted)

    def _format_history(self, history: List[Dict]) -> str:
        """格式化历史"""
        if not history:
            return "无"
        return "\n".join([
            f"用户: {h['user']}\n助手: {h['assistant']}"
            for h in history[-3:]  # 只保留最近 3 轮
        ])



    def query(
            self,
            question: str,
            history: Optional[List[Dict]] = None,
            stream: bool = False
    ) -> Dict:
        """
        执行 RAG 查询
        """
        logger.info(f"=== query 被调用: {question[:20]}...")
        t0 = time.time()
        # 1. 混合检索
        docs = self.store.hybrid_search(question, k=self.settings.TOP_K)


        # 过滤低质量结果
        docs = [d for d in docs if d.metadata.get("score", 0) > 0.5]

        # 限制最多 5 篇，避免上下文过长
        docs = docs[:5]

        logger.info(f"检索完成: {time.time() - t0:.2f}s, 文档数: {len(docs)}")
        if not docs:
            return {
                "answer": "知识库中没有找到相关资料。",
                "sources": [],
                "confidence": "low",
            }

        # 2. 重排序（可选，用 Cross-Encoder）
        # docs = self._rerank(question, docs)

        # 3. 上下文压缩（可选）
        # docs = self._compress_context(question, docs)

        # 4. 构建输入
        context = self._format_context(docs)
        logger.info(f"上下文长度: {len(context)} 字")

        t1 = time.time()
        history_str = self._format_history(history or [])

        # 5. 生成
        if stream:
            return self._stream_generate(question, context, history_str)

        chain = (
                {
                    "context": lambda x: context,
                    "history": lambda x: history_str,
                    "question": lambda x: x,
                }
                | self.prompt
                | self.llm
                | StrOutputParser()
        )

        answer = chain.invoke(question)
        answer = self._post_process(answer)  # 添加后处理

        logger.info(f"LLM生成: {time.time() - t1:.2f}s")
        # 6. 提取引用
        sources = self._extract_sources(answer, docs)

        return {
            "answer": answer,
            "sources": sources,
            "retrieved_count": len(docs),
            "confidence": "high" if docs[0].metadata.get("score", 0) > 0.8 else "medium",
        }

    def _stream_generate(self, question, context, history):
        """流式生成（用于 Web UI）"""
        chain = (
                {
                    "context": lambda x: context,
                    "history": lambda x: history,
                    "question": lambda x: x,
                }
                | self.prompt
                | self.llm
        )

        for chunk in chain.stream(question):
            yield chunk

    def _extract_sources(self, answer: str, docs: List) -> List[Dict]:
        """从回答中提取引用的来源"""
        sources = []
        for doc in docs:
            filename = doc.metadata.get("filename", "")
            if filename and filename in answer:
                sources.append({
                    "filename": filename,
                    "heading": doc.metadata.get("heading", ""),
                    "score": doc.metadata.get("score", 0),
                })
        return sources

    def _post_process(self, answer: str) -> str:
        """回答后处理：优化格式和语言"""
        import re

        # 1. 确保有标题结构
        if not re.search(r'^##\s', answer, re.MULTILINE):
            # 如果没有标题，添加默认结构
            lines = answer.split('\n')
            answer = "## 核心回答\n" + '\n'.join(lines[:3])
            if len(lines) > 3:
                answer += "\n\n## 补充说明\n" + '\n'.join(lines[3:])

        # 2. 确保有列表
        if not re.search(r'^\s*\d+\.', answer, re.MULTILINE):
            # 如果没有数字列表，尝试分段
            sentences = re.split(r'(?<=[。！？])\s+', answer)
            if len(sentences) > 1:
                answer = '\n'.join(f"{i + 1}. {s}" for i, s in enumerate(sentences) if s.strip())

        # 3. 清理重复内容
        lines = answer.split('\n')
        seen = set()
        unique_lines = []
        for line in lines:
            stripped = line.strip()
            if stripped and stripped not in seen:
                seen.add(stripped)
                unique_lines.append(line)

        return '\n'.join(unique_lines)