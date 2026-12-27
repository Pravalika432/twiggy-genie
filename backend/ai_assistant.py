
import os
import json
import logging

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
    if GEMINI_API_KEY
    else None
)


# --------------------------------------------------
# REQUEST MODEL
# --------------------------------------------------

class ChatRequest(BaseModel):
    message: str
    user_id: str = "twiggy-demo-user"


# --------------------------------------------------
# GEMINI TOOL DECLARATIONS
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
        return {
            "error": "MCP tool execution failed."
        }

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

    logger.info("Calling MCP tool: %s", name)
    logger.info("Arguments: %s", arguments)

    result = await session.call_tool(
        name=name,
        arguments=arguments
    )

    output = extract_tool_result(result)

    logger.info("MCP result: %s", output)

    return output


# --------------------------------------------------
# SYSTEM INSTRUCTIONS
# --------------------------------------------------

def get_system_instruction(user_id, tool_names):

    return f"""
You are Twiggy Genie, an intelligent AI food ordering assistant.

USER ID:
{user_id}

AVAILABLE MCP TOOLS:
{", ".join(tool_names)}

YOUR RESPONSIBILITIES:

1. RESTAURANT SEARCH

When the user asks for restaurants:
- Always use search_restaurants.
- Extract the city from the user's message.
- Extract cuisine if mentioned.
- For vegetarian requests, pass vegetarian=true.
- Never invent restaurant results.

Example:
User: Find vegetarian restaurants in Mumbai.

Call:
search_restaurants(
    city="Mumbai",
    vegetarian=true
)

2. MENU

When the user asks to see a restaurant menu:
- Use get_menu.
- Pass the correct restaurant ID.
- Only show dishes returned by the tool.

3. CART

When the user wants to add food:
- Use add_to_cart.
- Pass the user's ID.
- Pass the dish ID and quantity required by the tool.

When the user asks to see their cart:
- Use view_cart.

4. ORDER PREVIEW

When the user asks for an order total:
- Use preview_order.
- Show the actual returned total.

5. ORDER PLACEMENT

- Never place an order without explicit user confirmation.
- Follow the confirmation process required by the MCP tools.
- Never invent confirmation IDs or order IDs.

6. ORDER TRACKING

- Use track_order for tracking.
- Use cancel_order only when the user asks to cancel.

IMPORTANT RULES:

- Never invent restaurants, prices, menus or order statuses.
- Never claim an action succeeded unless the tool confirms it.
- Ask a short follow-up if required information is missing.
- Use the available MCP tools instead of pretending to execute actions.
- Pass user_id={user_id} whenever a tool requires it.
- Be friendly, natural and concise.
"""


# --------------------------------------------------
# AI CHAT ENDPOINT
# --------------------------------------------------

@router.post("/ai/chat")
async def ai_chat(request: ChatRequest):

    if not gemini:
        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY is missing in Render environment."
        )

    if not request.message.strip():
        raise HTTPException(
            status_code=400,
            detail="Please enter a message."
        )

    try:

        logger.info("User message: %s", request.message)

        # CONNECT TO MCP SERVER

        async with streamablehttp_client(
            MCP_SERVER_URL
        ) as (
            read_stream,
            write_stream,
            _
        ):

            async with ClientSession(
                read_stream,
                write_stream
            ) as session:

                await session.initialize()

                # DISCOVER AVAILABLE TOOLS

                mcp_response = await session.list_tools()

                mcp_tools = mcp_response.tools

                tool_names = [
                    tool.name for tool in mcp_tools
                ]

                logger.info(
                    "Available MCP tools: %s",
                    tool_names
                )

                if not mcp_tools:
                    raise HTTPException(
                        status_code=503,
                        detail="No MCP tools found."
                    )

                declarations = make_function_declarations(
                    mcp_tools
                )

                # GEMINI CONFIGURATION

                system_instruction = get_system_instruction(
                    request.user_id,
                    tool_names
                )

                config = types.GenerateContentConfig(
                    system_instruction=system_instruction,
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
                            types.Part(
                                text=request.message
                            )
                        ]
                    )
                ]

                # TOOL CALLING LOOP

                for iteration in range(6):

                    response = gemini.models.generate_content(
                        model="gemini-2.5-flash",
                        contents=contents,
                        config=config
                    )

                    if not response.candidates:
                        return {
                            "reply": "I couldn't generate a response. Please try again."
                        }

                    candidate = response.candidates[0]

                    contents.append(candidate.content)

                    function_calls = [
                        part.function_call
                        for part in candidate.content.parts
                        if part.function_call
                    ]

                    # NO MORE TOOL CALLS

                    if not function_calls:

                        return {
                            "reply": response.text or
                            "I couldn't find an answer. Please try again."
                        }

                    function_responses = []

                    # EXECUTE MCP TOOLS

                    for function_call in function_calls:

                        tool_name = function_call.name

                        arguments = dict(
                            function_call.args or {}
                        )

                        # VERIFY TOOL EXISTS

                        tool_definition = next(
                            (
                                tool for tool in mcp_tools
                                if tool.name == tool_name
                            ),
                            None
                        )

                        if not tool_definition:

                            tool_result = {
                                "error": f"Unknown MCP tool: {tool_name}"
                            }

                        else:

                            properties = (
                                tool_definition.inputSchema or {}
                            ).get("properties", {})

                            # AUTOMATIC USER ID

                            if "user_id" in properties:
                                arguments.setdefault(
                                    "user_id",
                                    request.user_id
                                )

                            # EXECUTE TOOL

                            try:

                                tool_result = await run_mcp_tool(
                                    session,
                                    tool_name,
                                    arguments
                                )

                            except Exception as tool_error:

                                logger.exception(
                                    "MCP tool failed"
                                )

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

        logger.exception("Twiggy Genie AI error")

        raise HTTPException(
            status_code=502,
            detail=f"AI assistant error: {str(error)}"
        )
