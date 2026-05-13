"""
RAG 工具 - 集成 deep-searcher 检索能力
=====================================
"""

from typing import List, Optional

from agent_core.tools import ToolParameter, registry
from agent_core.config import RAG_CONFIG


def rag_search(query: str, top_k: Optional[int] = None) -> str:
    """
    知识库检索 - 使用 deep-searcher 的 RAG 流水线
    
    流程: query → embedding → vector DB search → rerank → LLM answer
    
    Args:
        query: 搜索查询
        top_k: 返回的相关文档数量
    """
    top_k = top_k or RAG_CONFIG["top_k"]
    
    try:
        # 导入 deep-searcher
        from deepsearcher import configuration
        from deepsearcher.online_query import query as ds_query
        
        # 执行 RAG 检索
        answer, references, tokens = ds_query(query)
        
        # 格式化结果
        result_parts = [f"## 检索结果\n"]
        result_parts.append(f"### 回答\n{answer}\n")
        
        if references:
            result_parts.append(f"### 参考来源 ({len(references)} 条)\n")
            for i, ref in enumerate(references[:top_k], 1):
                source = getattr(ref, 'source', getattr(ref, 'metadata', {}).get('source', 'Unknown'))
                content = getattr(ref, 'content', str(ref))[:300]
                result_parts.append(f"{i}. [{source}]\n   {content}...\n")
        
        return "\n".join(result_parts)
        
    except ImportError:
        return "[RAG 不可用] deep-searcher 未安装。请运行: pip install -e /home/shi/agent_my"
    except Exception as e:
        return f"[RAG 错误] {str(e)}"


def web_search(query: str) -> str:
    """
    互联网搜索 - 爬取网页获取实时信息
    
    Args:
        query: 搜索关键词或 URL
    """
    try:
        # 尝试使用 crawl4ai MCP
        import subprocess
        import json
        
        # 通过 MCP 调用 crawl4ai
        result = subprocess.run(
            ["python3", "-c", f"""
from crawl4ai import AsyncWebCrawler
import asyncio

async def search():
    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(url="https://www.google.com/search?q={query.replace(' ', '+')}")
        return result.markdown[:2000] if result.markdown else "无结果"

print(asyncio.run(search()))
"""],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode == 0 and result.stdout.strip():
            return f"## 搜索结果\n{result.stdout.strip()[:2000]}"
        return "[Web 搜索] 暂无结果"
        
    except Exception as e:
        return f"[Web 搜索错误] {str(e)}"


# ===== 注册工具 =====

registry.register(
    name="rag_search",
    description="从本地知识库中检索相关信息。适用于回答基于文档/数据的问题。",
    handler=rag_search,
    parameters=[
        ToolParameter(name="query", type="string", description="搜索查询"),
        ToolParameter(name="top_k", type="integer", description="返回文档数（默认5）", required=False),
    ],
)

registry.register(
    name="web_search",
    description="搜索互联网获取实时信息。适用于查找最新新闻、数据等。",
    handler=web_search,
    parameters=[
        ToolParameter(name="query", type="string", description="搜索关键词"),
    ],
)
