"""
对话路由
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from api.models.schemas import ChatRequest, ChatResponse
from app.dependencies import get_rag_pipeline

router = APIRouter()


@router.post("/", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    对话接口
    """
    try:
        rag = get_rag_pipeline()

        if request.stream:
            return StreamingResponse(
                rag.query(request.question, stream=True),
                media_type="text/event-stream"
            )

        result = rag.query(
            question=request.question,
            history=request.history
        )

        return ChatResponse(**result)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/stream")
async def chat_stream(request: ChatRequest):
    """
    流式对话接口
    """
    try:
        rag = get_rag_pipeline()

        async def event_generator():
            for chunk in rag.query(request.question, stream=True):
                yield f"data: {chunk}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream"
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))