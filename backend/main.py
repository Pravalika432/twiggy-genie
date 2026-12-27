from datetime import datetime, timedelta
import uuid
from pydantic import BaseModel, Field
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import json
from pathlib import Path

app = FastAPI(title="Twiggy Genie API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Find the dataset folder
BASE_DIR = Path(__file__).resolve().parent.parent
DATASET_DIR = BASE_DIR / "dataset"

# Load restaurant data
with open(DATASET_DIR / "restaurants.json", "r", encoding="utf-8") as file:
    restaurants = json.load(file)

# Load dish data
with open(DATASET_DIR / "dishes.json", "r", encoding="utf-8") as file:
    dishes = json.load(file)


@app.get("/")
def home():
    return {"message": "Welcome to Twiggy Genie API!"}


@app.get("/restaurants")
def get_restaurants():
    return restaurants


@app.get("/dishes")
def get_dishes():
    return dishes


@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str):
    menu = [
        dish for dish in dishes
        if dish["restaurant_id"] == restaurant_id
    ]
    return menu


@app.get("/search")
def search_restaurants(
    city: str = None,
    cuisine: str = None,
    vegetarian: bool = None,
    max_price: int = None,
    min_rating: float = None
):
    results = []

    for restaurant in restaurants:
        if city and restaurant["city"].lower() != city.lower():
            continue

        if cuisine and restaurant["cuisine"].lower() != cuisine.lower():
            continue

        if min_rating and restaurant["rating"] < min_rating:
            continue

        if restaurant["is_open"] is False:
            continue

        menu = [
            dish for dish in dishes
            if dish["restaurant_id"] == restaurant["id"]
        ]

        if vegetarian is True:
            menu = [
                dish for dish in menu
                if dish["veg_type"] == "veg"
            ]

        if max_price is not None:
            menu = [
                dish for dish in menu
                if dish["price"] <= max_price
            ]

        if menu:
            results.append({
                "restaurant": restaurant,
                "matching_dishes": menu
            })

    return {
        "total": len(results),
        "results": results
    }


def is_dish_safe(dish, diet, allergens):
    # Check allergies first
    dish_allergens = [
        item.lower() for item in dish["allergens"]
    ]

    for allergen in allergens:
        if allergen.lower() in dish_allergens:
            return False

    # Check food preference
    if diet == "veg":
        if dish["veg_type"] != "veg":
            return False

    elif diet == "eggetarian":
        if dish["veg_type"] == "nonveg":
            return False

    elif diet == "jain":
        if dish["veg_type"] != "veg":
            return False

        if not dish["jain_friendly"]:
            return False

    return True


@app.get("/safe-dishes")
def get_safe_dishes(
    diet: str = "veg",
    allergens: str = ""
):
    allergy_list = [
        item.strip()
        for item in allergens.split(",")
        if item.strip()
    ]

    safe_dishes = [
        dish for dish in dishes
        if is_dish_safe(dish, diet.lower(), allergy_list)
    ]

    return {
        "diet": diet,
        "excluded_allergens": allergy_list,
        "total_safe_dishes": len(safe_dishes),
        "dishes": safe_dishes
    }
# Cart request structure
class CartItemRequest(BaseModel):
    user_id: str
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)
    diet: str = "veg"
    allergens: list[str] = []


# Temporary cart storage
carts = {}

@app.post("/cart/add")
def add_to_cart(request: CartItemRequest):

    # Find the requested dish
    dish = next(
        (d for d in dishes if d["id"] == request.dish_id),
        None
    )

    if dish is None:
        return {"error": "Dish not found"}

    # Check food restrictions
    if not is_dish_safe(
        dish, request.diet.lower(), request.allergens
    ):
        return {"error": "This dish violates your food restrictions"}

    # Find its restaurant
    restaurant = next(
        (r for r in restaurants if r["id"] == dish["restaurant_id"]),
        None
    )

    if restaurant is None or restaurant["is_open"] is False:
        return {"error": "Restaurant is closed or unavailable"}

    # Create a cart for this user if needed
    user_cart = carts.setdefault(request.user_id, [])

    # Add the dish
    user_cart.append({
        "dish_id": dish["id"],
        "name": dish["name"],
        "price": dish["price"],
        "quantity": request.quantity
    })

    return {
        "message": "Item added successfully",
        "cart": user_cart
    }


@app.get("/cart/{user_id}")
def view_cart(user_id: str):

    user_cart = carts.get(user_id, [])

    total = sum(
        item["price"] * item["quantity"]
        for item in user_cart
    )

    return {
        "user_id": user_id,
        "items": user_cart,
        "total_items": sum(item["quantity"] for item in user_cart),
        "total_price": total
    }
@app.post("/cart/add")
def add_to_cart(request: CartItemRequest):

    dish = next(
        (item for item in dishes if item["id"] == request.dish_id),
        None
    )

    if dish is None:
        return {"error": "Dish not found"}

    if not is_dish_safe(dish, request.diet, request.allergens):
        return {"error": "This dish does not meet your food preferences"}

    restaurant = next(
        (r for r in restaurants if r["id"] == dish["restaurant_id"]),
        None
    )

    if restaurant is None or not restaurant["is_open"]:
        return {"error": "Restaurant is closed or unavailable"}

    user_cart = carts.setdefault(request.user_id, [])

    user_cart.append({
        "dish_id": dish["id"],
        "name": dish["name"],
        "quantity": request.quantity,
        "price": dish["price"]
    })

    return {
        "message": "Item added to cart!",
        "cart": user_cart
    }
@app.get("/cart/{user_id}")
def view_cart(user_id: str):

    user_cart = carts.get(user_id, [])

    total = sum(
        item["price"] * item["quantity"]
        for item in user_cart
    )

    return {
        "user_id": user_id,
        "items": user_cart,
        "total_items": len(user_cart),
        "total_amount": total
    }

@app.delete("/cart/{user_id}/{dish_id}")
def remove_from_cart(user_id: str, dish_id: str):

    if user_id not in carts:
        return {"error": "Cart not found"}

    carts[user_id] = [
        item for item in carts[user_id]
        if item["dish_id"] != dish_id
    ]

    return {
        "message": "Item removed from cart",
        "cart": carts[user_id]
    }

@app.get("/order/preview/{user_id}")
def preview_order(user_id: str):

    user_cart = carts.get(user_id, [])

    if not user_cart:
        return {"error": "Your cart is empty"}

    total = sum(
        item["price"] * item["quantity"]
        for item in user_cart
    )

    return {
        "user_id": user_id,
        "items": user_cart,
        "subtotal": total,
        "delivery_fee": 30,
        "grand_total": total + 30,
        "message": "Please confirm before placing your order."
    }

orders = {}

@app.post("/order/place/{user_id}")
def place_order(user_id: str):

    user_cart = carts.get(user_id, [])

    if not user_cart:
        return {"error": "Your cart is empty"}

    order_id = str(uuid.uuid4())[:8]

    total = sum(
        item["price"] * item["quantity"]
        for item in user_cart
    )

    orders[order_id] = {
        "order_id": order_id,
        "user_id": user_id,
        "items": user_cart.copy(),
        "total": total + 30,
        "status": "PLACED"
    }

    carts[user_id] = []

    return {
        "message": "Order placed successfully!",
        "order": orders[order_id]
    }

@app.get("/order/track/{order_id}")
def track_order(order_id: str):

    order = orders.get(order_id)

    if order is None:
        return {"error": "Order not found"}

    return {
        "order_id": order_id,
        "status": order["status"],
        "total": order["total"],
        "items": order["items"]
    }

@app.post("/order/cancel/{order_id}")
def cancel_order(order_id: str):

    order = orders.get(order_id)

    if order is None:
        return {"error": "Order not found"}

    if order["status"] in ["OUT_FOR_DELIVERY", "DELIVERED"]:
        return {"error": "Order cannot be cancelled now"}

    order["status"] = "CANCELLED"

    return {
        "message": "Order cancelled successfully",
        "order_id": order_id,
        "status": order["status"]
    }

@app.post("/order/simulate/{order_id}")
def simulate_order(order_id: str):

    order = orders.get(order_id)

    if order is None:
        return {"error": "Order not found"}

    stages = [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED"
    ]

    current_status = order["status"]

    if current_status == "CANCELLED":
        return {"error": "Cancelled orders cannot be simulated"}

    current_index = stages.index(current_status)

    if current_index < len(stages) - 1:
        order["status"] = stages[current_index + 1]

    return {
        "order_id": order_id,
        "status": order["status"]
    }

confirmations = {}

@app.post("/order/confirm/{user_id}")
def confirm_order(user_id: str):

    user_cart = carts.get(user_id, [])

    if not user_cart:
        return {"error": "Your cart is empty"}

    total = sum(
        item["price"] * item["quantity"]
        for item in user_cart
    ) + 30

    confirmation_id = str(uuid.uuid4())

    confirmations[confirmation_id] = {
        "user_id": user_id,
        "total": total,
        "items": user_cart.copy(),
        "expires_at": datetime.now() + timedelta(minutes=10),
        "used": False
    }

    return {
    "user_id": user_id,
    "items": user_cart,
    "subtotal": total - 30,
    "delivery_fee": 30,
    "grand_total": total,
    "confirmation_id": confirmation_id,
    "message": "Please review and confirm your order."
}

@app.post("/order/place/{user_id}")
def place_order(user_id: str, confirmation_id: str):

    confirmation = confirmations.get(confirmation_id)

    if confirmation is None:
        return {"error": "Invalid confirmation ID"}

    if confirmation["user_id"] != user_id:
        return {"error": "Confirmation does not belong to this user"}

    if confirmation["used"]:
        return {"error": "Confirmation already used"}

    if datetime.now() > confirmation["expires_at"]:
        return {"error": "Confirmation expired. Preview again."}

    if carts.get(user_id, []) != confirmation["items"]:
        return {"error": "Cart changed. Please preview again."}

    order_id = str(uuid.uuid4())[:8]

    orders[order_id] = {
        "order_id": order_id,
        "user_id": user_id,
        "items": confirmation["items"],
        "total": confirmation["total"],
        "status": "PLACED"
    }

    confirmation["used"] = True
    carts[user_id] = []

    return {
        "message": "Order placed successfully!",
        "order": orders[order_id]
    }
from ai_assistant import router as ai_router

app.include_router(ai_router)