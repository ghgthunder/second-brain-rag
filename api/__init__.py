"""
API 层
"""
from fastapi import APIRouter

api_router = APIRouter()

from api.routes import upload, chat, search, graph

api_router.include_router(upload.router, prefix="/upload", tags=["upload"])
api_router.include_router(chat.router, prefix="/chat", tags=["chat"])
api_router.include_router(search.router, prefix="/search", tags=["search"])
api_router.include_router(graph.router, prefix="/graph", tags=["graph"])