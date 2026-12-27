
const API_URL = "https://twiggy-genie-qjcb.onrender.com";
const USER_ID = "twiggy-demo-user";

const container = document.getElementById("restaurants");
const count = document.getElementById("count");

let pendingConfirmationId = null;

// ---------------- API ----------------

async function apiRequest(endpoint, method = "GET", body = null) {
    const options = { method };

    if (body) {
        options.headers = {
            "Content-Type": "application/json"
        };
        options.body = JSON.stringify(body);
    }

    const response = await fetch(`${API_URL}${endpoint}`, options);

    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.detail || data.message || "API request failed");
    }

    return data;
}

// ---------------- SAFE HTML ----------------

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[char]);
}

// ---------------- DIET PREFERENCES ----------------

function getDietDetails() {
    return {
        diet: document.getElementById("dietPreference").value,
        allergens: document.getElementById("allergens").value
            .split(",")
            .map(item => item.trim())
            .filter(Boolean)
    };
}

// ---------------- RESTAURANT SEARCH ----------------

async function searchRestaurants() {
    const city = document.getElementById("city").value.trim();
    const cuisine = document.getElementById("cuisine").value.trim();

    if (!city) {
        count.textContent = "Please enter a city.";
        return;
    }

    container.innerHTML = "<p>Finding restaurants...</p>";

    try {
        const params = new URLSearchParams();

        params.set("city", city);

        if (cuisine) {
            params.set("cuisine", cuisine);
        }

        const data = await apiRequest(`/search?${params.toString()}`);

        const results = data.results || [];

        count.textContent = `${results.length} restaurants found`;

        if (!results.length) {
            container.innerHTML =
                '<p class="empty-message">No restaurants found. Try another search.</p>';
            return;
        }

        container.innerHTML = results.map(item => {
            const restaurant = item.restaurant || item;

            return `
                <div class="restaurant-card">
                    <h3>${escapeHTML(restaurant.name)}</h3>
                    <p>📍 ${escapeHTML(restaurant.city)}</p>
                    <p>🍽️ ${escapeHTML(restaurant.cuisine)}</p>
                    <p>⭐ ${escapeHTML(restaurant.rating)}</p>
                    <button onclick="viewMenu('${escapeHTML(restaurant.id)}')">
                        Explore Menu
                    </button>
                </div>
            `;
        }).join("");

    } catch (error) {
        container.innerHTML =
            `<p class="empty-message">${escapeHTML(error.message)}</p>`;
    }
}

// ---------------- RESTAURANT MENU ----------------

async function viewMenu(restaurantId) {
    container.innerHTML = "<p>Loading menu...</p>";

    try {
        const data = await apiRequest(
            `/restaurants/${encodeURIComponent(restaurantId)}/menu`
        );

        const dishes = Array.isArray(data)
            ? data
            : data.dishes || data.menu || [];

        if (!dishes.length) {
            container.innerHTML = "<p>No menu items found.</p>";
            return;
        }

        container.innerHTML = `
            <div style="grid-column:1/-1">
                <h2>Restaurant Menu</h2>
                <div class="dish-list">
                    ${dishes.map(dish => `
                        <div class="dish-card">
                            <h3>${escapeHTML(dish.name)}</h3>
                            <p>₹${escapeHTML(dish.price)}</p>
                            <p>${escapeHTML(dish.description || "")}</p>
                            <p>${escapeHTML(dish.is_veg ? "🟢 Vegetarian" : "🔴 Non-vegetarian")}</p>
                            <button onclick="addToCart('${escapeHTML(dish.id)}')">
                                Add to Cart
                            </button>
                        </div>
                    `).join("")}
                </div>
                <button class="secondary-button" onclick="searchRestaurants()">
                    Back to Restaurants
                </button>
            </div>
        `;

    } catch (error) {
        container.innerHTML =
            `<p>${escapeHTML(error.message)}</p>`;
    }
}

// ---------------- ADD TO CART ----------------

async function addToCart(dishId) {
    const preferences = getDietDetails();

    try {
        const data = await apiRequest("/cart/add", "POST", {
            user_id: USER_ID,
            dish_id: dishId,
            quantity: 1,
            diet: preferences.diet,
            allergens: preferences.allergens
        });

        alert(data.message || "Item added to cart!");
        await viewCart();

    } catch (error) {
        alert(error.message);
    }
}

// ---------------- VIEW CART ----------------

async function viewCart() {
    const cartContent = document.getElementById("cart-content");

    cartContent.innerHTML = "<p>Loading cart...</p>";

    try {
        const data = await apiRequest(`/cart/${USER_ID}`);

        const items = data.items || data.cart || [];

        if (!items.length) {
            cartContent.innerHTML = "<p>Your cart is empty.</p>";
            return;
        }

        cartContent.innerHTML = `
            ${items.map(item => `
                <div class="cart-item">
                    <div>
                        <strong>${escapeHTML(item.name || item.dish_name || item.dish_id)}</strong>
                        <p>Quantity: ${escapeHTML(item.quantity)}</p>
                        <p>₹${escapeHTML(item.price)}</p>
                    </div>
                    <button class="remove-button"
                        onclick="removeFromCart('${escapeHTML(item.dish_id || item.id)}')">
                        Remove
                    </button>
                </div>
            `).join("")}

            <p class="cart-total">
                Total: ₹${escapeHTML(data.total_price ?? data.total ?? 0)}
            </p>

            <button class="order-button" onclick="previewOrder()">
                Preview Order
            </button>
        `;

    } catch (error) {
        cartContent.innerHTML =
            `<p>${escapeHTML(error.message)}</p>`;
    }
}

// ---------------- REMOVE ITEM ----------------

async function removeFromCart(dishId) {
    try {
        await apiRequest(
            `/cart/${USER_ID}/${encodeURIComponent(dishId)}`,
            "DELETE"
        );

        await viewCart();

    } catch (error) {
        alert(error.message);
    }
}

// ---------------- ORDER PREVIEW ----------------

async function previewOrder() {
    try {
        const data = await apiRequest(`/order/confirm/${USER_ID}`, "POST");

        pendingConfirmationId = data.confirmation_id;

        document.getElementById("cart-content").innerHTML = `
            <h3>Order Summary</h3>
            <p>Subtotal: ₹${escapeHTML(data.subtotal)}</p>
            <p>Delivery Fee: ₹${escapeHTML(data.delivery_fee)}</p>
            <h3>Total: ₹${escapeHTML(data.total)}</h3>
            <p>Please confirm before placing your order.</p>
            <button class="order-button" onclick="placeOrder()">
                Yes, Place My Order
            </button>
        `;

    } catch (error) {
        alert(error.message);
    }
}

// ---------------- PLACE ORDER ----------------

async function placeOrder() {
    if (!pendingConfirmationId) {
        alert("Please preview your order first.");
        return;
    }

    try {
        const data = await apiRequest(
            `/order/place/${USER_ID}?confirmation_id=${encodeURIComponent(pendingConfirmationId)}`,
            "POST"
        );

        pendingConfirmationId = null;

        document.getElementById("cart-content").innerHTML = `
            <h3>🎉 Order Placed!</h3>
            <p>Order ID: ${escapeHTML(data.order_id)}</p>
            <p>${escapeHTML(data.message || "Your order has been placed.")}</p>
            <button onclick="trackOrder('${escapeHTML(data.order_id)}')">
                Track Order
            </button>
        `;

    } catch (error) {
        alert(error.message);
    }
}

// ---------------- TRACK ORDER ----------------

async function trackOrder(orderId) {
    try {
        const data = await apiRequest(
            `/order/track/${encodeURIComponent(orderId)}`
        );

        document.getElementById("cart-content").innerHTML = `
            <h3>Order Tracking</h3>
            <p>Order ID: ${escapeHTML(orderId)}</p>
            <p>Status: ${escapeHTML(data.status || "Status unavailable")}</p>
        `;

    } catch (error) {
        alert(error.message);
    }
}

// ---------------- AI CHAT ----------------

function addChatMessage(message, type) {
    const chat = document.getElementById("chat-messages");

    const element = document.createElement("div");
    element.className = type === "user"
        ? "user-message"
        : "bot-message";

    element.textContent = message;

    chat.appendChild(element);
    chat.scrollTop = chat.scrollHeight;

    return element;
}

async function sendAIMessage() {
    const input = document.getElementById("ai-message");
    const button = document.getElementById("ai-send");

    const message = input.value.trim();

    if (!message) return;

    addChatMessage(message, "user");

    input.value = "";
    button.disabled = true;
    button.textContent = "Thinking...";

    const loading = addChatMessage(
        "Twiggy Genie is thinking...",
        "bot"
    );

    try {
        const response = await fetch(`${API_URL}/ai/chat`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                message: message,
                user_id: USER_ID
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "AI assistant request failed.");
        }

        loading.textContent = data.reply || "I couldn't find an answer.";

    } catch (error) {
        loading.textContent = `Sorry! ${error.message}`;
        console.error("AI chat error:", error);

    } finally {
        button.disabled = false;
        button.textContent = "Send ➤";
        document.getElementById("chat-messages").scrollTop =
            document.getElementById("chat-messages").scrollHeight;
        input.focus();
    }
}

// ---------------- SUGGESTION PROMPTS ----------------

function usePrompt(message) {
    const input = document.getElementById("ai-message");
    input.value = message;
    sendAIMessage();
}

// ---------------- ENTER KEY ----------------

document.getElementById("ai-message").addEventListener(
    "keydown",
    function(event) {
        if (event.key === "Enter") {
            sendAIMessage();
        }
    }
);

// ---------------- INITIAL SCREEN ----------------

container.innerHTML = `
    <p class="empty-message">
        Search for restaurants to explore delicious food.
    </p>
`;

console.log("Twiggy Genie frontend loaded successfully!");
