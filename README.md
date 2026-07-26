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

## Quick Start

1. **Start PostgreSQL** (either your local instance or Docker):
    ```bash
    make docker-up
    ```
    This maps Postgres to host port `5433` to avoid conflicts with local Postgres on `5432`.
    Or start your own PostgreSQL and ensure it is reachable at the URL you configure in `backend/.env`.

2. **Install dependencies and initialize the database**:
    ```bash
    make setup
    ```
    This installs Python deps via `pip install .`, creates tables, and seeds sample products.

3. **Start the backend and frontend** (in separate terminals):
     ```bash
     make run-backend   # FastAPI at http://localhost:8001
     make run-frontend  # Static server at http://localhost:3000
     ```
     Open `http://localhost:3000` in your browser.

## Manual Setup (without Make)

1. Install backend dependencies:
     ```bash
     cd backend
     pip install .
     ```

2. Start PostgreSQL and set the database URL:
     ```bash
     export POSTGRES_URL="postgresql://user:password@localhost:5433/ecommerce"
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
     The API will be available at `http://localhost:8000` or the port configured via `PORT` env.

5. Serve the frontend:
     ```bash
     cd frontend
     python -m http.server 3000
     ```
     Open `http://localhost:3000` in your browser.

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `POSTGRES_URL` | PostgreSQL connection string | Required |
| `LANGCHAIN_API_KEY` | LangSmith API key for tracing | Optional |
| `LANGCHAIN_TRACING_V2` | Enable LangSmith tracing | `true` |
| `LANGCHAIN_PROJECT` | LangSmith project name | `agentic-ecommerce` |
| `OLLAMA_BASE_URL` | Ollama server URL | `http://localhost:11434` |
| `OLLAMA_MODEL` | Ollama model name | `qwen2.5-coder:3b` |
| `JWT_SECRET_KEY` | Secret for JWT auth | Change in production |
| `OLLAMA_MODEL` | Ollama model name | `qwen2.5-coder:3b` |

## Database Schema

The application uses the `public` schema for ecommerce tables:
- `users`
- `products`
- `cart`
- `orders`
- `order_items`

LangGraph checkpoints are stored in the `langgraph` schema.

## Troubleshooting

- If tables already exist, `init_database()` skips creation.
- If you change models, recreate tables via `make db-reset` or Alembic.
- Ensure Ollama is running and `qwen2.5-coder:3b` is available for the AI chat.
