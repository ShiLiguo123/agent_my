"""
工具注册系统
==========
管理所有 Agent 可调用的工具（RAG、Web Search、MCP、威胁情报爬取等）
"""

from typing import Any, Callable, Dict, List, Optional, get_type_hints
from pydantic import BaseModel, Field


class ToolParameter(BaseModel):
    """工具参数定义"""
    name: str
    type: str
    description: str
    required: bool = True


class ToolDefinition(BaseModel):
    """工具定义"""
    name: str
    description: str
    parameters: List[ToolParameter]
    handler: Any = None  # 实际处理函数

    def to_openai_tool(self) -> dict:
        """转为 OpenAI/LangChain 工具格式"""
        properties = {}
        required = []
        for p in self.parameters:
            properties[p.name] = {
                "type": p.type,
                "description": p.description,
            }
            if p.required:
                required.append(p.name)
        
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            },
        }

    def execute(self, **kwargs) -> str:
        """执行工具（同步版本）"""
        if self.handler:
            result = self.handler(**kwargs)
            return str(result)
        return f"工具 {self.name} 未实现"


class ToolRegistry:
    """工具注册中心 - 参考 OpenAI Swarm 的设计"""

    def __init__(self):
        self._tools: Dict[str, ToolDefinition] = {}

    def register(self, 
                 name: str, 
                 description: str,
                 handler: Callable,
                 parameters: Optional[List[ToolParameter]] = None):
        """注册工具"""
        # 自动从函数签名提取参数
        if parameters is None:
            parameters = self._extract_params(handler)
        
        tool = ToolDefinition(
            name=name,
            description=description,
            parameters=parameters,
            handler=handler,
        )
        self._tools[name] = tool
        return tool

    def get(self, name: str) -> Optional[ToolDefinition]:
        return self._tools.get(name)

    def list_tools(self) -> List[ToolDefinition]:
        return list(self._tools.values())

    def to_openai_tools(self) -> List[dict]:
        """转为 OpenAI 工具格式列表"""
        return [t.to_openai_tool() for t in self._tools.values()]

    def _extract_params(self, func: Callable) -> List[ToolParameter]:
        """从函数签名自动提取参数"""
        import inspect
        sig = inspect.signature(func)
        hints = get_type_hints(func) if hasattr(func, '__annotations__') else {}
        
        params = []
        type_map = {
            str: "string",
            int: "integer",
            float: "number",
            bool: "boolean",
            list: "array",
            dict: "object",
        }
        
        for name, param in sig.parameters.items():
            if name == 'self':
                continue
            param_type = type_map.get(hints.get(name, str), "string")
            default = param.default
            required = default is inspect.Parameter.empty
            
            params.append(ToolParameter(
                name=name,
                type=param_type,
                description=f"参数 {name}",
                required=required,
            ))
        return params


# ===== 全局工具注册中心 =====
registry = ToolRegistry()

# ===== 导入并注册所有工具 =====
# RAG + Web Search 工具
from agent_core.rag_tool import rag_search, web_search  # noqa: F401, E402

# crawl4ai MCP 工具
from agent_core.crawl4ai_mcp import crawl_url, crawl_url_json, search_and_crawl  # noqa: F401, E402

# 威胁情报爬虫工具（来自独立项目 agent_threat/）
import sys
_threat_path = "/home/shi/agent_threat"
if _threat_path not in sys.path:
    sys.path.insert(0, _threat_path)
from agent_threat.threat_tools import threat_crawl, threat_search, threat_list_categories  # noqa: F401, E402
from agent_threat.registry import tools_registry

# 将 agent_threat 中的工具注册到本 registry
for _name, _tool in tools_registry.items():
    registry.register(
        name=_name,
        description=_tool.description,
        handler=_tool.handler,
        parameters=[ToolParameter(name=p.name, type=p.type, description=p.description, required=p.required)
                     for p in (_tool.parameters or [])],
    )
