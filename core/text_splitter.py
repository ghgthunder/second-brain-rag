"""
智能分块策略
LangChain 1.x 版本
"""

from typing import List, Literal
from langchain_core.documents import Document
from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
    MarkdownHeaderTextSplitter,
)


class SmartSplitter:
    """
    根据文档类型选择最佳分块策略
    """

    def split(
        self,
        documents: List[Document],
        strategy: Literal["auto", "markdown", "recursive", "semantic"] = "auto"
    ) -> List[Document]:

        if strategy == "auto":
            return self._auto_split(documents)

        splitter = self._get_splitter(strategy)
        return splitter.split_documents(documents)

    def _auto_split(self, documents: List[Document]) -> List[Document]:
        """自动选择策略"""
        results = []

        for doc in documents:
            doc_type = doc.metadata.get("doc_type", "")

            if doc_type == "markdown" and doc.metadata.get("heading_level"):
                chunks = self._split_markdown_by_headers([doc])
            else:
                chunks = self._split_recursive([doc])

            for i, chunk in enumerate(chunks):
                chunk.metadata.update({
                    "chunk_index": i,
                    "chunk_strategy": "header" if doc_type == "markdown" else "recursive",
                })

            results.extend(chunks)

        return results

    def _split_markdown_by_headers(self, documents: List[Document]) -> List[Document]:
        """按 Markdown 标题分块"""
        splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=[
                ("#", "header_1"),
                ("##", "header_2"),
                ("###", "header_3"),
            ]
        )
        return splitter.split_text(documents[0].page_content)

    def _split_recursive(self, documents: List[Document]) -> List[Document]:
        """递归分块（中文优化）"""
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=512,
            chunk_overlap=50,
            separators=[
                "\n\n",
                "\n",
                "。", "．", ".", "！", "？",
                "；", ";",
                "，", ",", "、",
                " ", "",
            ],
            length_function=len,
            is_separator_regex=False,
        )
        return splitter.split_documents(documents)

    def _get_splitter(self, strategy: str):
        raise NotImplementedError(f"策略 {strategy} 未实现")