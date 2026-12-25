# AI for DevOps: from Machine Learning to Agentic AI

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-ML-F7931E?logo=scikitlearn&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-APIs-009688?logo=fastapi&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-RAG-6E44FF)
![MCP](https://img.shields.io/badge/MCP-tools-000000)
![Claude](https://img.shields.io/badge/Claude-agents-D97757?logo=anthropic&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-LangGraph-1C3C3C?logo=langchain&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-EKS-326CE5?logo=kubernetes&logoColor=white)
![AWS](https://img.shields.io/badge/AWS-EKS%20%7C%20CloudWatch%20%7C%20IAM-FF9900?logo=amazonwebservices&logoColor=white)
![Gitleaks](https://img.shields.io/badge/CI-Gitleaks-blue?logo=githubactions&logoColor=white)

This repository is my working log: it starts with classic machine-learning models,
moves to generative AI with retrieval (RAG), then to tool-using agents over the **Model Context Protocol (MCP)**, and ends with an
**AI Operations Agent** that diagnoses a real application running on **Amazon EKS**, with layered guardrails and its own read-only
identities.

Every stage is runnable code, and each one builds on the one before it.

---

## Highlights

> **If you have five minutes:** start with the [**edshopper Operations Agent**](V1/Agentic_AI/edshopper_ops_agent_claude_desktop/README.md).

- **Built an AI Operations Agent for Kubernetes on AWS.** It answers "why are checkouts failing?" with evidence from Kubernetes,
  Prometheus/Grafana, CloudWatch Logs and GitHub Actions, through **5 MCP servers** (one written by me), packaged as a Claude Code plugin.
- **Security first: least privilege and defense in depth.** Five guardrail layers: instructions, permissions, a pre-tool hook, tool design
  and read-only **RBAC / IAM / Grafana Viewer / fine-grained GitHub** identities. The agent cannot delete, exec or read secrets.
- **Infrastructure as code with observability built in.** EKS (Auto Mode) from scripts, Fluent Bit → CloudWatch with **EKS Pod Identity**
  (no keys), Prometheus + Grafana, ECR, and **fault injection** (OOM, CPU, bad release, payment errors) to test the agent.
- **Same agent built three ways.** From scratch with the Claude API, with **LangChain/LangGraph**, and as a **Claude Code plugin**,
  so I can explain what a framework does for you and what it costs.
- **Spec-driven.** Each capability has a spec with acceptance tests, written before the code ([specs](V1/Agentic_AI/edshopper_ops_agent_claude_desktop/specs)).
- **DevSecOps in CI.** Every push and PR runs **Gitleaks**, with actions pinned to commit SHAs and read-only workflow permissions.

---

## The journey

```mermaid
flowchart LR
    A["1. ML foundations<br/>regression · classification<br/>model serving"] --> B["2. Platform APIs<br/>Kubernetes from Python"]
    B --> C["3. Generative AI<br/>RAG: chunking, vectors,<br/>grounded answers"]
    C --> D["4. MCP<br/>tools for LLMs:<br/>servers and clients"]
    D --> E["5. Agents from scratch<br/>Claude tool-use loop,<br/>memory, chat UI"]
    E --> F["6. Agent frameworks<br/>LangChain · LangGraph"]
    F --> G["7. Production-style agent<br/>EKS · guardrails · IaC<br/>observability · specs"]
```

| # | Stage | Project | Key skills |
| --- | --- | --- | --- |
| 1 | [ML foundations](#1-machine-learning-foundations) | Salary regression (single → multi-feature), loan-approval classifier served by an API, incident-data preparation | pandas, scikit-learn, feature encoding, evaluation, joblib, FastAPI |
| 2 | [Platform APIs](#2-platform-apis-kubernetes-from-python) | A FastAPI service over the Kubernetes API | Kubernetes Python client, kubeconfig |
| 3 | [Generative AI: RAG](#3-generative-ai-retrieval-augmented-generation) | An operations assistant that answers from runbooks and cites its source | chunking, embeddings, ChromaDB, prompt design, OpenAI-compatible APIs |
| 4 | [MCP](#4-model-context-protocol-mcp) | Custom and community Kubernetes MCP servers, an MCP client | MCP tools, streamable HTTP transport |
| 5 | [Agents from scratch](#5-agentic-ai-from-scratch) | Agent loop with Claude tool use, several MCP servers, Streamlit chat, a memory layer | agent loop, tool calling, layered architecture |
| 6 | [Agent frameworks](#6-agent-frameworks-langchain-and-langgraph) | The same agent on LangChain / LangGraph | `create_agent`, MCP adapters, checkpointed memory |
| 7 | [Production-style Operations Agent](#7-the-edshopper-operations-agent-on-amazon-eks) | Agent for an app on EKS, with guardrails, IaC, observability and fault drills | EKS, IAM, RBAC, Helm, Prometheus, CloudWatch, Claude Code plugins, hooks, skills, specs |

---

## 1. Machine-learning foundations

📁 [`V1/ML`](V1/ML) · [`V1/projects/ML_Regression`](V1/projects/ML_Regression)

| Project | Problem | Approach |
| --- | --- | --- |
| [`regression/salary_v1.ipynb`](V1/ML/regression/salary_v1.ipynb) | Predict salary from years of experience | Linear regression, plotting the fit, exporting the model with joblib |
| [`regression/salary_v2.ipynb`](V1/ML/regression/salary_v2.ipynb) | Predict salary from several features | One-hot encoding of job titles, train/test split, R² score |
| [`classification/loan.ipynb`](V1/ML/classification/loan.ipynb) | Approve or reject a loan | Data cleaning (column names, duplicates, categories), Decision Tree classifier, accuracy |
| [`classification/loan_api.py`](V1/ML/classification/loan_api.py) | Serve the loan model | FastAPI with Pydantic validation of the application fields |
| [`projects/ML_Regression`](V1/projects/ML_Regression/Project1.ipynb) | Prepare incident history for time-to-resolve prediction | Null handling, recomputing durations from timestamps, feature preparation on an operations dataset |

**Takeaway:** a model is only as good as its data preparation, and it is only useful once something can call it, which is why I served one behind an API.

## 2. Platform APIs: Kubernetes from Python

📁 [`V1/k8s_api`](V1/k8s_api)

A small FastAPI service that reads the cluster through the official Kubernetes client. It connects my DevOps background to Python
services, and it is the seed of the MCP tools in later stages.

## 3. Generative AI: retrieval-augmented generation

📁 [`V1/genai/RAG`](V1/genai/RAG) · knowledge base: [`V1/genai/wiki_pages`](V1/genai/wiki_pages)

An **operations assistant** that answers on-call questions from the team's runbooks, and only from them.

```text
wiki pages (runbooks, on-call, platform) ──▶ ingestion.py ──▶ ChromaDB (cosine)
                                             500-char chunks,           │ top-4 chunks
                                             50 overlap, title prefix   ▼
                         question ──▶ orchestrator.py (FastAPI) ──▶ LLM (gpt-oss-120b via an OpenAI-compatible API)
                                                                    │
                                          numbered steps, exact commands, "Source: <page>"
```

- **Grounded by design:** the system prompt forbids invented commands or values, flags actions that need approval, and says
  "I could not find this in the wiki" when the answer is not there.
- **Provider-agnostic:** uses the OpenAI SDK against an OpenAI-compatible endpoint, so the model can be swapped.
- [`V1/embeddings/tickets.csv`](V1/embeddings/tickets.csv): 224 labeled operations tickets (network, access, …), prepared for
  embedding-based classification.

## 4. Model Context Protocol (MCP)

📁 [`V1/Agentic_AI/Operations_Agent/claude_agent`](V1/Agentic_AI/Operations_Agent/claude_agent)

RAG gives a model **knowledge**; MCP gives it **tools**. I wrote a custom Kubernetes MCP server (`list_namespaces`, `list_deployments`),
ran the community `kubernetes-mcp-server` next to it, and wrote the client side that discovers and calls their tools.

## 5. Agentic AI from scratch

📁 [`AI_Agent_V1`](V1/Agentic_AI/Operations_Agent/claude_agent/AI_Agent_V1) → [`Agentic_AI_Agent_V2`](V1/Agentic_AI/Operations_Agent/claude_agent/Agentic_AI_Agent_V2) · [`Default_Agent`](V1/Agentic_AI/Operations_Agent/Default_Agent) ([architecture](V1/Agentic_AI/Operations_Agent/Default_Agent/ARCHITECTURE.md))

I wrote the agent loop myself before using a framework, to understand it:

| Version | What changed |
| --- | --- |
| V1 | FastAPI `/ask`: Claude plus one MCP server; Claude picks a tool, the agent runs it, Claude answers |
| V2 | Several MCP servers (skips any that are down), multi-step tool use, a **Streamlit** chat UI and a **context layer** that keeps session memory |

```text
Streamlit chat :8501 ─▶ context layer :9100 (memory) ─▶ agent :9000 (loop: Claude + MCP client) ─▶ MCP servers :8002 / :8080 ─▶ Kubernetes
```

Each layer knows only the one below it: the UI knows nothing about Claude, the agent keeps no memory, and Claude never talks to Kubernetes directly.

## 6. Agent frameworks: LangChain and LangGraph

📁 [`V1/Agentic_AI/Operations_Agent/LangChain`](V1/Agentic_AI/Operations_Agent/LangChain) ([architecture](V1/Agentic_AI/Operations_Agent/LangChain/README.md))

The same agent rebuilt with **LangChain 1.x**: `ChatPromptTemplate`, `create_agent` (a LangGraph loop), MCP tools loaded through
`langchain-mcp-adapters`, and an `InMemorySaver` checkpointer for conversation memory. Comparing it with stage 5 shows what the
framework replaces: the loop, tool wiring and memory, and what it leaves to you: architecture, prompts and safety.

## 7. The edshopper Operations Agent on Amazon EKS

📁 [`V1/Agentic_AI/edshopper_ops_agent_claude_desktop`](V1/Agentic_AI/edshopper_ops_agent_claude_desktop) · [full README](V1/Agentic_AI/edshopper_ops_agent_claude_desktop/README.md)

The capstone: an agent an on-call engineer could actually use, built around a real (demo) online store.

```mermaid
flowchart LR
    subgraph EKS["Amazon EKS · Auto Mode"]
        shop["edshopper<br/>web · catalog · cart · payment<br/>+ traffic generator"]
        fb["Fluent Bit"]
        prom["Prometheus → Grafana"]
    end
    cw["CloudWatch Logs"]
    gh["GitHub Actions / PRs"]
    shop -- logs --> fb --> cw
    shop -- metrics --> prom

    subgraph Agent["Claude Code + plugin edshopper-ops"]
        skills["skills: health-check · investigate · logs · health-page"]
        mcp["MCP: k8s · grafana · cloudwatch · github · github-prs"]
        hook["guard hook"]
    end
    mcp -- "read-only RBAC" --> shop
    mcp -- "Grafana Viewer" --> prom
    mcp -- "read-only IAM role" --> cw
    mcp -- "read-only token" --> gh
```

**What it demonstrates**

| Area | Details |
| --- | --- |
| Agent design | Claude Code **plugin** with a local marketplace: 5 MCP servers (custom Kubernetes server in Python, official Grafana and AWS CloudWatch servers, GitHub's remote read-only servers), 4 **skills** with written thresholds, a health **page** generated from tool data, not typed by the model |
| Guardrails | 5 layers. The identities are the real limit; everything else is a safety net. The only change the agent can make is a deployment restart, and it asks first |
| Infrastructure as code | `up.sh` / `down.sh` build and remove everything: EKS **Auto Mode**, ECR, IAM, Helm releases; idempotent steps |
| Observability | JSON logs → Fluent Bit → CloudWatch (EKS Pod Identity, no static keys); Prometheus metrics via ServiceMonitor; Grafana |
| Reliability testing | `faults.sh`: payment timeouts, memory leak → OOMKilled, CPU saturation, bad image → ImagePullBackOff; each has an acceptance test |
| Spec-driven work | [spec](V1/Agentic_AI/edshopper_ops_agent_claude_desktop/specs/spec.md), [guardrails](V1/Agentic_AI/edshopper_ops_agent_claude_desktop/specs/guardrails.md), [GitHub pipeline monitor](V1/Agentic_AI/edshopper_ops_agent_claude_desktop/specs/github-pipeline-monitor.md), [EKS rightsizing report](V1/Agentic_AI/edshopper_ops_agent_claude_desktop/specs/rightsizing-report.md) |
| Cost awareness | about $7–8/day while running; documented teardown; costs stated in each spec |

**Example:** after `faults.sh payment-errors`, asking *"Customers say they cannot pay. Why?"* makes the agent trace web → payment,
quote `payment gateway timeout` from CloudWatch, show the 5xx rate from Prometheus, and say what a person should do, without changing anything.

---

## Skills demonstrated

| Area | Tools and concepts |
| --- | --- |
| **Machine learning** | pandas, scikit-learn (linear regression, decision trees), feature encoding, train/test split, R², accuracy, joblib |
| **Generative AI** | RAG, chunking strategy, vector search (ChromaDB, cosine), grounded prompting, source citation, OpenAI-compatible APIs |
| **Agentic AI** | Claude API tool use, agent loops, MCP servers and clients, LangChain 1.x / LangGraph, memory, Claude Code plugins, skills, hooks |
| **Cloud and platform** | AWS (EKS Auto Mode, IAM, EKS Pod Identity, ECR, CloudWatch Logs, VPC), Kubernetes (RBAC, Deployments, Services, ServiceMonitor), Helm, eksctl, Docker |
| **Observability** | Prometheus, Grafana, Fluent Bit, structured JSON logging, request correlation IDs |
| **Security** | least privilege, short-lived tokens, read-only identities, layered guardrails, prompt-injection awareness (log text is data), secret scanning |
| **Engineering practice** | specs with acceptance tests, idempotent scripts, fault injection, feature branches and pull requests, documentation |

---

## Repository map

```text
.
├── .github/workflows/secret-scan.yml      Gitleaks on every push and pull request
└── V1/
    ├── ML/                                1 · regression, classification, model API
    ├── projects/ML_Regression/            1 · incident-history data preparation
    ├── k8s_api/                           2 · Kubernetes API from FastAPI
    ├── genai/                             3 · RAG: ingestion, orchestrator, wiki knowledge base
    ├── embeddings/                        3 · labeled tickets dataset
    └── Agentic_AI/
        ├── Operations_Agent/
        │   ├── claude_agent/              4–5 · MCP servers, agent V1 → V2
        │   ├── Default_Agent/             5 · layered agent with memory (architecture doc)
        │   ├── LangChain/                 6 · same agent on LangChain / LangGraph
        │   └── k8s/                       sample workloads for a local cluster
        └── edshopper_ops_agent_claude_desktop/
                                           7 · production-style Operations Agent on EKS
```

## Running the projects

Each stage has its own `requirements.txt`. The usual pattern:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r V1/<stage>/requirements.txt
```

- Notebooks: open in Jupyter or VS Code.
- RAG: `python ingestion.py`, then `python orchestrator.py`; needs an API key in `V1/genai/RAG/.env`.
- Agents (stages 4–6): start the MCP server(s), then the agent and the Streamlit chat; needs `ANTHROPIC_API_KEY` and a kubeconfig (minikube works).
- Operations Agent (stage 7): follow its [README](V1/Agentic_AI/edshopper_ops_agent_claude_desktop/README.md). It creates billable AWS resources.

Secrets live in local `.env` files and the OS keychain. They are git-ignored, and CI scans for leaks.

## What's next

- [ ] GitHub pipeline skills: `pipeline-triage`, `pr-checks`, `pipeline-trends` ([spec](V1/Agentic_AI/edshopper_ops_agent_claude_desktop/specs/github-pipeline-monitor.md))
- [ ] EKS Auto Mode **pod rightsizing** in Recommend mode, with a weekly report ([spec](V1/Agentic_AI/edshopper_ops_agent_claude_desktop/specs/rightsizing-report.md))
- [ ] Embedding-based ticket classification on [`tickets.csv`](V1/embeddings/tickets.csv)
- [ ] Neural networks with PyTorch on the house-price dataset ([`V1/ML/NN/pytorch`](V1/ML/NN/pytorch))
- [ ] Evaluation harness: run the agent's acceptance tests automatically after each change

---

<sub>Built by <a href="https://github.com/samishken">@samishken</a>. The edshopper store is a demo: its traffic and orders are simulated.</sub>
