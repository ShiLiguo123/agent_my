# Agent 工作流设计

## 参考的业界成功设计

| 设计来源 | 模式 | 借鉴点 |
|----------|------|--------|
| **LangGraph ReAct** | Think → Act → Observe 循环 | StateGraph 状态机、工具注册 |
| **Anthropic "Building Effective Agents"** | Chain / Router / Orchestrator | Agent 分层、评估优化循环 |
| **OpenAI Swarm** | Agent + Tool + Handoff | 轻量 Agent 定义、函数即工具 |
| **OpenAI Agents SDK** | Agents as Tools | 子 Agent 当工具调用 |

## 整体架构

```
                      ┌─────────────────────┐
                      │    User Input       │
                      └─────────┬───────────┘
                                ▼
              ┌─────────────────────────────────┐
              │       Supervisor Router          │
              │     (DeepSeek Reasoner)          │  ← LangGraph StateGraph
              │  "判断需要什么工具/直接回答"        │
              └──────┬──────────────┬───────────┘
                     │              │
              ┌──────▼──────┐ ┌─────▼──────┐
              │  直接回答    │ │  工具调用    │
              │  (无需工具)   │ │  (需检索)    │
              └─────────────┘ └─────┬───────┘
                                    │
                     ┌──────────────┼──────────────┐
                     ▼              ▼              ▼
              ┌──────────┐  ┌──────────┐  ┌──────────┐
              │ RAG      │  │ Web      │  │ MCP      │  ← 可扩展
              │ Search   │  │ Search   │  │ Tools    │
              │(deep-    │  │(crawl4ai)│  │(future)  │
              │ searcher)│  └──────────┘  └──────────┘
              └────┬─────┘
                   │
              ┌────▼──────────────────────────┐
              │ 结果合并 & 回答生成              │
              │ (DeepSeek Chat)               │
              └───────────────────────────────┘
```

## 第一阶段：ReAct Agent（立即可用）

### 工作流（LangGraph StateGraph）

```
  ┌──────┐    ┌──────┐    ┌──────┐
  │ 输入  │───▶│ LLM  │───▶│ 判断  │
  └──────┘    └──────┘    └──┬───┘
                              │
                    ┌─────────┴─────────┐
                    ▼                   ▼
              ┌──────────┐      ┌────────────┐
              │ 调用工具   │      │ 直接返回    │
              │ (RAG/Web) │      │            │
              └────┬─────┘      └────────────┘
                   │
                   ▼
              ┌──────────┐
              │ 观察结果   │───▶ 循环直到满足条件
              └──────────┘
```

### 工具定义

| 工具名 | 功能 | 底层 |
|--------|------|------|
| `rag_search` | 知识库语义搜索 | deep-searcher RAG |
| `web_search` | 互联网实时搜索 | crawl4ai（待接入） |
| `mcp_call` | MCP 工具调用 | MCP Client（待扩展） |

### 状态流转

```python
class AgentState(TypedDict):
    messages: list          # 对话历史
    next_agent: str         # 下一个执行的 agent
    iteration: int          # 当前迭代次数
    max_iterations: int     # 最大迭代次数
```

## 后续扩展阶段

| 阶段 | 内容 | 技术 |
|------|------|------|
| **Phase 1** ✅ | ReAct Agent + DeepSeek | LangGraph StateGraph |
| **Phase 2** | 接入 RAG 工具 | deep-searcher query() |
| **Phase 3** | 接入 Web 搜索 | crawl4ai MCP |
| **Phase 4** | 多 Agent 编排 | Supervisor + Worker |
| **Phase 5** | MCP Server 暴露 | 将 Agent 发布为 MCP Server |
