"""
多格式文档加载器
面试点：如何处理不同格式的解析质量？PDF 保留结构、图片 OCR、网页去噪
"""

from pathlib import Path
from typing import List, Union, Optional
from dataclasses import dataclass
import logging

from langchain_core.documents import Document

logger = logging.getLogger(__name__)


@dataclass
class ParsedDocument:
    """统一解析结果"""
    content: str
    metadata: dict
    chunks: List[str] = None  # 预分块结果


class DocumentLoader:
    """
    支持格式：Markdown, PDF, TXT, HTML, DOCX
    面试亮点：PDF 用 marker 保留标题层级，图片做 OCR
    """

    SUPPORTED = {
        ".md": "_load_markdown",
        ".pdf": "_load_pdf",
        ".txt": "_load_text",
        ".html": "_load_html",
        ".docx": "_load_docx",
    }

    def load(self, file_path: Union[str, Path]) -> List[Document]:
        path = Path(file_path)
        ext = path.suffix.lower()

        if ext not in self.SUPPORTED:
            raise ValueError(f"不支持格式: {ext}")

        loader_name = self.SUPPORTED[ext]
        documents = getattr(self, loader_name)(path)

        # 统一添加元数据
        for doc in documents:
            doc.metadata.update({
                "source": str(path),
                "filename": path.name,
                "extension": ext,
                "file_size": path.stat().st_size,
            })

        logger.info(f"加载 {path.name}: {len(documents)} 个文档片段")
        return documents

    def _load_markdown(self, path: Path) -> List[Document]:
        """Markdown：保留标题层级作为元数据"""
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()

        # 解析标题层级
        import re
        headers = re.findall(r'^(#{1,6})\s+(.+)$', content, re.MULTILINE)
        title = headers[0][1] if headers else path.stem

        # 按标题分块（保持结构）
        sections = re.split(r'\n(?=#{1,6}\s)', content)
        documents = []

        for section in sections:
            if not section.strip():
                continue

            # 提取当前章节标题
            h_match = re.match(r'^(#{1,6})\s+(.+)$', section, re.MULTILINE)
            level = len(h_match.group(1)) if h_match else 0
            heading = h_match.group(2) if h_match else ""

            documents.append(Document(
                page_content=section.strip(),
                metadata={
                    "title": title,
                    "heading": heading,
                    "heading_level": level,
                    "doc_type": "markdown",
                }
            ))

        return documents

    def _load_pdf(self, path: Path) -> List[Document]:
        """
        PDF 解析：推荐用 marker（保留布局）或 pymupdf
        面试点：如何处理扫描版 PDF？→ OCR (pytesseract/easyocr)
        """
        try:
            # 优先用 marker（质量更好，保留表格、公式）
            from marker.converters.pdf import PdfConverter
            from marker.models import create_model_dict

            converter = PdfConverter(artifact_dict=create_model_dict())
            rendered = converter(str(path))
            text = rendered.markdown

            # 按页面/章节分块
            pages = text.split("\n\n---\n\n")  # marker 的分页标记

            documents = []
            for i, page in enumerate(pages):
                if page.strip():
                    documents.append(Document(
                        page_content=page.strip(),
                        metadata={
                            "page": i + 1,
                            "doc_type": "pdf",
                        }
                    ))
            return documents

        except ImportError:
            # 降级：用 pymupdf
            from langchain_community.document_loaders import PyMuPDFLoader
            loader = PyMuPDFLoader(str(path))
            return loader.load()

    def _load_text(self, path: Path) -> List[Document]:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        return [Document(
            page_content=content,
            metadata={"doc_type": "text"}
        )]

    def _load_html(self, path: Path) -> List[Document]:
        """HTML：去除导航、广告等噪声"""
        from bs4 import BeautifulSoup

        with open(path, "r", encoding="utf-8") as f:
            soup = BeautifulSoup(f.read(), "html.parser")

        # 去除噪声标签
        for tag in soup.find_all(["nav", "footer", "aside", "script", "style"]):
            tag.decompose()

        # 提取正文
        article = soup.find("article") or soup.find("main") or soup.find("body")
        text = article.get_text(separator="\n", strip=True) if article else ""

        return [Document(
            page_content=text,
            metadata={
                "title": soup.title.string if soup.title else path.stem,
                "doc_type": "html",
            }
        )]

    def _load_docx(self, path: Path) -> List[Document]:
        from langchain_community.document_loaders import UnstructuredWordDocumentLoader
        loader = UnstructuredWordDocumentLoader(str(path))
        return loader.load()