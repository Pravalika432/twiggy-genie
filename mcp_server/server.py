import os
import uvicorn
from starlette.middleware.cors import CORSMiddleware
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
import requests

mcp = FastMCP(
    "Twiggy Genie",
    transport_security=TransportSecuritySettings(
        allowed_hosts=[
            "twiggy-genie-mcp-qmd2.onrender.com",
            "twiggy-genie-mcp-qmd2.onrender.com:*"
        ]
    )
)

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")



@mcp.tool()
def search_restaurants(
    city: str = "",
    cuisine: str = "",
    vegetarian: bool = False
):
    """Search restaurants by city and cuisine. Set vegetarian=True to return vegetarian restaurants only."""

    params = {}

    if city:
        params["city"] = city

    if cuisine:
        params["cuisine"] = cuisine

    if vegetarian:
        params["vegetarian"] = True

    try:
        response = requests.get(
            f"{API_URL}/search",
            params=params,
            timeout=20
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException as error:
        return {"error": str(error)}


@mcp.tool()
def get_menu(restaurant_id: str):
    """Get all dishes from a restaurant."""

    response = requests.get(
        f"{API_URL}/restaurants/{restaurant_id}/menu"
    )

    return response.json()
@mcp.tool()
def add_to_cart(
    user_id: str,
    dish_id: str,
    quantity: int = 1,
    diet: str = "veg",
    allergens: list[str] = []
):
    """Add a dish to the user's shopping cart."""

    response = requests.post(
        f"{API_URL}/cart/add",
        json={
            "user_id": user_id,
            "dish_id": dish_id,
            "quantity": quantity,
            "diet": diet,
            "allergens": allergens
        }
    )

    return response.json()
@mcp.tool()
def view_cart(user_id: str):
    """View all items in the user's cart."""

    response = requests.get(
        f"{API_URL}/cart/{user_id}"
    )

    return response.json()
@mcp.tool()
def preview_order(user_id: str):
    """Preview the order and generate a confirmation ID."""

    response = requests.post(
        f"{API_URL}/order/confirm/{user_id}"
    )

    return response.json()
@mcp.tool()
def place_order(user_id: str, confirmation_id: str):
    """Place an order after customer confirmation."""

    response = requests.post(
        f"{API_URL}/order/place/{user_id}",
        params={"confirmation_id": confirmation_id}
    )

    return response.json()
@mcp.tool()
def track_order(order_id: str):
    """Track the status of a food order."""

    response = requests.get(
        f"{API_URL}/order/track/{order_id}"
    )

    return response.json()
@mcp.tool()
def cancel_order(order_id: str):
    """Cancel an existing food order."""

    response = requests.post(
        f"{API_URL}/order/cancel/{order_id}"
    )

    return response.json()
if __name__ == "__main__":
    app = CORSMiddleware(
        app=mcp.streamable_http_app(),
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Mcp-Session-Id", "MCP-Protocol-Version"]
    )

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.getenv("PORT", 8001))
    )