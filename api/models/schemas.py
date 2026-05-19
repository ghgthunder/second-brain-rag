"""
Pydantic 数据模型
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class DocumentInfo(BaseModel):
    """文档信息"""
    content: str = Field(..., description="文档内容摘要")
    source: str = Field(..., description="来源文件")
    score: Optional[float] = Field(None, description="相似度分数")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")


class UploadResponse(BaseModel):
    """上传响应"""
    message: str
    filename: str
    chunks: int
    ids: int


class ChatRequest(BaseModel):
    """对话请求"""
    question: str = Field(..., description="用户问题")
    history: Optional[List[Dict[str, str]]] = Field(
        default=None,
        description="历史对话"
    )
    stream: bool = Field(default=False, description="是否流式输出")


class ChatResponse(BaseModel):
    """对话响应"""
    answer: str
    sources: List[Dict[str, Any]]
    confidence: str
    retrieved_count: int


class SearchResponse(BaseModel):
    """搜索响应"""
    query: str
    results: List[DocumentInfo]


class StatsResponse(BaseModel):
    """统计信息"""
    total_documents: int
    collection: str
    version: str = "1.0.0"