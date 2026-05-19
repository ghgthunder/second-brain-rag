"""
LLM 调用链封装
面试点：如何管理 Prompt？→ 模板化、版本化、A/B测试
"""

from typing import List, Dict, Optional, AsyncIterator
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from langchain_core.messages import HumanMessage, AIMessage
from langchain_ollama import OllamaLLM

from core.config import get_settings


class LLMChain:
    """
    LLM 调用链管理
    支持：单轮对话、多轮对话、流式输出
    """

    def __init__(self):
        settings = get_settings()
        self.llm = OllamaLLM(
            model=settings.OLLAMA_MODEL,
            base_url=settings.OLLAMA_BASE_URL,
            temperature=0.3,
            num_ctx=4096,
        )

    def chat(
            self,
            prompt: str,
            history: Optional[List[Dict]] = None,
            system_prompt: Optional[str] = None
    ) -> str:
        """
        单轮对话
        """
        messages = []

        if system_prompt:
            messages.append(("system", system_prompt))

        # 添加历史
        if history:
            for h in history:
                messages.append(("human", h["user"]))
                messages.append(("ai", h["assistant"]))

        messages.append(("human", prompt))

        chat_prompt = ChatPromptTemplate.from_messages(messages)
        chain = chat_prompt | self.llm | StrOutputParser()

        return chain.invoke({})

    def stream_chat(
            self,
            prompt: str,
            history: Optional[List[Dict]] = None
    ) -> AsyncIterator[str]:
        """
        流式对话
        """
        messages = [("human", prompt)]
        chat_prompt = ChatPromptTemplate.from_messages(messages)
        chain = chat_prompt | self.llm

        for chunk in chain.stream({}):
            yield chunk

    def summarize(self, text: str, max_length: int = 200) -> str:
        """
        文本摘要
        """
        prompt = f"""
请将以下文本总结为{max_length}字以内的摘要：

{text}

摘要：
"""
        return self.llm.invoke(prompt).strip()

    def extract_keywords(self, text: str, top_k: int = 5) -> List[str]:
        """
        关键词提取
        """
        prompt = f"""
从以下文本中提取{top_k}个关键词，用逗号分隔：

{text}

关键词：
"""
        result = self.llm.invoke(prompt).strip()
        return [k.strip() for k in result.split(",") if k.strip()]