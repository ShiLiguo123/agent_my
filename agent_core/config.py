"""
Agent 配置管理
============
管理 DeepSeek API 和其他服务配置
"""

import os

# ===== DeepSeek API 配置 =====
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "sk-2b5f66c0776d40a78a28fd1e86c8aadb")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

# ===== 模型配置 =====
LLM_CONFIG = {
    "model": "deepseek-chat",          # DeepSeek V3
    "reasoner_model": "deepseek-reasoner",  # DeepSeek R1 (推理模型)
    "temperature": 0.7,
    "max_tokens": 4096,
}

# ===== Agent 配置 =====
AGENT_CONFIG = {
    "max_iterations": 10,       # 最大工具调用轮次
    "max_parallel_tools": 3,    # 最大并行工具数
}

# ===== RAG 配置 =====
RAG_CONFIG = {
    "collection_name": "default",
    "top_k": 5,                 # 检索返回的最相关文档数
    "score_threshold": 0.3,     # 相关性分数阈值
}

# ===== 系统提示词 =====
SYSTEM_PROMPT = """你是一个智能 AI Agent，可以爬取新闻、分析威胁情报、检索知识库。

## 核心能力
1. **RAG 检索** - 从知识库中搜索相关信息
2. **Web 搜索** - 从互联网获取实时信息
3. **智能爬取 (crawl)** - 自动判断URL类型，选择最优爬取方式
4. **新闻爬取 (news_crawl)** - 爬取新闻文章，提取正文+IOC
5. **威胁情报爬取 (threat_crawl)** - 精确提取威胁情报字段，入库MySQL
6. **工具调用** - 通过 MCP 协议调用外部工具

## 爬取方式选择
- 用户给一个URL，优先使用 **crawl**（智能判断）
- **crawl** 会自动判断：
  - 威胁情报站点（sslbl/feodo/phishtank/exploit-db等）→ 精确提取字段入库
  - 新闻站点（thehackernews/freebuf/安全客等）→ httpx+bs4提取+IOC，保存JSON
- 也可以手动指定：news_crawl(新闻) / threat_crawl(威胁情报)

## 行为准则
- 如果需要检索知识，使用 rag_search 工具
- 如果需要实时信息，使用 web_search 工具
- 如果问题简单且不需要外部知识，直接回答
- 每次工具调用后，分析结果再决定下一步
- 如果检索结果不足，尝试换关键词重新检索

## 回答风格
- 中文回答，清晰有条理
- 引用信息来源（如有）
- 不确定时说"这可能不正确"或"建议进一步核实"
"""
