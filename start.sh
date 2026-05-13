#!/bin/bash
# agent_my 启动脚本 — 自动使用项目虚拟环境
cd "$(dirname "$0")"
PYTHON=".venv/bin/python3"

if [ ! -f "$PYTHON" ]; then
    echo "❌ 未找到虚拟环境: $PYTHON"
    echo "请运行: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
    exit 1
fi

exec "$PYTHON" run_agent.py "$@"
