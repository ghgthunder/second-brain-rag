"""
知识图谱路由
"""

from fastapi import APIRouter
from services.knowledge_graph import KnowledgeGraphService

router = APIRouter()


@router.get("/entities")
async def get_entities():
    """
    获取知识图谱实体
    """
    service = KnowledgeGraphService()
    return service.get_entities()


@router.get("/relations")
async def get_relations():
    """
    获取实体关系
    """
    service = KnowledgeGraphService()
    return service.get_relations()


@router.get("/query")
async def query_graph(entity: str):
    """
    查询实体关联
    """
    service = KnowledgeGraphService()
    return service.query_entity(entity)