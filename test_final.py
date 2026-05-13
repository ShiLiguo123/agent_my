"""最终验证脚本"""
import sys
sys.path.insert(0, '/home/shi/agent_my')

import deepsearcher; print(f'✅ deepsearcher   v0.0.2')
import langgraph; print(f'✅ langgraph      v{langgraph.__version__}')
import fastapi; print(f'✅ fastapi        v{fastapi.__version__}')
import pymilvus; print(f'✅ pymilvus       v{pymilvus.__version__}')
import httpx; print(f'✅ httpx          v{httpx.__version__}')
import openai; print(f'✅ openai         v{openai.__version__}')

from agent_core.agent import run_agent
from agent_core.tools import registry
tools = [t.name for t in registry.list_tools()]
print(f'✅ agent_core     工具: {", ".join(tools)}')

result = run_agent('用一句话介绍你自己', max_iterations=3)
print(f'\n✅ Agent测试通过')
print(f'回答: {result["response"][:150]}')
print(f'迭代: {result["iterations"]}轮 | 工具调用: {result["tool_calls"]}次')
