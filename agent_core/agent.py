"""
LangGraph Agent 主循环
=====================
基于 LangGraph StateGraph 的 ReAct Agent

设计参考:
- LangGraph ReAct Agent 模式
- Anthropic "Building Effective Agents" 的 chain-of-thought
- OpenAI Swarm 的轻量 Agent 定义
"""

import json
import logging
from typing import Annotated, Dict, List, Literal, Optional, TypedDict
from datetime import datetime

from agent_core.config import (
    DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, LLM_CONFIG,
    AGENT_CONFIG, SYSTEM_PROMPT,
)
from agent_core.tools import registry
from agent_core.rag_tool import rag_search, web_search
from agent_core import crawl4ai_mcp  # ← 接入 crawl4ai MCP Server

logger = logging.getLogger(__name__)


# ===== Agent 状态定义 =====

class AgentState(TypedDict):
    """Agent 状态 - LangGraph StateGraph 的状态定义"""
    messages: list                    # 完整的对话历史
    iteration: int                    # 当前调用轮次
    max_iterations: int               # 最大调用轮次
    intermediate_steps: List[dict]    # 工具调用的中间结果
    final_response: Optional[str]     # 最终回答


# ===== LLM 调用（直接 DeepSeek API，不依赖 langchain） =====

import httpx

class DeepSeekClient:
    """DeepSeek API 客户端（OpenAI 兼容接口）"""
    
    def __init__(self):
        self.api_key = DEEPSEEK_API_KEY
        self.base_url = DEEPSEEK_BASE_URL
        self.model = LLM_CONFIG["model"]
        self.client = httpx.Client(timeout=60)
    
    def chat(self, messages: list, tools: Optional[list] = None) -> dict:
        """调用 DeepSeek Chat API"""
        url = f"{self.base_url}/v1/chat/completions"
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": LLM_CONFIG["temperature"],
            "max_tokens": LLM_CONFIG["max_tokens"],
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        
        resp = self.client.post(
            url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        resp.raise_for_status()
        return resp.json()
    
    def close(self):
        self.client.close()


def create_agent():
    """
    创建 LangGraph Agent
    
    纯函数式设计，参考 LangGraph 的 create_react_agent 模式
    """
    
    llm = DeepSeekClient()
    tools_dict = {t.name: t for t in registry.list_tools()}
    openai_tools = registry.to_openai_tools()
    
    def should_continue(state: AgentState) -> Literal["continue", "end"]:
        """决定 Agent 是否继续执行"""
        messages = state["messages"]
        if not messages:
            return "end"
        
        last = messages[-1]
        iteration = state.get("iteration", 0)
        max_iter = state.get("max_iterations", AGENT_CONFIG["max_iterations"])
        
        # 超过最大迭代次数 → 结束
        if iteration >= max_iter:
            return "end"
        
        # LLM 请求使用工具 → 继续
        if isinstance(last, dict) and "tool_calls" in last and last["tool_calls"]:
            return "continue"
        
        return "end"
    
    def call_llm(state: AgentState) -> AgentState:
        """调用 LLM 进行推理"""
        messages = state["messages"]
        iteration = state.get("iteration", 0)
        
        # 构建消息列表
        llm_messages = []
        
        # 确保有系统提示
        if not any(m.get("role") == "system" for m in messages if isinstance(m, dict)):
            llm_messages.append({
                "role": "system",
                "content": SYSTEM_PROMPT + f"\n当前时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            })
        
        # 添加历史消息
        for m in messages:
            if isinstance(m, dict):
                llm_messages.append(m)
            else:
                llm_messages.append({"role": "user", "content": str(m)})
        
        # 调用 DeepSeek
        try:
            response = llm.chat(llm_messages, tools=openai_tools if openai_tools else None)
            choice = response["choices"][0]
            message = choice["message"]
            
            new_msg = {
                "role": "assistant",
                "content": message.get("content", ""),
            }
            
            # 处理工具调用
            if "tool_calls" in message and message["tool_calls"]:
                new_msg["tool_calls"] = [
                    {
                        "id": tc.get("id", f"call_{i}"),
                        "type": "function",
                        "function": {
                            "name": tc["function"]["name"],
                            "arguments": tc["function"]["arguments"],
                        }
                    }
                    for i, tc in enumerate(message["tool_calls"])
                ]
            
            new_messages = state["messages"] + [new_msg]
            
        except Exception as e:
            error_msg = f"[API 调用错误] {str(e)}"
            new_messages = state["messages"] + [
                {"role": "assistant", "content": error_msg}
            ]
        
        return {
            **state,
            "messages": new_messages,
            "iteration": iteration + 1,
        }
    
    def execute_tools(state: AgentState) -> AgentState:
        """执行工具调用"""
        messages = state["messages"]
        last_msg = messages[-1]
        
        if not isinstance(last_msg, dict) or "tool_calls" not in last_msg:
            return state
        
        intermediate_steps = list(state.get("intermediate_steps", []))
        new_messages = list(messages)
        
        for tc in last_msg["tool_calls"]:
            func_name = tc["function"]["name"]
            func_args_str = tc["function"]["arguments"]
            tool_call_id = tc.get("id", "")
            
            # 解析参数
            try:
                func_args = json.loads(func_args_str) if isinstance(func_args_str, str) else func_args_str
            except json.JSONDecodeError:
                func_args = {}
            
            # 查找并执行工具
            tool = tools_dict.get(func_name)
            if tool:
                try:
                    result = tool.execute(**func_args)
                    logger.info(f"工具 [{func_name}] 调用成功")
                except Exception as e:
                    result = f"[工具执行错误] {func_name}: {str(e)}"
            else:
                result = f"[未知工具] {func_name} 未注册"
            
            # 记录结果
            tool_result = {
                "role": "tool",
                "tool_call_id": tool_call_id,
                "content": result,
            }
            new_messages.append(tool_result)
            
            intermediate_steps.append({
                "tool": func_name,
                "args": func_args,
                "result": result,
            })
        
        return {
            **state,
            "messages": new_messages,
            "intermediate_steps": intermediate_steps,
        }
    
    def extract_final(state: AgentState) -> AgentState:
        """提取最终回答"""
        messages = state["messages"]
        final_text = ""
        
        for m in reversed(messages):
            if isinstance(m, dict) and m.get("role") == "assistant" and m.get("content"):
                if "tool_calls" not in m:
                    final_text = m["content"]
                    break
        
        return {
            **state,
            "final_response": final_text or "未能生成回答",
        }
    
    # ===== 构建 LangGraph 图 =====
    
    return {
        "llm": llm,
        "call_llm": call_llm,
        "execute_tools": execute_tools,
        "should_continue": should_continue,
        "extract_final": extract_final,
        "tools": tools_dict,
        "openai_tools": openai_tools,
    }


# ===== 简易运行函数（无需 LangGraph 图编译） =====

def run_agent(user_input: str, max_iterations: int = 10) -> Dict:
    """
    运行 Agent（简单的循环实现，等效于 LangGraph 图执行）
    
    这是 LangGraph ReAct 循环的简化版实现，
    安装 langgraph 后可以用 StateGraph.compile() 替代
    """
    agent = create_agent()
    
    state: AgentState = {
        "messages": [{"role": "user", "content": user_input}],
        "iteration": 0,
        "max_iterations": max_iterations,
        "intermediate_steps": [],
        "final_response": None,
    }
    
    print(f"\n{'='*60}")
    print(f"  🤖 Agent 开始处理...")
    print(f"  模型: {LLM_CONFIG['model']} @ DeepSeek")
    print(f"  工具: {', '.join(agent['openai_tools'][t]['function']['name'] for t in range(len(agent['openai_tools'])))}")
    print(f"{'='*60}\n")
    
    # ReAct 循环
    while True:
        # Step 1: LLM 推理
        print(f"  [Step {state['iteration'] + 1}] LLM 推理中...")
        state = agent["call_llm"](state)
        
        last = state["messages"][-1]
        if isinstance(last, dict) and last.get("content"):
            content = last["content"]
            if content:
                print(f"  🤔 {content[:200]}")
        
        # Step 2: 判断是否继续
        decision = agent["should_continue"](state)
        
        if decision == "end":
            print(f"  ✅ Agent 决定结束\n")
            break
        
        # Step 3: 执行工具
        print(f"  🔧 执行工具...")
        state = agent["execute_tools"](state)
        
        # 打印工具结果
        for step in state.get("intermediate_steps", [])[-3:]:
            if step not in state.get("intermediate_steps", [])[:-3]:
                result_preview = step["result"][:100]
                print(f"  📎 [{step['tool']}] → {result_preview}...")
        print()
    
    # Step 4: 提取最终回答
    state = agent["extract_final"](state)
    
    print(f"\n{'='*60}")
    print(f"  📋 最终回答:")
    print(f"{'='*60}")
    print(f"\n{state['final_response']}\n")
    print(f"{'='*60}")
    print(f"  迭代轮次: {state['iteration']}/{state['max_iterations']}")
    print(f"  工具调用: {len(state.get('intermediate_steps', []))} 次")
    print(f"{'='*60}\n")
    
    return {
        "response": state["final_response"],
        "iterations": state["iteration"],
        "tool_calls": len(state.get("intermediate_steps", [])),
        "steps": state["intermediate_steps"],
    }
