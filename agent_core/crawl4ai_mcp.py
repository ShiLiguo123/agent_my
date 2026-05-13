"""
crawl4ai MCP 客户端工具
======================
通过 MCP 协议调用已有的 crawl4ai MCP Server，
提供网页爬取、搜索、IOC 提取等功能。

MCP Server 位置: ~/.hermes/scripts/crawl4ai_mcp_server.py
"""

import json
import subprocess
import sys
import os
import uuid
from typing import Optional

from agent_core.tools import ToolParameter, registry


MCP_SERVER_SCRIPT = os.path.expanduser("~/.hermes/scripts/crawl4ai_mcp_server.py")
MCP_PYTHON = os.path.expanduser("~/.venvs/crawl4ai2/bin/python3")


def _call_mcp_tool(tool_name: str, arguments: dict, timeout: int = 60) -> str:
    """
    调用 MCP 工具（完整 MCP 协议握手）
    
    流程: initialize → notifications/initialized → tools/call
    """
    if not os.path.exists(MCP_SERVER_SCRIPT):
        return f"[MCP 错误] 找不到 MCP Server: {MCP_SERVER_SCRIPT}"
    if not os.path.exists(MCP_PYTHON):
        return f"[MCP 错误] 找不到 Python: {MCP_PYTHON}"
    
    try:
        proc = subprocess.Popen(
            [MCP_PYTHON, MCP_SERVER_SCRIPT],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        
        def _send(method, params=None, req_id=1):
            msg = {"jsonrpc": "2.0", "id": req_id, "method": method}
            if params:
                msg["params"] = params
            proc.stdin.write(json.dumps(msg) + "\n")
            proc.stdin.flush()
        
        def _recv():
            line = proc.stdout.readline()
            if line:
                return json.loads(line.strip())
            return None
        
        # Step 1: Initialize
        _send("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "deepsearcher-agent", "version": "1.0"},
        }, 1)
        resp = _recv()
        if not resp or "result" not in resp:
            proc.kill()
            return f"[MCP 错误] 初始化失败: {resp}"
        
        # Step 2: Initialized notification (no "id" field for notifications)
        proc.stdin.write(json.dumps({
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
        }) + "\n")
        proc.stdin.flush()
        
        # Step 3: Call tool
        _send("tools/call", {"name": tool_name, "arguments": arguments}, 3)
        resp = _recv()
        
        proc.stdin.close()
        proc.wait(timeout=5)
        
        if resp and "result" in resp:
            content = resp["result"].get("content", [])
            texts = [c.get("text", "") for c in content if c.get("type") == "text"]
            return "\n".join(texts) if texts else str(resp["result"])
        elif resp and "error" in resp:
            return f"[MCP 错误] {resp['error'].get('message', str(resp['error']))}"
        
        return "[MCP] 无返回结果"
        
    except subprocess.TimeoutExpired:
        proc.kill()
        return f"[MCP 超时] 工具 {tool_name} 执行超过 {timeout} 秒"
    except Exception as e:
        try: proc.kill()
        except: pass
        return f"[MCP 异常] {str(e)}"


def crawl_url(url: str, word_count_threshold: int = 10) -> str:
    """
    爬取单个 URL 并返回 Markdown 内容
    
    Args:
        url: 目标网页 URL
        word_count_threshold: 最小单词数阈值（默认10）
    """
    result = _call_mcp_tool("crawl_url", {
        "url": url,
        "word_count_threshold": word_count_threshold,
    })
    return f"## 网页内容\n{result[:3000]}"


def crawl_url_json(url: str) -> str:
    """
    爬取 URL 并返回结构化 JSON（含 IOC 提取）
    适用于安全分析、威胁情报采集
    
    Args:
        url: 目标网页 URL
    """
    result = _call_mcp_tool("crawl_url_json", {"url": url})
    try:
        data = json.loads(result)
        # 格式化输出
        output_parts = [f"## 页面信息"]
        output_parts.append(f"- 标题: {data.get('title', 'N/A')}")
        output_parts.append(f"- 来源: {data.get('host', 'N/A')}")
        output_parts.append(f"- 时间: {data.get('time', 'N/A')}")
        
        body = data.get('body_text', '')[:500]
        if body:
            output_parts.append(f"\n### 正文摘要\n{body}")
        
        ioc = data.get('ioc', {})
        if any(ioc.values()):
            output_parts.append(f"\n### 提取的 IOC")
            for ioc_type, ioc_values in ioc.items():
                if ioc_values:
                    output_parts.append(f"- {ioc_type}: {', '.join(ioc_values[:5])}")
                    if len(ioc_values) > 5:
                        output_parts.append(f"  ... 还有 {len(ioc_values)-5} 个")
        
        return "\n".join(output_parts)
    except json.JSONDecodeError:
        return f"## 爬取结果\n{result[:2000]}"


def search_and_crawl(query: str, max_results: int = 3) -> str:
    """
    搜索互联网并爬取结果
    
    Args:
        query: 搜索关键词
        max_results: 爬取的结果数量（默认3）
    """
    result = _call_mcp_tool("search_and_crawl", {
        "query": query,
        "max_results": max_results,
    })
    return f"## 搜索结果\n{result[:3000]}"


# ===== 注册工具 =====

registry.register(
    name="web_crawl",
    description="爬取网页获取 Markdown 内容。适用于阅读文章、文档、新闻等。",
    handler=crawl_url,
    parameters=[
        ToolParameter(name="url", type="string", description="目标网页 URL"),
        ToolParameter(name="word_count_threshold", type="integer", description="最小单词数阈值", required=False),
    ],
)

registry.register(
    name="web_crawl_json",
    description="爬取网页并提取结构化信息（含 IOC 指标提取）。适用于安全分析、威胁情报。",
    handler=crawl_url_json,
    parameters=[
        ToolParameter(name="url", type="string", description="目标网页 URL"),
    ],
)

registry.register(
    name="web_search_crawl",
    description="搜索互联网并爬取结果。适用于查找最新信息、新闻、资料。",
    handler=search_and_crawl,
    parameters=[
        ToolParameter(name="query", type="string", description="搜索关键词"),
        ToolParameter(name="max_results", type="integer", description="返回结果数量", required=False),
    ],
)
