
import os
import json

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from google import genai
from google.genai import types
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

router = APIRouter()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MCP_SERVER_URL = os.getenv(
    "MCP_SERVER_URL",
    "https://twiggy-genie-mcp-qmd2.onrender.com/mcp"
)

if GEMINI_API_KEY:
    gemini = genai.Client(api_key=GEMINI_API_KEY)
else:
    gemini = None


class ChatRequest(BaseModel):
    message: str
    user_id: str = "twiggy-demo-user"


def make_function_declarations(mcp_tools):
    declarations = []

    for tool in mcp_tools:
        schema = tool.inputSchema or {
            "type": "object",
            "properties": {}
        }

        declarations.append(
            types.FunctionDeclaration(
                name=tool.name,
                description=tool.description or tool.name,
                parameters_json_schema=schema
            )
        )

    return declarations


def extract_tool_result(result):
    if getattr(result, "isError", False):
        return {"error": "The MCP tool returned an error."}

    output = []

    for item in result.content:
        if hasattr(item, "text"):
            try:
                output.append(json.loads(item.text))
            except (ValueError, TypeError):
                output.append(item.text)

    if len(output) == 1:
        return output[0]

    return output


async def run_mcp_tool(session, name, arguments):
    result = await session.call_tool(
        name=name,
        arguments=arguments
    )
    return extract_tool_result(result)


@router.post("/ai/chat")
async def ai_chat(request: ChatRequest):
    if not gemini:
        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY is missing in backend environment."
        )

    if not request.message.strip():
        raise HTTPException(
            status_code=400,
            detail="Please enter a message."
        )

    try:
        async with streamablehttp_client(MCP_SERVER_URL) as (
            read_stream,
            write_stream,
            _
        ):
            async with ClientSession(
                read_stream,
                write_stream
            ) as session:

                await session.initialize()

                mcp_response = await session.list_tools()
                mcp_tools = mcp_response.tools

                declarations = make_function_declarations(mcp_tools)

                if not declarations:
                    raise HTTPException(
                        status_code=503,
                        detail="No tools were found on the MCP server."
                    )

                system_instruction = f"""
You are Twiggy Genie, a helpful food ordering assistant.

The user's ID is: {request.user_id}

Use the available MCP tools to answer food and ordering requests.
Never invent restaurants, menus, prices, availability, cart contents,
order IDs, or order statuses.

For restaurant searches, use search_restaurants.
For menus, use get_menu.
For cart operations, use add_to_cart and view_cart.
For order totals, use preview_order.
Only place an order after the user clearly confirms.
Use place_order only after the confirmation process required by the tool.
Use track_order to check an order.
Use cancel_order only when the user asks to cancel.

Pass the user's ID whenever a tool requires it.
Ask a short follow-up if essential information is missing.
Be conversational and concise.
"""

                contents = [
                    types.Content(
                        role="user",
                        parts=[
                            types.Part(
                                text=request.message
                            )
                        ]
                    )
                ]

                config = types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    tools=[
                        types.Tool(
                            function_declarations=declarations
                        )
                    ],
                    temperature=0.2
                )

                for _ in range(6):
                    response = gemini.models.generate_content(
                        model="gemini-2.5-flash",
                        contents=contents,
                        config=config
                    )

                    candidate = response.candidates[0]
                    contents.append(candidate.content)

                    function_calls = [
                        part.function_call
                        for part in candidate.content.parts
                        if part.function_call
                    ]

                    if not function_calls:
                        return {
                            "reply": response.text or
                            "I couldn't generate a response. Please try again."
                        }

                    function_responses = []

                    for function_call in function_calls:
                        tool_name = function_call.name
                        arguments = dict(function_call.args or {})

                        # Add the demo user ID if a tool requires it.
                        tool_definition = next(
                            (
                                tool for tool in mcp_tools
                                if tool.name == tool_name
                            ),
                            None
                        )

                        if tool_definition:
                            properties = (
                                tool_definition.inputSchema or {}
                            ).get("properties", {})

                            if "user_id" in properties:
                                arguments.setdefault(
                                    "user_id",
                                    request.user_id
                                )

                        try:
                            tool_result = await run_mcp_tool(
                                session,
                                tool_name,
                                arguments
                            )
                        except Exception as tool_error:
                            tool_result = {
                                "error": str(tool_error)
                            }

                        function_responses.append(
                            types.Part.from_function_response(
                                name=tool_name,
                                response={
                                    "result": tool_result
                                }
                            )
                        )

                    contents.append(
                        types.Content(
                            role="user",
                            parts=function_responses
                        )
                    )

                return {
                    "reply": "I reached the tool-call limit. Please try a simpler request."
                }

    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=f"AI assistant error: {str(error)}"
        )
