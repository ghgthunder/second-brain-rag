# Second Brain RAG

个人知识库 RAG 系统，基于 LangChain + Qdrant + Ollama + Xinference。

## 架构亮点

- **混合检索**：向量相似度 + 关键词匹配 + RRF 融合
- **智能分块**：根据文档类型自动选择分块策略（Markdown 按标题、PDF 按页面）
- **上下文压缩**：减少 Token 消耗，提升生成质量
- **实时同步**：监控文件变化，增量更新索引
- **引用溯源**：每个回答标注来源，减少幻觉

## 快速开始

### 1. 启动依赖服务

```bash
# Qdrant
docker-compose up -d qdrant

# Ollama
ollama pull qwen2.5:7b

# Xinference (Podman)
# 部署 BGE-M3 embedding 模型