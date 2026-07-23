"""
Shared PostgreSQL connection pool for the application
Uses schemas for isolation:
- public schema: e-commerce tables (users, products, orders)
- langgraph schema: LangGraph checkpoints and store
"""
import os
from psycopg_pool import ConnectionPool
from typing import Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Get connection string from environment variable
POSTGRES_URL = os.getenv("POSTGRES_URL")

# Global connection pool instance
_pool: Optional[ConnectionPool] = None

def get_pool() -> ConnectionPool:
    """Get or create the shared PostgreSQL connection pool"""
    global _pool
    if _pool is None:
        _pool = ConnectionPool(
            conninfo=POSTGRES_URL,
            min_size=1,
            max_size=10,
            open=True,
            kwargs={"autocommit": True, "prepare_threshold": 0}
        )
        # Create langgraph schema if it doesn't exist
        try:
            with _pool.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("CREATE SCHEMA IF NOT EXISTS langgraph")
        except Exception as e:
            print(f"Note: Could not create langgraph schema (may already exist): {e}")
    return _pool

def close_pool():
    """Close the connection pool (call on application shutdown)"""
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None
