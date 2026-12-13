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
from pyexpat.errors import messages

# SERVER = "http://127.0.0.1:8002/mcp"  # Custom MCP server URL
SERVER = "http://127.0.0.1:8080/mcp"  # Default MCP server URL

app = FastAPI()  # (client side)Create the FastAPI application that the @app.post routes attach to
load_dotenv()  # Load environment variables from a .env file if present
SYSTEM = "You are an operations agent for AWS and Kubernetes. Use the tools to answer. Restart something only when the user asks."
MODEL = "claude-opus-5-5"  # LLM model to use for the agent
claude = anthropic.AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))


# Only accept a question as input to the /ask endpoint must be sting format
class Question(BaseModel):
    query: str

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
    async with Client(SERVER) as mcp:
        #mcp_list_response = await mcp.list_tools()  # Wait to receive the list of tools from the MCP server (first thing to do when the ask function is called))
        # return mcp_list_response  # Return the list of tools to the ask function
        # Print only the list of tools
        for tool in (await mcp.list_tools()).tools:
            tools.append({"name": tool.name, "description": tool.description, "input_schema": tool.input_schema})
        return tools


# function for LLM too pick a tool (connect to llm - Claude for this exercise)
async def ask_llm(messages, tools_list):
    return await claude.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM,
        tools=tools_list,
        messages=messages
    )

# connect to the MCP server and run the tool that the LLM has selected
async def run_tool(tool):
    async with Client(SERVER) as mcp:
        response = await mcp.call_tool(tool.name, tool.input)  # mcp server is connecting to k8s and get the response from the tool
    return response

def tools_process(response):
    return [
        block
        for block in response.content
        if block.type == "tool_use"
    ]

# Agent
# Why do we need @ The `@` symbol in Python is used to denote a decorator.
# In the context of FastAPI, decorators are used to define routes for your web application.
@app.post("/ask")
async def ask(question: Question):
    tools_list = await list_tools()  # Wait to receive the response from the MCP server
    messages = [{"role": "user", "content": question.query}]
    llm_response = await ask_llm(messages, tools_list)  # which tool it exactly should call
    call_data = tools_process(llm_response)

    tool_response = await run_tool(call_data[0])

    messages.append({
        "role": "assistant",
        "content": llm_response.content
    })

    messages.append({
        "role": "user",
        "content": [
            {
                "type": "tool_result",
                "tool_use_id": call_data[0].id,
                "content": tool_response.content
            }
        ]
    })

    final_llm_response = await ask_llm(messages, tools_list)

    for block in final_llm_response.content:
        if block.type == "text":
            return block.text

    return llm_response

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=9000)