from pydantic import BaseModel
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from contextlib import asynccontextmanager
import tempfile
import os

from app.config import get_settings
from core.document_loader import DocumentLoader
from core.text_splitter import SmartSplitter
from core.vector_store import SecondBrainStore
from core.rag_pipeline import SecondBrainRAG

# 全局实例
store: SecondBrainStore = None
rag: SecondBrainRAG = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global store, rag
    store = SecondBrainStore()
    rag = SecondBrainRAG()
    yield


app = FastAPI(
    title="Second Brain RAG",
    description="个人知识库 RAG 系统",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
# ========== Pydantic 模型 ==========

class ChatRequest(BaseModel):
    question: str
    stream: bool = False


class UploadResponse(BaseModel):
    message: str
    filename: str
    chunks: int
    ids: int


# ========== 路由 ==========

@app.get("/")
async def root():
    return {
        "message": "Second Brain RAG API",
        "docs": "访问 /docs 查看 API 文档",
        "version": "1.0.0"
    }

@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "ok", "vector_store": "connected"}

@app.get("/stats")
async def stats():
    """知识库统计"""
    try:
        collection = store.client.get_collection(store.collection)
        return {
            "total_documents": collection.points_count,
            "collection": store.collection,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload",response_model=UploadResponse)
async def upload_file(file: UploadFile = File(...)):
    """上传文档并索引"""
    suffix = os.path.splitext(file.filename)[1].lower()
    allowed = (".md", ".pdf", ".txt", ".html", ".docx")
    if suffix not in allowed:
        raise HTTPException(400, f"不支持: {suffix}")

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        loader = DocumentLoader()
        docs = loader.load(tmp_path)

        splitter = SmartSplitter()
        chunks = splitter.split(docs, strategy="auto")

        ids = store.add_documents(chunks)

        # return {
        #     "message": "上传成功",
        #     "filename": file.filename,
        #     "chunks": len(chunks),
        #     "ids": len(ids),
        # }
        return UploadResponse(
            message="上传成功",
            filename=file.filename,
            chunks=len(chunks),
            ids=len(ids),
        )
    finally:
        os.unlink(tmp_path)

import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

logger.info("=== 测试日志 ===")  # 这行会在启动时打印


@app.post("/chat")
async def chat(request: ChatRequest):
    logger.info(f"收到 chat 请求: {request.question[:20]}...")
    """
    对话接口 - 接收 JSON Body
    """
    try:
        if request.stream:
            return StreamingResponse(
                rag.query(request.question, stream=True),
                media_type="text/event-stream"
            )

        result = rag.query(question=request.question)
        logger.info(f"查询完成，回答长度: {len(result['answer'])}")
        return result

    except Exception as e:
        logger.error(f"错误: {e}")
        raise HTTPException(500, detail=str(e))


@app.get("/search")
async def search(q: str, k: int = 5):
    """纯检索接口（调试用）"""
    docs = store.hybrid_search(q, k=k)
    return {
        "query": q,
        "results": [
            {
                "content": d.page_content[:200] + "...",
                "metadata": d.metadata,
            }
            for d in docs
        ]
    }


@app.get("/stats")
async def stats():
    """知识库统计"""
    collection = store.client.get_collection(store.collection)
    return {
        "total_documents": collection.points_count,
        "collection": store.collection,
    }

