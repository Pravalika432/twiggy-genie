
import os
import json
import logging
import traceback

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from google import genai
from google.genai import types

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

router = APIRouter()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("twiggy-ai")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

MCP_SERVER_URL = os.getenv(
    "MCP_SERVER_URL",
    "https://twiggy-genie-mcp-qmd2.onrender.com/mcp"
)

gemini = (
    genai.Client(api_key=GEMINI_API_KEY)
    if GEMINI_API_KEY else None
)


# --------------------------------------------------
# REQUEST MODEL
# --------------------------------------------------

class ChatRequest(BaseModel):
    message: str
    user_id: str = "twiggy-demo-user"


# --------------------------------------------------
# ERROR DETAILS
# --------------------------------------------------

def get_root_error(error):
    """Extract nested errors from ExceptionGroup."""

    if hasattr(error, "exceptions"):
        return " | ".join(
            get_root_error(exc)
            for exc in error.exceptions
        )

    return f"{type(error).__name__}: {str(error)}"


# --------------------------------------------------
# MCP TOOL DECLARATIONS
# --------------------------------------------------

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


# --------------------------------------------------
# MCP RESULT PROCESSING
# --------------------------------------------------

def extract_tool_result(result):

    if getattr(result, "isError", False):
        return {"error": "MCP tool execution failed"}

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

    logger.info("Calling tool: %s", name)
    logger.info("Arguments: %s", arguments)

    result = await session.call_tool(
        name=name,
        arguments=arguments
    )

    output = extract_tool_result(result)

    logger.info("Tool output: %s", output)

    return output


# --------------------------------------------------
# SYSTEM INSTRUCTIONS
# --------------------------------------------------

def get_system_instruction(user_id, tool_names):

    return f"""
You are Twiggy Genie, an intelligent food ordering assistant.

User ID: {user_id}

Available MCP tools:
{", ".join(tool_names)}

RESTAURANT SEARCH:
- Always call search_restaurants for restaurant searches.
- Extract the city from the user's message.
- Extract cuisine if mentioned.
- For vegetarian requests, pass vegetarian=true
  if the tool supports it.
- Never invent restaurant results.

MENUS:
- Use get_menu to retrieve restaurant menus.
- Use actual restaurant IDs.

CART:
- Use add_to_cart to add dishes.
- Use view_cart to display the cart.
- Pass the correct user ID.

ORDERS:
- Use preview_order for order totals.
- Never place an order without explicit confirmation.
- Follow the MCP confirmation process.
- Use track_order and cancel_order when requested.

RULES:
- Never invent prices, menus, restaurants or order IDs.
- Never claim an action succeeded unless the tool confirms it.
- Ask short follow-up questions when necessary.
- Be friendly and concise.
"""


# --------------------------------------------------
# AI CHAT ENDPOINT
# --------------------------------------------------

@router.post("/ai/chat")
async def ai_chat(request: ChatRequest):

    if not gemini:
        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY is missing."
        )

    if not request.message.strip():
        raise HTTPException(
            status_code=400,
            detail="Please enter a message."
        )

    try:

        logger.info("Connecting to MCP: %s", MCP_SERVER_URL)

        async with streamablehttp_client(
            MCP_SERVER_URL
        ) as (read_stream, write_stream, _):

            async with ClientSession(
                read_stream,
                write_stream
            ) as session:

                logger.info("Initializing MCP session")

                await session.initialize()

                # DISCOVER TOOLS

                result = await session.list_tools()

                mcp_tools = result.tools

                if not mcp_tools:
                    raise Exception("MCP server returned no tools")

                tool_names = [
                    tool.name for tool in mcp_tools
                ]

                logger.info("Available tools: %s", tool_names)

                declarations = make_function_declarations(
                    mcp_tools
                )

                # GEMINI CONFIGURATION

                config = types.GenerateContentConfig(
                    system_instruction=get_system_instruction(
                        request.user_id,
                        tool_names
                    ),
                    tools=[
                        types.Tool(
                            function_declarations=declarations
                        )
                    ],
                    temperature=0.2
                )

                contents = [
                    types.Content(
                        role="user",
                        parts=[
                            types.Part(text=request.message)
                        ]
                    )
                ]

                # AI TOOL-CALLING LOOP

                for iteration in range(6):

                    logger.info(
                        "Gemini iteration: %s",
                        iteration + 1
                    )

                    response = gemini.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=contents,
                        config=config
                    )

                    if not response.candidates:
                        return {
                            "reply": "I couldn't generate a response."
                        }

                    candidate = response.candidates[0]

                    contents.append(candidate.content)

                    function_calls = [
                        part.function_call
                        for part in candidate.content.parts
                        if part.function_call
                    ]

                    # FINAL AI RESPONSE

                    if not function_calls:

                        return {
                            "reply": response.text or
                            "I couldn't find an answer."
                        }

                    function_responses = []

                    # EXECUTE MCP TOOLS

                    for call in function_calls:

                        tool_name = call.name
                        arguments = dict(call.args or {})

                        tool_definition = next(
                            (
                                tool for tool in mcp_tools
                                if tool.name == tool_name
                            ),
                            None
                        )

                        if not tool_definition:

                            tool_result = {
                                "error": "Unknown MCP tool"
                            }

                        else:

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

                                logger.exception(
                                    "MCP tool execution failed"
                                )

                                tool_result = {
                                    "error": get_root_error(
                                        tool_error
                                    )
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
                    "reply": "Too many tool calls. Please try again."
                }

    except HTTPException:
        raise

    except Exception as error:

        root_error = get_root_error(error)

        logger.error(
            "FULL AI ERROR:\n%s",
            traceback.format_exc()
        )

        raise HTTPException(
            status_code=502,
            detail=root_error
        )
