# Twiggy Genie – System Architecture

## 1. Project Overview

Twiggy Genie is an AI-powered food ordering assistant that allows users to discover restaurants, explore menus, manage carts, and interact with food ordering services using natural language.

The project combines a web frontend, FastAPI backend, Google Gemini AI, and Model Context Protocol (MCP).

## 2. Technology Stack

- **Frontend:** HTML, CSS, JavaScript
- **Backend:** Python, FastAPI
- **AI Model:** Google Gemini 3.5 Flash-Lite
- **AI Tool Integration:** Model Context Protocol (MCP)
- **MCP Framework:** FastMCP
- **HTTP Communication:** REST API and HTTP requests
- **Dataset:** JSON and CSV files
- **Deployment:** Vercel and Render
- **Version Control:** Git and GitHub

## 3. System Architecture

The system consists of three major layers:

### A. Frontend Layer

The frontend provides the user interface for interacting with Twiggy Genie.

Responsibilities:
- Search restaurants by city and cuisine.
- Display restaurant information.
- Explore available menus.
- Add and remove dishes from the cart.
- Preview and track orders.
- Communicate with the AI assistant.

The frontend communicates with the backend using HTTP requests.

### B. Backend Layer

The backend is developed using Python and FastAPI.

Responsibilities:
- Handle restaurant search requests.
- Retrieve restaurant and dish information from datasets.
- Apply dietary filters.
- Manage cart operations.
- Handle order preview, placement, and tracking.
- Provide REST API endpoints.
- Connect the AI assistant with the MCP server.

### C. AI and MCP Layer

Google Gemini acts as the natural-language understanding component.

The MCP server is developed using FastMCP and exposes food ordering operations as tools.

Available MCP tools include:

1. search_restaurants
2. get_menu
3. add_to_cart
4. view_cart
5. preview_order
6. place_order
7. track_order
8. cancel_order

Gemini interprets user requests and selects the appropriate MCP tools. The MCP server executes the requested operations by communicating with the backend APIs.

## 4. Request Flow

1. The user enters a request through the frontend.
2. The frontend sends the request to the FastAPI backend.
3. The AI assistant forwards the natural-language request to Gemini.
4. Gemini determines whether an MCP tool is required.
5. The AI assistant invokes the selected MCP tool.
6. The MCP server communicates with the backend API.
7. The backend processes the request and returns the result.
8. The result is passed back through MCP and Gemini.
9. The frontend displays the response to the user.

## 5. Deployment Architecture

- **Frontend:** Vercel
- **Backend API:** Render
- **MCP Server:** Render
- **Source Code:** GitHub

The frontend, backend, and MCP server are deployed as separate components and communicate over HTTP.

## 6. Design Approach

The project follows a modular architecture where the frontend, backend, and AI integration are maintained separately.

This approach provides:
- Separation of responsibilities.
- Reusable MCP tools.
- Independent deployment of services.
- Easier debugging and maintenance.
- Flexibility to integrate additional AI assistants.

## 7. Future Improvements

- Persistent database integration.
- User authentication and profiles.
- Improved order confirmation and payment integration.
- Better dietary and allergy personalization.
- Enhanced error handling and monitoring.
- Support for additional AI assistants through MCP.

## 8. Conclusion

Twiggy Genie demonstrates how AI and Model Context Protocol can connect natural-language interfaces with real backend services to create an interactive food discovery and ordering experience.