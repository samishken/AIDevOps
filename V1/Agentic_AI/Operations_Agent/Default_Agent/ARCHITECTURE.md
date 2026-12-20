# Operations Agent: architecture

The system is a chain of five processes, each with one job:

| Layer | File | Port | Job |
|---|---|---|---|
| Chat UI | `chatbot.py` (Streamlit) | 8501 | Shows the conversation and remembers only a `session_id` |
| Context layer | `context_layer.py` (FastAPI) | 9100 | Memory: stores each session's messages and sends the latest 10 to the agent |
| Agent | `agent.py` (FastAPI) | 9000 | The agent loop: Claude plus the MCP client, with no memory of its own |
| MCP server (default) | `k8s_default_mcp_server.py` | 8080 | Runs the community `kubernetes-mcp-server` through `npx` |
| MCP server (custom) | `k8s_mcp_server.py` | 8002 | Two hand-written tools: `list_namespaces`, `list_deployments` |

Each layer knows only the one directly below it. The chat UI knows nothing about Claude or MCP. The agent knows nothing about sessions. Claude never talks to Kubernetes, and the MCP servers never talk to Claude.

## Diagram

```mermaid
flowchart TB
    User["User<br/>browser"]

    subgraph UI["chatbot.py · Streamlit :8501"]
        Chat["Chat window<br/>keeps session_id only"]
    end

    subgraph Ctx["context_layer.py · FastAPI :9100"]
        ChatRoute["POST /chat<br/>GET / DELETE /history"]
        Memory[("MEMORY<br/>session_id → messages")]
        ChatRoute <--> Memory
    end

    subgraph Agent["agent.py · FastAPI :9000"]
        Ask["ask()<br/>the agent loop"]
        MCPClient["MCP client<br/>list_tools, call_tool"]
        Anthropic["Anthropic client<br/>messages.create"]
        Ask --> MCPClient
        Ask --> Anthropic
    end

    Default["k8s_default_mcp_server.py<br/>kubernetes-mcp-server :8080"]
    Custom["k8s_mcp_server.py<br/>custom MCP server :8002"]
    Claude["Claude API<br/>picks tools, writes answer"]
    K8s["Kubernetes cluster"]

    User --> Chat
    Chat -- "session_id + query" --> ChatRoute
    ChatRoute -- "query + last 10 messages" --> Ask
    MCPClient -- "HTTP :8080/mcp" --> Default
    MCPClient -- "HTTP :8002/mcp" --> Custom
    Anthropic -- "HTTPS" --> Claude
    Default -- "kubeconfig" --> K8s
    Custom -- "kubeconfig" --> K8s
```

Plain-text version:

```
                         User (browser)
                               |
                 chatbot.py  (Streamlit :8501)
                               |  POST /chat {session_id, query}
                               v
              context_layer.py  (FastAPI :9100)
                MEMORY[session_id] = [messages...]
                               |  POST /ask {query, history[-10:]}
                               v
+--------------------------------------------------------------+
| agent.py  (FastAPI :9000)                                    |
|                     ask()  -- the agent loop                 |
|                    /                         \               |
|             MCP client                  Anthropic client     |
+--------|-----------------|-------------------------|---------+
         | :8080/mcp       | :8002/mcp               | HTTPS
         v                 v                         v
 k8s_default_mcp_     k8s_mcp_server.py          Claude API
 server.py            (2 custom tools)
 (kubernetes-mcp-server)
         \                /
          v              v
        Kubernetes cluster (kubeconfig)
```

## The roles

### 1. Chat UI: `chatbot.py`

- A Streamlit page. On first load it creates a random `session_id` (`uuid4`) and keeps it in `st.session_state`. That ID is the only thing the browser window remembers.
- On every rerun it fetches `GET /history/{session_id}` from the context layer and redraws the old messages.
- A new question goes to `POST /chat` as `{session_id, query}`. It shows the `answer` and a caption listing the tools the agent used (`steps`).
- **New chat** calls `DELETE /history/{session_id}`, which wipes that session's memory.

### 2. Context layer: `context_layer.py`

This is the memory. The agent has none of its own.

- `MEMORY` is a dict in the process: `session_id → [{"role": ..., "content": ...}, ...]`.
- `POST /chat`:
  1. Loads the session's history.
  2. Sends the new question plus only the **latest `KEEP = 10` messages** (5 questions and 5 answers) to the agent's `/ask`.
  3. Appends the question and the agent's answer to the history.
- `GET /history/{id}` returns the history, and `DELETE /history/{id}` forgets it.
- Only the question and final answer text are stored. Tool calls and raw tool results are not, so the next turn sees what the agent *said*, not the data it looked at.

### 3. Agent: `agent.py`

The brain. It combines the prompt (`SYSTEM`), the LLM (`claude`) and an MCP client. It is **stateless**: everything it knows about earlier turns arrives in `question.history`.

- **Input:** `Question {query, history}`. It builds `messages = history + [new question]`.
- **The agent loop:** `while True`, it asks Claude. If Claude returns no `tool_use` blocks, it returns `{"answer", "steps"}`. Otherwise it runs **every** tool call, appends the results and asks Claude again. The `SYSTEM` prompt tells Claude to "call as many tools as you need, one after another".
- **Response:** `steps` lists every tool name that was called, in order. The chat UI shows this list.

### 4. MCP client: inside `agent.py`

- `SERVERS` lists two MCP servers: `:8080/mcp` (default) and `:8002/mcp` (custom).
- `list_tools()` connects to **each** server, collects all of their tools into one list for Claude, and records in `WHERE[tool_name] = url` which server owns each tool.
- `call_tool(name, args)` looks up `WHERE[name]` and calls the tool on the right server. Claude sees a single flat list of tools and never knows there are two servers.

### 5. MCP servers

**Default: `k8s_default_mcp_server.py`.** Not written in Python itself: it launches the community [`kubernetes-mcp-server`](https://www.npmjs.com/package/kubernetes-mcp-server) with `npx`, passing a config on stdin (`port = "8080"`, `read_only = false`). It provides a wide set of ready-made Kubernetes tools.

**Custom: `k8s_mcp_server.py`.** Loads the kubeconfig, creates `CoreV1Api` and `AppsV1Api`, and registers two tools with `@mcp.tool()`:
- `list_namespaces()`
- `list_deployments(namespace="default")`

It serves them over streamable HTTP on `:8002/mcp`.

Neither server has any AI in it. They only answer "here are my tools" and "here's the result of running one".

## What happens on one chat message

```mermaid
sequenceDiagram
    participant U as chatbot.py
    participant X as context_layer.py
    participant A as agent.py ask()
    participant S as MCP servers :8080 / :8002
    participant C as Claude API
    participant K as Kubernetes

    U->>X: POST /chat {session_id, query}
    X->>X: history = MEMORY[session_id]
    X->>A: POST /ask {query, history[-10:]}
    A->>S: list_tools() on each server
    S-->>A: all tools (WHERE records the owner)
    loop until Claude stops asking for tools
        A->>C: messages + tool definitions
        C-->>A: tool_use block(s)
        A->>S: call_tool on WHERE[name]
        S->>K: Kubernetes API call
        K-->>S: data
        S-->>A: tool result
        A->>A: append tool_use + tool_result to messages
    end
    A->>C: messages + tool results
    C-->>A: final text answer
    A-->>X: {answer, steps}
    X->>X: MEMORY[session_id] += question, answer
    X-->>U: {answer, steps}
    U->>U: show answer + "Tools used: ..."
```

1. **Remember:** the context layer loads the session's history and sends the last 10 messages along with the question.
2. **Discover:** the agent asks both MCP servers for their tools and merges them into one list.
3. **Decide:** Claude gets the conversation plus all tool definitions and replies with one or more `tool_use` blocks.
4. **Act:** the agent runs every requested tool on the server that owns it and adds the results to `messages`.
5. **Repeat:** steps 3 and 4 repeat until Claude answers without asking for a tool. That repetition is the **agent loop**.
6. **Store and show:** the context layer saves the question and answer, and the chat UI displays the answer with the tools used.

## How to run it

Start each in its own terminal, from the bottom of the chain up:

```bash
python k8s_default_mcp_server.py
```

```bash
python k8s_mcp_server.py
```

```bash
python agent.py
```

```bash
python context_layer.py
```

```bash
streamlit run chatbot.py
```

## Things noticed while reading the code

- **The default MCP server can change the cluster:** `read_only = false` in `k8s_default_mcp_server.py` lets Claude delete, scale or restart resources. The only guard is the `SYSTEM` prompt line "Restart something only when the user asks". For anything destructive, use `read_only = true` or add a confirmation step in code.
- **No step limit on the loop:** `while True` in `ask()` has no cap. If Claude keeps asking for tools, the request never ends and keeps adding API cost. A bounded `for _ in range(10):` is safer.
- **Fragile tool results:** `call_tool` returns `content[0].text`. A tool that returns empty or non-text content raises an exception and fails the whole request.
- **Possible tool name clash:** `WHERE` is keyed by tool name only. If both servers expose a tool with the same name, the later server (`:8002`) silently wins.
- **No text block crashes:** `answer()` uses `next(...)` with no default, so a reply without a text block raises `StopIteration`.
- **Memory disappears on restart:** `MEMORY` lives in the context layer's process memory, so restarting it erases every conversation. Each session's history also grows without limit, even though only 10 messages are sent.
- **No HTTP timeouts:** `requests.post` in `chatbot.py` and `context_layer.py` has no `timeout`. A long agent loop leaves the UI waiting with no feedback.
- **Unused import:** `from pyexpat.errors import messages` in `agent.py` does nothing and can be deleted.
- **Dependencies:** in `requirements.txt`, `dotenv` should probably be `python-dotenv`. `requests` is used but not listed: it currently arrives only as a dependency of `kubernetes`. `npx` (Node.js) is needed for the default MCP server.
