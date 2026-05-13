#!/usr/bin/env python3
"""
DeepSearcher + LangGraph Agent 启动入口

用法:
    python run_agent.py                           # 交互式 CLI
    python run_agent.py --query "你的问题"          # 单次查询
    python run_agent.py --mcp                      # 启动 MCP Server
    python run_agent.py --interactive              # 交互模式
"""

import sys
import os
import argparse

# 确保项目根目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 检查是否在正确的虚拟环境中
VENV_PYTHON = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".venv", "bin", "python3")
_CURRENT_PYTHON = sys.executable
if _CURRENT_PYTHON and VENV_PYTHON and os.path.exists(VENV_PYTHON):
    if os.path.abspath(_CURRENT_PYTHON) != os.path.abspath(VENV_PYTHON):
        print(f"⚠️  建议使用项目虚拟环境运行:")
        print(f"   {VENV_PYTHON} {' '.join(sys.argv)}")
        print(f"   或: bash start.sh")
        print()

# 配置 DeepSeek API
os.environ.setdefault("DEEPSEEK_API_KEY", "sk-2b5f66c0776d40a78a28fd1e86c8aadb")
os.environ.setdefault("DEEPSEEK_BASE_URL", "https://api.deepseek.com")


def interactive_mode():
    """交互式 CLI 模式"""
    from agent_core.agent import run_agent
    
    print("""
╔══════════════════════════════════════════════╗
║   🤖 DeepSearcher + LangGraph Agent         ║
║   基于 DeepSeek API + RAG 的知识检索 Agent    ║
╚══════════════════════════════════════════════╝
""")
    print("输入你的问题（输入 /quit 退出）\n")
    
    history = []
    while True:
        try:
            user_input = input("You > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见！")
            break
        
        if not user_input:
            continue
        if user_input.lower() in ("/quit", "/exit", "/q"):
            print("再见！")
            break
        
        result = run_agent(user_input)
        history.append((user_input, result))


def main():
    parser = argparse.ArgumentParser(description="DeepSearcher + LangGraph Agent")
    parser.add_argument("--query", "-q", help="单次查询")
    parser.add_argument("--mcp", action="store_true", help="启动 MCP Server")
    parser.add_argument("--interactive", "-i", action="store_true", help="交互模式")
    
    args = parser.parse_args()
    
    if args.mcp:
        from agent_core.mcp_server import serve_stdio
        serve_stdio()
    elif args.query:
        from agent_core.agent import run_agent
        run_agent(args.query)
    else:
        interactive_mode()


if __name__ == "__main__":
    main()
