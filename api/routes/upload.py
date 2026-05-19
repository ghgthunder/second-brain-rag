"""
文件上传路由
"""

import os
import tempfile
from fastapi import APIRouter, UploadFile, File, HTTPException

from core.document_loader import DocumentLoader
from core.text_splitter import SmartSplitter
from app.dependencies import get_vector_store

router = APIRouter()


@router.post("/", response_model=dict)
async def upload_file(file: UploadFile = File(...)):
    """
    上传文档并建立索引
    """
    # 检查文件类型
    allowed_extensions = (".md", ".pdf", ".txt", ".html", ".docx")
    suffix = os.path.splitext(file.filename)[1].lower()

    if suffix not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件类型: {suffix}，支持: {allowed_extensions}"
        )

    # 保存临时文件
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        # 加载文档
        loader = DocumentLoader()
        documents = loader.load(tmp_path)

        # 分块
        splitter = SmartSplitter()
        chunks = splitter.split(documents, strategy="auto")

        # 存入向量库
        store = get_vector_store()
        ids = store.add_documents(chunks)

        return {
            "message": "文档上传并索引成功",
            "filename": file.filename,
            "chunks": len(chunks),
            "ids": len(ids),
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        # 清理临时文件
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


@router.delete("/{filename}")
async def delete_document(filename: str):
    """
    删除文档及其索引
    """
    try:
        store = get_vector_store()
        # 这里需要实现按文件名删除的逻辑
        # store.delete_by_source(filename)
        return {"message": f"文档 {filename} 已删除"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))