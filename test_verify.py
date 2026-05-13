"""最终验证脚本"""
import sys
sys.path.insert(0, '/home/shi/agent_my')

import deepsearcher; print(f'✅ deepsearcher   OK')
import langgraph; print(f'✅ langgraph      OK')
import pymilvus; print(f'✅ pymilvus       OK')
import httpx; print(f'✅ httpx          OK')
import openai; print(f'✅ openai         OK')

from agent_core.agent import run_agent
from agent_core.tools import registry
tools = [t.name for t in registry.list_tools()]
print(f'✅ agent_core     工具: {", ".join(tools)}')

result = run_agent('用一句话介绍你自己', max_iterations=3)
print(f'✅ Agent测试通过 | 回答: {result["response"][:80]}')
