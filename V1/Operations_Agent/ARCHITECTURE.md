# Operations Agent: how the agent, MCP client and MCP server connect

The agent is the only piece that knows about both sides. Claude never talks to Kubernetes, and the MCP server never talks to Claude. `ask()` passes messages between them.

## Diagram

```mermaid
flowchart TB
    User["User<br/>POST /ask"]

    subgraph Agent["agent.py · FastAPI :9000"]
        Ask["ask() orchestrator<br/>the agent loop"]
        MCPClient["MCP client<br/>list_tools, call_tool"]
        Anthropic["Anthropic client<br/>messages.create"]
        Ask --> MCPClient
        Ask --> Anthropic
    end

    Server["k8s_mcp_server.py<br/>MCP server, 2 tools"]
    Claude["Claude API<br/>picks tool, writes answer"]
    K8s["Kubernetes cluster<br/>CoreV1, AppsV1 APIs"]

    User --> Ask
    MCPClient -- "HTTP :8002/mcp" --> Server
    Anthropic -- "HTTPS" --> Claude
    Server -- "kubeconfig" --> K8s
```

Plain-text version:

```
                 User (POST /ask)
                        |
+-----------------------v------------------------+
| agent.py  (FastAPI :9000)                      |
|                ask() orchestrator              |
|               /                  \             |
|        MCP client            Anthropic client  |
+-----------|----------------------|-------------+
            | HTTP :8002/mcp       | HTTPS
            v                      v
   k8s_mcp_server.py          Claude API
            | kubeconfig
            v
   Kubernetes cluster
```

## The three roles

### 1. MCP server: `k8s_mcp_server.py`

- Loads your kubeconfig and creates the `CoreV1Api` and `AppsV1Api` clients.
- `MCPServer("eks-mcp-server")` creates the server. Each `@mcp.tool()` turns a plain Python function into a tool, using the function's docstring as its description and its type hints as its input schema:
  - `list_namespaces()`
  - `list_deployments(namespace="default")`
- It serves these over streamable HTTP at `127.0.0.1:8002/mcp`. It has no AI in it. It only says "here are my tools" and "here's the result of running one".

### 2. MCP client: inside `agent.py`

- `Client(SERVER)` connects to `http://127.0.0.1:8002/mcp`.
- `list_tools()` asks the server for its tools and converts each one to the `{name, description, input_schema}` format that the Anthropic API expects.
- `run_tool()` runs `call_tool(name, input)` for whichever tool Claude picked.

### 3. The agent: `ask()` in `agent.py`, served by FastAPI on :9000

This is the brain. It combines the prompt (`SYSTEM`), the LLM (`claude`) and the MCP client.

## What happens on one `POST /ask`

```mermaid
sequenceDiagram
    participant U as User
    participant A as agent.py ask()
    participant S as MCP server :8002
    participant C as Claude API
    participant K as Kubernetes

    U->>A: POST /ask {"query": "..."}
    A->>S: list_tools()
    S-->>A: list_namespaces, list_deployments
    A->>C: question + tool definitions
    C-->>A: tool_use (e.g. list_deployments, namespace=default)
    A->>S: call_tool(name, input)
    S->>K: Kubernetes API call
    K-->>S: data
    S-->>A: tool result
    A->>C: messages + tool_result
    C-->>A: final text answer
    A-->>U: answer
```

1. **Discover:** the agent asks the MCP server for its tools and gets back `list_namespaces` and `list_deployments`.
2. **Decide:** the agent sends the user's question plus those tool definitions to Claude. Claude doesn't run anything. It replies with a `tool_use` block, for example "call `list_deployments` with `namespace=default`".
3. **Act:** `tools_process()` pulls out that block, and `run_tool()` sends it to the MCP server. The server calls the Kubernetes API and returns the data.
4. **Answer:** the agent appends Claude's `tool_use` turn and a `tool_result` turn to `messages`, then calls Claude again. Claude turns the raw data into a plain-English answer, which `/ask` returns.

## Things noticed while reading the code

- **One tool call only:** only `call_data[0]` is run. If Claude asks for two tools, or a second round after seeing the result, the agent ignores the rest. A real agent loops until `stop_reason != "tool_use"`.
- **Crash when no tool is needed:** if Claude answers directly without a tool, `call_data[0]` raises an `IndexError`.
- **Unused import:** `from pyexpat.errors import messages` does nothing and can be deleted.
- **New connection every time:** a fresh MCP session is opened for each `list_tools` and each `run_tool` call. That works, but one session per request would be simpler.
- **Wrong package name:** in `requirements.txt`, `dotenv` should probably be `python-dotenv`, which is the package that provides `load_dotenv`.
