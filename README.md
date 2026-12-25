# Twiggy Genie 🍔

**An AI-powered food ordering assistant built with Python and FastAPI.**

## About the Project
Twiggy Genie helps users discover restaurants, explore menus, filter dishes based on dietary preferences and allergies, manage carts, and place food orders with confirmation.

## Tech Stack
- Python
- FastAPI
- Uvicorn
- JSON Dataset
- Git & GitHub

## Current Features
- Restaurant listing and search
- Restaurant menu retrieval
- Cuisine and price filtering
- Vegetarian and Jain food filtering
- Allergen filtering
- Add, view and remove cart items
- Order preview
- Order confirmation
- Place, track and cancel orders
- Order status simulation
- Basic user profiles

## Project Structure
- `backend/` – FastAPI application
- `dataset/` – Restaurant, dish and intent datasets
- `frontend/` – Frontend application (in progress)
- `mcp_server/` – MCP server (in progress)
- `evaluations/` – Evaluation scripts (in progress)

## Setup

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```

Open `http://127.0.0.1:8000/docs` to explore the API.

## Development Status
Backend commerce APIs are under development. MCP integration, AI agent, authentication, persistent storage, testing and deployment are pending.

## AI Usage
AI tools are used for coding assistance, debugging and learning. Features are tested during development.
