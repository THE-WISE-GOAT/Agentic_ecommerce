# Agentic Ecommerce

An AI agent-powered ecommerce website with a natural language shopping assistant. Talk to the agent in plain English — it handles product search, cart management, and checkout automatically.

## Tech Stack

- **Backend**: FastAPI, PostgreSQL, LangChain, LangGraph, LangSmith
- **Frontend**: HTML, Tailwind CSS, vanilla JavaScript
- **LLM**: Ollama (via `langchain-ollama`)
- **Theme**: CSS custom properties with dark/light mode support

## Prerequisites

- Python >= 3.10
- PostgreSQL (running locally or remotely)
- `uv` or `pip` for dependency management
- Ollama (for the AI chat agent)
- Docker (optional, for running Postgres via Compose)

## Quick Start

### 1. Start PostgreSQL

Use Docker Compose (maps Postgres to host port `5433` to avoid conflicts with a local Postgres on `5432`):

```bash
make docker-up
```

Or start your own PostgreSQL and ensure it is reachable at the URL you configure in `backend/.env`.

### 2. Install dependencies and initialize the database

```bash
make setup
```

This installs Python deps via `pip install .`, creates tables, and seeds sample products.

### 3. Start the backend and frontend

Open two separate terminals and run:

```bash
make run-backend   # FastAPI at http://localhost:8001
make run-frontend  # Static server at http://localhost:3000
```

Then open [http://localhost:3000](http://localhost:3000) in your browser.

## All Available Commands

| Command | Description |
|---------|-------------|
| `make setup` | Full setup: install deps, create tables, seed data |
| `make install` | Install backend Python dependencies |
| `make run-backend` | Start FastAPI backend on port 8001 |
| `make run-frontend` | Serve frontend on port 3000 |
| `make db-init` | Create database tables only |
| `make db-seed` | Seed database with sample products |
| `make db-reset` | Drop/recreate tables and seed data |
| `make docker-up` | Start PostgreSQL via Docker Compose |
| `make docker-down` | Stop PostgreSQL Docker Compose |
| `make clean` | Remove caches, pyc files, and generated directories |
| `make help` | Show this help message |

## Dark Mode / Light Mode

The frontend supports both dark and light themes. A toggle button is available in the top-right header of the app.

- **Toggle at runtime**: Click the sun/moon icon in the sticky header to switch between themes.
- **Persistence**: Your theme preference is saved to `localStorage` and restored on the next visit.
- **System preference**: If no preference is saved, the app follows your OS-level `prefers-color-scheme` setting.

### How it works

Themes are implemented using CSS custom properties (`@property` + HSL variables). The dark theme overrides the `:root` variables under a `[data-theme="dark"]` attribute on the `<html>` element. No CSS framework or external library is needed for theming.

To manually set the theme:

```javascript
// In the browser console
document.documentElement.setAttribute("data-theme", "dark");   // Force dark
document.documentElement.setAttribute("data-theme", "light");  // Force light
document.documentElement.removeAttribute("data-theme");        // Use system preference
```

## Manual Setup (without Make)

1. Install backend dependencies:
   ```bash
   cd backend
   pip install .
   ```

2. Start PostgreSQL (Docker or local) and set the database URL:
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
   The API will be available at `http://localhost:8001` (or the port configured via `PORT` env).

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
| `LANGCHAIN_API_KEY` | LangSmith API key for tracing | — |
| `LANGCHAIN_TRACING_V2` | Enable LangSmith tracing | `true` |
| `LANGCHAIN_PROJECT` | LangSmith project name | `agentic-ecommerce` |
| `OLLAMA_BASE_URL` | Ollama server URL | `http://localhost:11434` |
| `OLLAMA_MODEL` | Ollama model name | `qwen2.5-coder:3b` |
| `JWT_SECRET_KEY` | Secret for JWT auth | Change in production |
| `PORT` | Backend server port | `8001` |

## Database Schema

The application uses the `public` schema for ecommerce tables:

- `users`
- `products`
- `cart`
- `orders`
- `order_items`

LangGraph checkpoints are stored in the `langgraph` schema.

## Troubleshooting

- **Tables already exist**: `init_database()` skips creation if tables are present. Use `make db-reset` to recreate them.
- **Ollama not running**: Ensure the Ollama service is running and the `qwen2.5-coder:3b` model is pulled (`ollama pull qwen2.5-coder:3b`).
- **Port conflicts**: Change `PORT` in the backend or use a different Docker port mapping.
- **Theme not persisting**: Check that `localStorage` is available and not blocked by browser settings.