.PHONY: help setup install run-backend run-frontend db-init db-seed db-reset clean docker-up docker-down

help:
	@echo "Agentic Ecommerce - Makefile targets"
	@echo ""
	@echo "  setup           Full setup: install deps and initialize DB"
	@echo "  install         Install backend dependencies"
	@echo "  run-backend     Start FastAPI backend server"
	@echo "  run-frontend    Serve frontend on port 3000"
	@echo "  db-init         Create database tables"
	@echo "  db-seed         Seed database with sample products"
	@echo "  db-reset        Drop/recreate tables and seed data"
	@echo "  docker-up       Start PostgreSQL with Docker Compose"
	@echo "  docker-down     Stop PostgreSQL Docker Compose"
	@echo "  clean           Remove caches and generated files"

setup: install db-init db-seed
	@echo ""
	@echo "Setup complete. Run in separate terminals:"
	@echo "  make docker-up    # start postgres (or start your own postgres)"
	@echo "  make run-backend  # start API on :8000"
	@echo "  make run-frontend # start frontend on :3000"

install:
	cd backend && pip install .

run-backend:
	cd backend && PORT=8001 python backend.py

run-frontend:
	cd frontend && python -m http.server 3000

db-init:
	cd backend && python -c "from database import init_database; init_database(); print('Tables created')"

db-seed:
	cd backend && python data_seeder.py

db-reset: db-init db-seed

docker-up:
	docker compose up -d

docker-down:
	docker compose down

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name '*.pyc' -delete 2>/dev/null || true
	find . -type f -name '.DS_Store' -delete 2>/dev/null || true
	rm -rf .venv frontend/node_modules
