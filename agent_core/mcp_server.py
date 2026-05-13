"""
MCP Server - 将 Agent 能力暴露为 MCP 协议
=========================================
遵循 Model Context Protocol 标准
"""

import json
import sys
from typing import Any, Dict, List

from agent_core.agent import create_agent, run_agent
from agent_core.tools import registry
from agent_core.rag_tool import rag_search, web_search


def serve_stdio():
    """
    启动 MCP stdio Server
    
    遵循 MCP 协议，通过 stdin/stdout 通信
    请求格式：{"type": "call_tool", "name": "...", "arguments": {...}}
    """
    # 构建 MCP 工具列表
    mcp_tools = []
    for t in registry.list_tools():
        mcp_tools.append({
            "name": t.name,
            "description": t.description,
            "inputSchema": {
                "type": "object",
                "properties": {
                    p.name: {"type": p.type, "description": p.description}
                    for p in t.parameters
                },
                "required": [p.name for p in t.parameters if p.required],
            },
        })
    
    # 添加 agent 主工具
    mcp_tools.append({
        "name": "agent_run",
        "description": "运行 AI Agent 处理复杂任务，自动使用 RAG 检索、Web 搜索等工具",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "用户任务描述"},
                "max_iterations": {"type": "integer", "description": "最大迭代次数", "default": 10},
            },
            "required": ["task"],
        },
    })
    
    # 发送 tools list
    response = {
        "jsonrpc": "2.0",
        "result": {
            "tools": mcp_tools,
        },
    }
    print(json.dumps(response), flush=True)
    
    # 持续处理请求
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue
        
        if request.get("method") == "tools/call":
            params = request.get("params", {})
            name = params.get("name", "")
            arguments = params.get("arguments", {})
            
            if name == "agent_run":
                task = arguments.get("task", "")
                max_iter = arguments.get("max_iterations", 10)
                result = run_agent(task, max_iterations=max_iter)
                content = result.get("response", "")
            elif name == "rag_search":
                content = rag_search(**arguments)
            elif name == "web_search":
                content = web_search(**arguments)
            else:
                # 查找注册的工具
                tool = registry.get(name)
                if tool:
                    content = tool.execute(**arguments)
                else:
                    content = f"未知工具: {name}"
            
            response = {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": {
                    "content": [
                        {"type": "text", "text": content}
                    ],
                },
            }
            print(json.dumps(response), flush=True)
