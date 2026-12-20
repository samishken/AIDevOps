# Operations Agent with LangChain: architecture

This version of the Operations Agent is built with **LangChain** and **LangGraph**. It answers questions about a Kubernetes cluster in plain English.

The system is a chain of three processes, plus Claude and the cluster:

| Layer | File | Port | Job |
|---|---|---|---|
| Chat UI | `chatbot.py` (Streamlit) | 8501 | Shows the conversation and sends each question, with its `session_id` and namespace, to the agent |
| Agent | `agent.py` (FastAPI and LangChain) | 9000 | Prompt template, then a LangChain agent: Claude, the MCP tools and the memory |
| MCP server | `../claude_agent/Agentic_AI_Agent_V2/k8s_mcp_server.py` | 8002 | Two Kubernetes tools: `list_namespaces`, `list_deployments` |
| LLM | Claude API (`claude-opus-5-5`) | HTTPS | Decides which tools to call and writes the answer |
| Tools' target | Kubernetes cluster (minikube) | kubeconfig | Where the data comes from |

Each layer talks only to the one directly below it. The chat UI knows nothing about Claude or MCP. Claude never talks to Kubernetes, and the MCP server never talks to Claude.

## Diagram

```mermaid
flowchart TB
    User["User<br/>browser"]

    subgraph UI["chatbot.py · Streamlit :8501"]
        Chat["Chat window<br/>session_id + namespace"]
    end

    subgraph Agent["agent.py · FastAPI :9000"]
        Ask["POST /ask<br/>ask()"]
        Prompt["ChatPromptTemplate<br/>'In the {namespace} namespace: {query}'"]
        subgraph LC["create_agent(...) · LangGraph agent loop"]
            Model["ChatAnthropic<br/>LangChain's Claude client"]
            Tools["MCP tools as LangChain tools<br/>from MultiServerMCPClient"]
            Memory[("InMemorySaver<br/>thread_id → messages")]
        end
        Ask --> Prompt --> LC
    end

    Claude["Claude API<br/>picks tools, writes the answer"]
    MCP["k8s_mcp_server.py<br/>MCP server :8002<br/>list_namespaces · list_deployments"]
    K8s["Kubernetes cluster<br/>minikube"]

    User --> Chat
    Chat -- "POST /ask {query, session_id, namespace}" --> Ask
    Model -- "HTTPS" --> Claude
    Tools -- "MCP over HTTP :8002/mcp" --> MCP
    MCP -- "kubernetes Python client<br/>(kubeconfig)" --> K8s
```

Plain-text version:

```
                        User (browser)
                              |
                chatbot.py  (Streamlit :8501)
                              |  POST /ask {query, session_id, namespace}
                              v
  +------------------- agent.py  (FastAPI :9000) -------------------+
  |                                                                  |
  |   PROMPT  "In the {namespace} namespace: {query}"                |
  |      |                                                           |
  |      v                                                           |
  |   create_agent  (LangGraph agent loop)                           |
  |      |-- ChatAnthropic ----------- HTTPS -------->  Claude API   |
  |      |-- MCP tools (MultiServerMCPClient)                        |
  |      |                  |                                        |
  |      `-- InMemorySaver  |   (memory per session_id)              |
  +-------------------------|----------------------------------------+
                            |  MCP over HTTP  :8002/mcp
                            v
             k8s_mcp_server.py  (MCP server :8002)
                list_namespaces · list_deployments
                            |  kubeconfig
                            v
                  Kubernetes cluster (minikube)
```

## One question, step by step

```mermaid
sequenceDiagram
    actor User
    participant UI as chatbot.py<br/>:8501
    participant Agent as agent.py<br/>:9000
    participant MCP as k8s_mcp_server.py<br/>:8002
    participant Claude as Claude API
    participant K8s as Kubernetes

    User->>UI: "list the deployments"
    UI->>Agent: POST /ask {query, session_id, namespace}
    Agent->>MCP: mcp.get_tools()
    MCP-->>Agent: list_namespaces, list_deployments
    Note over Agent: PROMPT fills in namespace and query.<br/>InMemorySaver loads this session's earlier messages.
    Agent->>Claude: messages + tool definitions
    Claude-->>Agent: call list_deployments(namespace)
    Agent->>MCP: call the tool
    MCP->>K8s: AppsV1Api.list_namespaced_deployment
    K8s-->>MCP: deployments
    MCP-->>Agent: tool result
    Agent->>Claude: tool result
    Claude-->>Agent: final answer (no more tool calls)
    Note over Agent: InMemorySaver stores the new messages
    Agent-->>UI: {"answer": ..., "steps": ["list_deployments"]}
    UI-->>User: answer + "Tools used: list_deployments"
```

1. **Chat UI**: `chatbot.py` sends the question, the session id and the namespace from the sidebar to `POST /ask`.
2. **Tools**: `MultiServerMCPClient` connects to the MCP server and turns each MCP tool into a LangChain tool (`mcp.get_tools()`).
3. **Prompt**: `ChatPromptTemplate` turns `{namespace}` and `{query}` into one message, such as "In the default namespace: list the deployments".
4. **Agent loop**: `create_agent` sends the messages and tool definitions to Claude. Each time Claude asks for a tool, the agent calls it through MCP and sends the result back. It stops when Claude answers without calling a tool.
5. **Memory**: `InMemorySaver` stores the conversation under `thread_id = session_id`, so a follow-up question like "and in test?" knows what came before.
6. **Reply**: `agent.py` returns the answer and the names of the tools called in this turn (`steps`). The chat UI shows both.

## What LangChain does for us

The V2 agent in `../claude_agent/Agentic_AI_Agent_V2/` does each of these jobs with hand-written code. Here LangChain does them:

| Job | V2 (hand-written) | LangChain version |
|---|---|---|
| Find the MCP tools | `list_tools()` loops over servers with `mcp.Client` | `MultiServerMCPClient(...).get_tools()` |
| Call a tool | `call_tool()` and the `WHERE` lookup | Done by the LangChain tool object |
| Agent loop | `while True:` ask Claude, run tools, repeat | `create_agent(claude, tools, ...)` |
| Talk to Claude | `anthropic.AsyncAnthropic().messages.create` | `ChatAnthropic` |
| Memory | A separate `context_layer.py` service on :9100 | `InMemorySaver` checkpointer inside the agent |
| Prompt | An f-string | `ChatPromptTemplate`, chained with `PROMPT \| agent` |

The context layer is gone, so the chat UI talks to the agent directly. The memory lives in the agent process, so restarting `agent.py` clears every conversation.

## Run it

You need three terminals, started in this order:

```bash
# 1. MCP server (port 8002)
cd ../claude_agent/Agentic_AI_Agent_V2
python3 k8s_mcp_server.py

# 2. Agent (port 9000), from this folder
pip install -r requirements.txt
python3 agent.py

# 3. Chat UI (port 8501), from this folder
python3 -m streamlit run chatbot.py
```

Before you start:

- **API key**: put `ANTHROPIC_API_KEY=...` in a `.env` file in this folder. `load_dotenv()` only looks here and in the folders above. Git ignores `.env`.
- **Cluster**: `kubectl get ns` must work, because the MCP server uses your kubeconfig (here the `minikube` context).
- **Port 9000**: only one agent can use it. Stop the V2 agent before starting this one.
- **Namespace**: set a namespace that exists (for example `default` or `test`) in the chat sidebar. The default `demo` does not exist in this cluster, so questions about it come back empty.

## Troubleshooting

| What you see | Cause | Fix |
|---|---|---|
| `JSONDecodeError` in the chat UI | `agent.py` returned `500 Internal Server Error`. The real error is in the `agent.py` terminal | Read the `agent.py` traceback |
| `Anthropic authentication failed` in `agent.py` | No `.env` in this folder | Add `.env` with `ANTHROPIC_API_KEY`, then restart `agent.py` |
| `ExceptionGroup` or connection refused in `agent.py` | The MCP server on 8002 is not running | Start `k8s_mcp_server.py` |
| Connection refused on port 9100 | You are running the V2 `chatbot.py`, which needs the context layer | Run `chatbot.py` from this folder |
| "No deployments found" | The namespace does not exist | Use a real namespace in the sidebar |
