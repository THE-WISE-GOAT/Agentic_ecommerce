# Agentic Ecommerce

AI agent powered ecommerce website with natural language shopping assistant.

## Tech Stack

- **Backend**: FastAPI, PostgreSQL, LangChain, LangGraph, LangSmith
- **Frontend**: HTML, Tailwind CSS, vanilla JavaScript
- **LLM**: Ollama (via `langchain-ollama`)

## Prerequisites

- Python >= 3.10
- PostgreSQL (running locally or remotely)
- `uv` or `pip` for dependency management
- Ollama (for the AI chat agent)

## Setup

1. Install backend dependencies:
   ```bash
   cd backend
   uv sync
   ```

2. Start PostgreSQL and set the database URL:
   ```bash
   export POSTGRES_URL="postgresql://user:password@localhost:5432/ecommerce"
   ```

3. Seed the database with sample products:
   ```bash
   cd backend
   python data_seeder.py
   ```

4. Start the backend server:
   ```bash
   cd backend
   python backend.py
   ```
   The API will be available at `http://localhost:8000`.

5. Serve the frontend:
   ```bash
   cd frontend
   python -m http.server 3000
   ```
   Open `http://localhost:3000` in your browser.

## Features

- Product browsing with search and category filtering
- Shopping cart with quantity management
- Checkout and order history
- AI assistant chat for natural language product search and commands
- User authentication (register/login)
- JWT-based session management

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `POSTGRES_URL` | PostgreSQL connection string | Required |
| `LANGCHAIN_API_KEY` | LangSmith API key for tracing | Pre-configured |
| `LANGCHAIN_TRACING_V2` | Enable LangSmith tracing | `true` |
| `LANGCHAIN_PROJECT` | LangSmith project name | `agentic-ecommerce` |

## Database Schema

The application uses the `public` schema for ecommerce tables:
- `users`
- `products`
- `cart`
- `orders`
- `order_items`

LangGraph checkpoints are stored in the `langgraph` schema.
