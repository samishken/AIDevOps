# For Agent to work I need Prompt, LLM & MCP Client,
# in this file I will create a FastAPI application that will handle the /ask endpoint, which will receive a question from the user, send it to the LLM (Claude), and return the response to the user.
# It has the Agent, MCP Client, MCP Server, and LLM (Claude) all working together to answer the user's question.
import os
import uvicorn
import anthropic
from dotenv import load_dotenv
from mcp import Client
from fastapi import FastAPI
from pydantic import BaseModel

SERVERS = ["http://127.0.0.1:8002/mcp",   # custom k8s MCP server (k8s_mcp_server.py)
           "http://127.0.0.1:8080/mcp"]   # default k8s MCP server (k8s_default_mcp_server.py)
# Run only the server(s) you want: the agent skips any that are not running.

WHERE = {}
app = FastAPI()  # (client side)Create the FastAPI application that the @app.post routes attach to
load_dotenv()  # Load environment variables from a .env file if present
SYSTEM = ("You are an operations agent for AWS and Kubernetes. Use the tools to answer. "
          "Call as many tools as you need, one after another, before you answer. Restart something only when the user asks.")
MODEL = "claude-opus-5-5"  # LLM model to use for the agent
claude = anthropic.AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))


# Only accept a question as input to the /ask endpoint must be sting format
class Question(BaseModel):
    query: str
    history: list = []                  # NEW: earlier messages, [{"role": "user" or "assistant", "content": "..."}]

# **MCP Client** is a Python client library that allows you to interact with the MCP server.
# It provides methods for listing available tools and calling specific tools on the server.
# Why use async and await?
# The `async` and `await` keywords are used in Python to define asynchronous functions and to wait for the completion of asynchronous operations, respectively.
# This allows for non-blocking code execution, which is particularly useful in web applications where you want to handle multiple requests concurrently without waiting for
# one request to finish before starting another.
# In this case, it allows the FastAPI application to handle multiple requests to the `/ask` endpoint without blocking.
# this function is used to list the tools available in the MCP server
async def list_tools():
    tools = []
    WHERE.clear()  # forget tools of servers that have been stopped since the last question
    for url in SERVERS:
        try:
            async with Client(url) as mcp:  # Create an asynchronous context for the MCP client
                for tool in (await mcp.list_tools()).tools:  # Await the list of tools from the MCP server
                    tools.append({"name": tool.name, "description": tool.description, "input_schema": tool.input_schema})
                    WHERE[tool.name] = url  # Store the URL of the MCP server for each tool
        except Exception as error:  # this server is not running: skip it and use the others
            print(f"MCP server {url} is not reachable, skipping it: {error}")

    return tools  # Return the list of tools with their names, descriptions, and input schemas

async def call_tool(name, arguments):
    async with Client(WHERE[name]) as mcp:  # Use the stored URL for the specific tool
        return (await mcp.call_tool(name, arguments)).content[0].text  # Await the result of calling the tool and return its content

async def ask_claude(messages, tools):
    return await claude.messages.create(
        model=MODEL, max_tokens=2048, system=SYSTEM, tools=tools, messages=messages)

def tool_calls(response):
    return [block for block in response.content if block.type == "tool_use"]


async def run_tools(calls):
    results = []
    for call in calls:
        text = await call_tool(call.name, call.input)
        results.append({"type": "tool_result", "tool_use_id": call.id, "content": text})
    return results


def answer(response):
    return next(block.text for block in response.content if block.type == "text")    # Claude may put a "thinking" block first, so take the text block

# Agent
# Why do we need @ The `@` symbol in Python is used to denote a decorator.
# In the context of FastAPI, decorators are used to define routes for your web application.
@app.post("/ask")
async def ask(question: Question):
    tools = await list_tools()
    messages = question.history + [
        {"role": "user", "content": question.query}]  # NEW: memory = old messages + the new question
    steps = []

    while True:
        response = await ask_claude(messages, tools)
        calls = tool_calls(response)
        if not calls:
            return {"answer": answer(response), "steps": steps}
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": await run_tools(calls)})
        steps += [call.name for call in calls]

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=9000)