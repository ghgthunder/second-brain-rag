"""
知识图谱服务
面试点：如何从非结构化文本构建图谱？→ NER + 关系抽取
"""

from typing import List, Dict, Set, Tuple
from collections import defaultdict


class KnowledgeGraphService:
    """
    简易知识图谱
    基于共现和关键词提取构建
    """

    def __init__(self):
        self.entities: Set[str] = set()
        self.relations: List[Tuple[str, str, str]] = []  # (entity1, relation, entity2)
        self.entity_docs: Dict[str, List[str]] = defaultdict(list)

    def extract_entities(self, text: str) -> List[str]:
        """
        提取实体（简单实现：名词短语）
        面试点：实际项目中会用 NER 模型（如 spaCy, HanLP）
        """
        # 这里简化处理，实际可用 LLM 抽取
        import re

        # 提取引号内容、书名号内容作为实体
        entities = []

        # 书名号
        entities.extend(re.findall(r'《(.+?)》', text))

        # 引号
        entities.extend(re.findall(r'"(.+?)"', text))

        # 大写字母开头的连续词（英文术语）
        entities.extend(re.findall(r'\b[A-Z][a-zA-Z]*(?:\s+[A-Z][a-zA-Z]*)+\b', text))

        return list(set(entities))

    def build_from_documents(self, documents: List[Dict]):
        """
        从文档构建图谱
        """
        for doc in documents:
            text = doc.get("content", "")
            source = doc.get("source", "")

            # 提取实体
            doc_entities = self.extract_entities(text)

            # 记录实体出现位置
            for entity in doc_entities:
                self.entities.add(entity)
                self.entity_docs[entity].append(source)

            # 构建共现关系
            for i, e1 in enumerate(doc_entities):
                for e2 in doc_entities[i + 1:]:
                    if e1 != e2:
                        self.relations.append((e1, "co-occur", e2))

    def get_entities(self) -> List[Dict]:
        """获取所有实体"""
        return [
            {
                "name": e,
                "doc_count": len(self.entity_docs[e]),
                "sources": self.entity_docs[e][:5]  # 最多5个来源
            }
            for e in self.entities
        ]

    def get_relations(self) -> List[Dict]:
        """获取所有关系"""
        return [
            {
                "source": r[0],
                "relation": r[1],
                "target": r[2]
            }
            for r in self.relations
        ]

    def query_entity(self, entity: str) -> Dict:
        """查询实体关联"""
        related = []
        for r in self.relations:
            if r[0] == entity:
                related.append({"entity": r[2], "relation": r[1]})
            elif r[2] == entity:
                related.append({"entity": r[0], "relation": r[1]})

        return {
            "entity": entity,
            "related_entities": related,
            "sources": self.entity_docs.get(entity, [])
        }