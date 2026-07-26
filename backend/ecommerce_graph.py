"""
LangGraph workflow for processing natural language ecommerce commands using reactive tool calling
"""
from typing import Annotated, TypedDict, Optional, Dict, List
import threading
from contextvars import ContextVar
from langgraph.graph.message import add_messages
from langchain_ollama import ChatOllama
from langchain_core.tools import tool
from langgraph.prebuilt import ToolNode
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg_pool import ConnectionPool
from datetime import datetime
import os

# Load environment variables from .env file if available
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # dotenv not installed, continue without it
    pass

# Configure LangSmith tracing only if a real key is provided
langsmith_key = os.getenv("LANGCHAIN_API_KEY")
if langsmith_key:
    os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
    os.environ["LANGCHAIN_API_KEY"] = langsmith_key
else:
    os.environ.setdefault("LANGCHAIN_TRACING_V2", "false")
if "LANGCHAIN_PROJECT" not in os.environ:
    os.environ.setdefault("LANGCHAIN_PROJECT", "agentic-ecommerce")
from database import (
    get_all_products, get_product_by_id, search_products,
    get_cart_items_for_user, add_to_cart_for_user, remove_from_cart,
    update_cart_item_quantity, clear_cart_for_user, get_cart_total_for_user, get_cart_count_for_user,
    create_order
)

# Context variable for current user_id (works across async boundaries)
_user_id_context: ContextVar[Optional[str]] = ContextVar('user_id', default=None)

# Global dictionary to store thread_id -> user_id mapping (backup)
_thread_user_map: Dict[str, str] = {}
_thread_user_lock = threading.Lock()

def get_current_user_id() -> Optional[str]:
    """Get current user_id from context variable or global map"""
    # Try context variable first (works across async)
    try:
        ctx_user_id = _user_id_context.get()
        if ctx_user_id:
            return ctx_user_id
    except:
        pass
    
    # Fallback: if there's only one active thread, use it
    with _thread_user_lock:
        if len(_thread_user_map) == 1:
            return list(_thread_user_map.values())[0]
        return None

def set_current_user_id(user_id: Optional[str], thread_id: Optional[str] = None):
    """Set current user_id in context variable and global map"""
    # Set in context variable (works across async boundaries)
    try:
        _user_id_context.set(user_id)
    except:
        pass
    
    # Also store in global map keyed by thread_id (backup)
    if thread_id:
        with _thread_user_lock:
            if user_id is None:
                _thread_user_map.pop(thread_id, None)
            else:
                _thread_user_map[thread_id] = user_id

# Define the state
class EcommerceAgentState(TypedDict):
    messages: Annotated[list, add_messages]

# Global status queue for streaming updates from tools
import queue
_status_queue = None

def set_status_queue(q):
    """Set the global status queue for tool status updates"""
    global _status_queue
    _status_queue = q

def _send_status(message: str):
    """Send a status update if queue is available"""
    global _status_queue
    if _status_queue is not None:
        try:
            _status_queue.put_nowait({
                "type": "status",
                "message": message
            })
        except:
            pass  # Queue full or not available, ignore

# Tool functions for ecommerce operations
@tool
def find_products_tool(query: str) -> dict:
    """Search for products by name, description, or category. Use this to help users find products they're looking for."""
    _send_status(f"Accessing database to search for products matching: '{query}'")
    products = search_products(query)
    _send_status(f"Database query completed. Found {len(products)} product(s)")
    if not products:
        return {
            "success": True,
            "message": f"No products found matching '{query}'",
            "products": []
        }
    
    product_list = []
    for p in products:
        product_list.append({
            "id": p["id"],
            "name": p["name"],
            "price": p["price"],
            "stock": p["stock"],
            "category": p["category"],
            "description": p["description"][:100] + "..." if len(p.get("description", "")) > 100 else p.get("description", "")
        })
    
    return {
        "success": True,
        "message": f"Found {len(products)} product(s) matching '{query}'",
        "products": product_list
    }

@tool
def list_all_products_tool() -> dict:
    """Get a list of all available products in the store."""
    _send_status("Accessing database to retrieve all products...")
    products = get_all_products()
    _send_status(f"Database query completed. Retrieved {len(products)} product(s)")
    product_list = []
    for p in products:
        product_list.append({
            "id": p["id"],
            "name": p["name"],
            "price": p["price"],
            "stock": p["stock"],
            "category": p["category"]
        })
    
    return {
        "success": True,
        "message": f"Found {len(products)} product(s) in store",
        "products": product_list
    }

@tool
def get_product_details_tool(product_id: int) -> dict:
    """Get detailed information about a specific product by its ID."""
    _send_status(f"Accessing database to fetch product details (ID: {product_id})...")
    product = get_product_by_id(product_id)
    _send_status("Database query completed" if product else "Product not found in database")
    if not product:
        return {
            "success": False,
            "message": f"Product with ID {product_id} not found"
        }
    
    return {
        "success": True,
        "message": f"Product details for {product['name']}",
        "product": {
            "id": product["id"],
            "name": product["name"],
            "description": product["description"],
            "price": product["price"],
            "stock": product["stock"],
            "category": product["category"]
        }
    }

@tool
def add_to_cart_tool(product_id: int, quantity: int = 1) -> dict:
    """Add a product to the shopping cart. Provide the product ID and optional quantity (default is 1)."""
    user_id = get_current_user_id()
    if not user_id:
        # Debug: log available thread_ids
        with _thread_user_lock:
            available_threads = list(_thread_user_map.keys())
        print(f"DEBUG: add_to_cart_tool - user_id is None. Available threads: {available_threads}")
        return {
            "success": False,
            "message": f"User not authenticated. Available threads: {available_threads}"
        }
    print(f"DEBUG: add_to_cart_tool - Using user_id: {user_id}")
    
    _send_status(f"Accessing database to add product to cart (ID: {product_id}, Qty: {quantity})...")
    product = get_product_by_id(product_id)
    if not product:
        return {
            "success": False,
            "message": f"Product with ID {product_id} not found"
        }
    
    if product["stock"] < quantity:
        return {
            "success": False,
            "message": f"Not enough stock. Only {product['stock']} available for {product['name']}"
        }
    
    success = add_to_cart_for_user(user_id, product_id, quantity)
    _send_status("Database update completed. Product added to cart" if success else "Failed to add product to cart")
    if success:
        return {
            "success": True,
            "message": f"Added {quantity} x {product['name']} to cart",
            "product_id": product_id,
            "quantity": quantity,
            "status": "UPDATED_CART"
        }
    else:
        return {
            "success": False,
            "message": f"Failed to add {product['name']} to cart"
        }

@tool
def remove_from_cart_tool(cart_item_id: int = None, product_id: int = None) -> dict:
    """Remove an item from the cart. You can specify either cart_item_id or product_id. If product_id is provided, all instances of that product will be removed from cart."""
    user_id = get_current_user_id()
    if not user_id:
        return {
            "success": False,
            "message": "User not authenticated"
        }
    
    _send_status("Accessing database to remove item from cart...")
    if cart_item_id:
        cart_items = get_cart_items_for_user(user_id)
        item = next((i for i in cart_items if i['id'] == cart_item_id), None)
        if not item:
            return {
                "success": False,
                "message": f"Cart item with ID {cart_item_id} not found"
            }
        
        success = remove_from_cart(cart_item_id, user_id)
        if success:
            return {
                "success": True,
                "message": f"Removed {item['name']} from cart",
                "status": "UPDATED_CART"
            }
        else:
            return {
                "success": False,
                "message": f"Failed to remove item from cart"
            }
    
    elif product_id:
        product = get_product_by_id(product_id)
        if not product:
            return {
                "success": False,
                "message": f"Product with ID {product_id} not found"
            }
        
        # Remove all instances of this product from user's cart
        cart_items = get_cart_items_for_user(user_id)
        removed = False
        for item in cart_items:
            if item['product_id'] == product_id:
                remove_from_cart(item['id'], user_id)
                removed = True
        
        if removed:
            return {
                "success": True,
                "message": f"Removed {product['name']} from cart",
                "status": "UPDATED_CART"
            }
        else:
            return {
                "success": False,
                "message": f"{product['name']} not found in cart"
            }
    else:
        return {
            "success": False,
            "message": "Please provide either cart_item_id or product_id"
        }

@tool
def view_cart_tool() -> dict:
    """View all items currently in the shopping cart with details."""
    user_id = get_current_user_id()
    if not user_id:
        return {
            "success": False,
            "message": "User not authenticated"
        }
    
    _send_status("Accessing database to retrieve cart items...")
    items = get_cart_items_for_user(user_id)
    _send_status(f"Database query completed. Found {len(items)} item(s) in cart")
    if not items:
        return {
            "success": True,
            "message": "Your cart is empty",
            "cart_items": [],
            "total": 0.0,
            "item_count": 0
        }
    
    cart_list = []
    for item in items:
        cart_list.append({
            "cart_item_id": item["id"],
            "product_id": item["product_id"],
            "name": item["name"],
            "price": item["price"],
            "quantity": item["quantity"],
            "subtotal": item["subtotal"]
        })
    
    total = get_cart_total_for_user(user_id)
    count = get_cart_count_for_user(user_id)
    
    return {
        "success": True,
        "message": f"Cart contains {count} item(s) with total value ${total:.2f}",
        "cart_items": cart_list,
        "total": total,
        "item_count": count
    }

@tool
def update_cart_quantity_tool(cart_item_id: int, quantity: int) -> dict:
    """Update the quantity of an item in the cart. Set quantity to 0 to remove the item."""
    user_id = get_current_user_id()
    if not user_id:
        return {
            "success": False,
            "message": "User not authenticated"
        }
    
    _send_status(f"Accessing database to update cart quantity (Item ID: {cart_item_id}, Qty: {quantity})...")
    cart_items = get_cart_items_for_user(user_id)
    item = next((i for i in cart_items if i['id'] == cart_item_id), None)
    if not item:
        return {
            "success": False,
            "message": f"Cart item with ID {cart_item_id} not found"
        }
    
    if quantity <= 0:
        success = remove_from_cart(cart_item_id, user_id)
        if success:
            return {
                "success": True,
                "message": f"Removed {item['name']} from cart",
                "status": "UPDATED_CART"
            }
    else:
        # Check stock availability
        product = get_product_by_id(item['product_id'])
        if product and product['stock'] < quantity:
            return {
                "success": False,
                "message": f"Not enough stock. Only {product['stock']} available for {item['name']}"
            }
        
        success = update_cart_item_quantity(cart_item_id, quantity, user_id)
        _send_status("Database update completed. Cart quantity updated" if success else "Failed to update cart quantity")
        if success:
            return {
                "success": True,
                "message": f"Updated {item['name']} quantity to {quantity}",
                "status": "UPDATED_CART"
            }
    
    return {
        "success": False,
        "message": f"Failed to update cart item"
    }

@tool
def clear_cart_tool() -> dict:
    """Remove all items from the shopping cart."""
    user_id = get_current_user_id()
    if not user_id:
        return {
            "success": False,
            "message": "User not authenticated"
        }
    
    _send_status("Accessing database to clear cart...")
    success = clear_cart_for_user(user_id)
    _send_status("Database update completed. Cart cleared" if success else "Failed to clear cart")
    if success:
        return {
            "success": True,
            "message": "Cart cleared successfully",
            "status": "UPDATED_CART"
        }
    else:
        return {
            "success": False,
            "message": "Failed to clear cart"
        }

@tool
def get_cart_summary_tool() -> dict:
    """Get a quick summary of the cart including total items and total price."""
    user_id = get_current_user_id()
    if not user_id:
        return {
            "success": False,
            "message": "User not authenticated"
        }
    
    _send_status("Accessing database to calculate cart summary...")
    total = get_cart_total_for_user(user_id)
    count = get_cart_count_for_user(user_id)
    _send_status("Database query completed. Cart summary calculated")
    
    return {
        "success": True,
        "message": f"Cart summary: {count} item(s), Total: ${total:.2f}",
        "item_count": count,
        "total": total
    }

@tool
def checkout_tool() -> dict:
    """Checkout and place order from the current cart. This will checkout the items and create an order. If cart is empty, returns an error message."""
    user_id = get_current_user_id()
    if not user_id:
        return {
            "success": False,
            "message": "User not authenticated"
        }
    
    _send_status("Checking cart contents...")
    cart_items = get_cart_items_for_user(user_id)
    
    if not cart_items or len(cart_items) == 0:
        _send_status("Cart is empty")
        return {
            "success": False,
            "message": "Cart is empty. Please add items to your cart before checkout.",
            "cart_empty": True
        }
    
    _send_status(f"Cart has {len(cart_items)} item(s). Starting checkout process...")
    
    # Verify stock availability before checkout
    _send_status("Verifying stock availability for all items...")
    for item in cart_items:
        product = get_product_by_id(item['product_id'])
        if not product:
            return {
                "success": False,
                "message": f"Product with ID {item['product_id']} not found"
            }
        if product['stock'] < item['quantity']:
            return {
                "success": False,
                "message": f"Not enough stock for {product['name']}. Only {product['stock']} available, but {item['quantity']} requested."
            }
    
    _send_status("Stock verified. Creating order...")
    order_id = create_order(user_id, cart_items)
    
    if not order_id:
        _send_status("Checkout failed - could not create order")
        return {
            "success": False,
            "message": "Failed to create order. Please try again."
        }
    
    total = sum(item['subtotal'] for item in cart_items)
    _send_status(f"Order #{order_id} placed successfully. Updating inventory and clearing cart...")
    _send_status(f"Checkout complete! Order #{order_id} has been placed.")
    
    return {
        "success": True,
        "message": f"Checkout and order placement successful! Order #{order_id} has been placed. Total: ${total:.2f}. Your cart has been cleared and inventory has been updated.",
        "order_id": order_id,
        "total": total,
        "items_count": len(cart_items),
        "order_placed": True
    }

# Initialize tools
tools = [
    find_products_tool,
    list_all_products_tool,
    get_product_details_tool,
    add_to_cart_tool,
    remove_from_cart_tool,
    view_cart_tool,
    update_cart_quantity_tool,
    clear_cart_tool,
    get_cart_summary_tool,
    checkout_tool
]

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:3b")
llm = ChatOllama(model=OLLAMA_MODEL)
llm_with_tools = llm.bind_tools(tools)

tool_node = ToolNode(tools)


def _extract_tool_call_from_text(content: str):
    """Extract a tool call from LLM text output when native tool_calls are not emitted."""
    if not content:
        return None

    import json
    import re

    cleaned = re.sub(r"```(?:json)?\s*", "", content)
    cleaned = cleaned.strip()

    def _try_parse_tool(text: str):
        try:
            data = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            return None
        if isinstance(data, dict) and "name" in data and "arguments" in data:
            return {
                "name": data["name"],
                "args": data.get("arguments") or {},
                "id": f"call_{abs(hash(content)):08x}",
                "type": "tool_call",
            }
        return None

    parsed = _try_parse_tool(cleaned)
    if parsed:
        return parsed

    match = re.search(r"\{[^{}]*\"name\"[^{}]*\}", content, re.DOTALL)
    if match:
        return _try_parse_tool(match.group(0))

    return None


# Agent node - calls LLM which can decide to use tools
def call_agent(state: EcommerceAgentState) -> EcommerceAgentState:
    """Agent node that processes user command and decides to call tools"""
    messages = state["messages"]
    
    # Get current products and cart for context
    # Note: These DB calls happen synchronously, so we can't stream status here
    # Status will be shown when tools are called
    user_id = get_current_user_id()
    products = get_all_products()
    cart_items = get_cart_items_for_user(user_id) if user_id else []
    
    products_context = "\n".join([f"ID {p['id']}: {p['name']} - ${p['price']:.2f} ({p['stock']} in stock)" 
                                  for p in products[:10]])  # Show first 10 products
    
    cart_context = ""
    if cart_items:
        cart_context = "\n".join([f"Cart Item ID {item['id']}: {item['quantity']}x {item['name']} - ${item['subtotal']:.2f}"
                                  for item in cart_items])
    
    # Add system context if this is the first message
    from langchain_core.messages import SystemMessage
    if len(messages) == 1:
        system_msg = f"""You are a helpful ecommerce shopping assistant. You help users find products, add items to cart, remove items, and manage their shopping cart.

Available Products (sample):
{products_context}

Current Cart:
{cart_context if cart_context else "Cart is empty"}

IMPORTANT: When users ask about products or want to perform shopping actions, ALWAYS use the appropriate tool. Do not output JSON tool calls as text - use the actual tool calling mechanism. If a user asks to add an item, call add_to_cart_tool. If they ask to search for products, call find_products_tool. If they ask about their cart, call view_cart_tool. Always respond using tools when applicable."""
        messages = [SystemMessage(content=system_msg)] + messages
    
    response = llm_with_tools.invoke(messages)
    if not getattr(response, "tool_calls", None):
        extracted = _extract_tool_call_from_text(getattr(response, "content", "") or "")
        if extracted:
            from langchain_core.messages import AIMessage
            response = AIMessage(
                content=response.content,
                tool_calls=[extracted],
            )
    return {"messages": [response]}

# Conditional edge function - check if agent wants to call tools
def should_continue(state: EcommerceAgentState) -> str:
    """Check if the agent wants to call tools or is done"""
    last_message = state["messages"][-1]
    
    # If the last message has tool calls, route to tools
    if hasattr(last_message, 'tool_calls') and last_message.tool_calls:
        return "tools"
    
    # Otherwise, we're done
    return "__end__"

# Wrapper class to ensure PostgresSaver uses langgraph schema
class LangGraphSchemaSaver(PostgresSaver):
    """Wrapper to ensure PostgresSaver uses langgraph schema by modifying SQL"""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Modify MIGRATIONS to use langgraph schema
        original_migrations = list(self.MIGRATIONS)
        self.MIGRATIONS = []
        import re
        for migration in original_migrations:
            # Replace table names with schema-qualified names
            # First check if already qualified to avoid double-replacement
            if 'langgraph.checkpoint' in migration:
                # Already has schema qualification, use as-is
                self.MIGRATIONS.append(migration)
                continue
            
            modified = migration
            
            # Replace CREATE TABLE statements
            modified = re.sub(
                r'CREATE TABLE IF NOT EXISTS\s+(checkpoint\w+)',
                r'CREATE TABLE IF NOT EXISTS langgraph.\1',
                modified,
                flags=re.IGNORECASE
            )
            
            # Replace CREATE INDEX statements - handle table name in ON clause separately
            # First replace the ON clause table name
            modified = re.sub(
                r'ON\s+(checkpoint\w+)(\s|\(|$)',
                r'ON langgraph.\1\2',
                modified,
                flags=re.IGNORECASE
            )
            
            # Replace ALTER TABLE statements
            modified = re.sub(
                r'ALTER TABLE\s+(checkpoint\w+)',
                r'ALTER TABLE langgraph.\1',
                modified,
                flags=re.IGNORECASE
            )
            
            # Replace FROM clauses
            modified = re.sub(
                r'\bFROM\s+(checkpoint\w+)\b',
                r'FROM langgraph.\1',
                modified,
                flags=re.IGNORECASE
            )
            
            # Replace INTO clauses
            modified = re.sub(
                r'\bINTO\s+(checkpoint\w+)\b',
                r'INTO langgraph.\1',
                modified,
                flags=re.IGNORECASE
            )
            
            # Replace JOIN clauses
            modified = re.sub(
                r'\bJOIN\s+(checkpoint\w+)\b',
                r'JOIN langgraph.\1',
                modified,
                flags=re.IGNORECASE
            )
            
            # Check if we've already qualified tables - if so, skip remaining replacements
            if 'langgraph.checkpoint' in modified:
                self.MIGRATIONS.append(modified)
                continue
            
            # Replace table.column references (checkpoints.column -> langgraph.checkpoints.column)
            # Use a function to check if already qualified
            def replace_table_dot(match):
                start = match.start()
                before = modified[max(0, start-20):start]
                if 'langgraph.' in before:
                    return match.group(0)  # Already qualified
                return f'langgraph.{match.group(1)}.'
            
            modified = re.sub(
                r'\b(checkpoints|checkpoint_blobs|checkpoint_writes|checkpoint_migrations)\.',
                replace_table_dot,
                modified
            )
            
            # Check again before final replacement to avoid double-qualification
            if 'langgraph.checkpoint' in modified:
                self.MIGRATIONS.append(modified)
                continue
            
            # Replace standalone table names in other contexts (INSERT, SELECT, etc.)
            # Use a function to check if already qualified
            def replace_standalone_table(match):
                start = match.start()
                before = modified[max(0, start-30):start]
                # Check if "langgraph." appears in the context before this match
                if 'langgraph.' in before:
                    return match.group(0)  # Already qualified
                return f'langgraph.{match.group(1)}'
            
            modified = re.sub(
                r'\b(checkpoint_migrations|checkpoints|checkpoint_blobs|checkpoint_writes)\b(?!\.)',
                replace_standalone_table,
                modified
            )
            
            self.MIGRATIONS.append(modified)
        
        # Also modify SQL query strings - use regex for more robust replacement
        import re
        # Replace table names in FROM clauses (case-insensitive)
        self.SELECT_SQL = re.sub(r'\bfrom\s+checkpoints\b', 'from langgraph.checkpoints', self.SELECT_SQL, flags=re.IGNORECASE)
        # Replace table aliases and references - need to be careful with order
        # First replace full table names with aliases
        self.SELECT_SQL = re.sub(r'\binner\s+join\s+checkpoint_blobs\s+bl\b', 'inner join langgraph.checkpoint_blobs bl', self.SELECT_SQL, flags=re.IGNORECASE)
        self.SELECT_SQL = re.sub(r'\bfrom\s+checkpoint_writes\s+cw\b', 'from langgraph.checkpoint_writes cw', self.SELECT_SQL, flags=re.IGNORECASE)
        # Then replace standalone table references
        self.SELECT_SQL = re.sub(r'\bcheckpoint_blobs\b(?!\s+bl)', 'langgraph.checkpoint_blobs', self.SELECT_SQL)
        self.SELECT_SQL = re.sub(r'\bcheckpoint_writes\b(?!\s+cw)', 'langgraph.checkpoint_writes', self.SELECT_SQL)
        # Replace schema-qualified table references (checkpoints.column -> langgraph.checkpoints.column)
        self.SELECT_SQL = re.sub(r'\bcheckpoints\.', 'langgraph.checkpoints.', self.SELECT_SQL)
        
        self.SELECT_PENDING_SENDS_SQL = re.sub(r'\bfrom\s+checkpoint_writes\b', 'from langgraph.checkpoint_writes', self.SELECT_PENDING_SENDS_SQL, flags=re.IGNORECASE)
        self.UPSERT_CHECKPOINT_BLOBS_SQL = re.sub(r'\bINSERT\s+INTO\s+checkpoint_blobs\b', 'INSERT INTO langgraph.checkpoint_blobs', self.UPSERT_CHECKPOINT_BLOBS_SQL, flags=re.IGNORECASE)
        self.UPSERT_CHECKPOINTS_SQL = re.sub(r'\bINSERT\s+INTO\s+checkpoints\b', 'INSERT INTO langgraph.checkpoints', self.UPSERT_CHECKPOINTS_SQL, flags=re.IGNORECASE)
        self.UPSERT_CHECKPOINT_WRITES_SQL = re.sub(r'\bINSERT\s+INTO\s+checkpoint_writes\b', 'INSERT INTO langgraph.checkpoint_writes', self.UPSERT_CHECKPOINT_WRITES_SQL, flags=re.IGNORECASE)
        self.INSERT_CHECKPOINT_WRITES_SQL = re.sub(r'\bINSERT\s+INTO\s+checkpoint_writes\b', 'INSERT INTO langgraph.checkpoint_writes', self.INSERT_CHECKPOINT_WRITES_SQL, flags=re.IGNORECASE)
    
    def delete_thread(self, thread_id: str) -> None:
        """Override delete_thread to use schema-qualified table names"""
        with self._cursor(pipeline=True) as cur:
            cur.execute(
                "DELETE FROM langgraph.checkpoints WHERE thread_id = %s",
                (str(thread_id),),
            )
            cur.execute(
                "DELETE FROM langgraph.checkpoint_blobs WHERE thread_id = %s",
                (str(thread_id),),
            )
            cur.execute(
                "DELETE FROM langgraph.checkpoint_writes WHERE thread_id = %s",
                (str(thread_id),),
            )
    
    def setup(self) -> None:
        """Override setup to ensure tables are created in langgraph schema"""
        import traceback
        try:
            with self._cursor() as cur:
                # Create the migrations table first (first migration)
                print(f"Executing first migration: {self.MIGRATIONS[0][:100]}...")
                cur.execute(self.MIGRATIONS[0])
                print("✓ First migration executed successfully")
                
                # Try to get the current version - handle case where table is empty
                try:
                    results = cur.execute(
                        "SELECT v FROM langgraph.checkpoint_migrations ORDER BY v DESC LIMIT 1"
                    )
                    row = results.fetchone()
                    if row is None:
                        version = -1
                        print("No existing migrations found, starting from version -1")
                    else:
                        version = row["v"]
                        print(f"Found existing migration version: {version}")
                except Exception as e:
                    # If query fails (table might not exist yet), start from version -1
                    print(f"Could not query migrations table (may be empty): {e}")
                    version = -1
                
                # Run remaining migrations
                print(f"Running migrations from version {version + 1} to {len(self.MIGRATIONS) - 1}")
                for v, migration in zip(
                    range(version + 1, len(self.MIGRATIONS)),
                    self.MIGRATIONS[version + 1 :],
                    strict=False,
                ):
                    try:
                        print(f"Running migration {v}...")
                        cur.execute(migration)
                        cur.execute("INSERT INTO langgraph.checkpoint_migrations (v) VALUES (%s)", (v,))
                        print(f"✓ Migration {v} completed")
                    except Exception as e:
                        # Log migration errors but continue
                        error_msg = str(e).lower()
                        if "already exists" in error_msg or "duplicate" in error_msg:
                            print(f"Note: Migration {v} skipped (already applied): {e}")
                        else:
                            print(f"⚠ Warning: Migration {v} failed: {e}")
                            # For non-critical errors, continue
                            if "concurrent" not in error_msg:  # CONCURRENT index creation can fail if table is locked
                                raise
        except Exception as e:
            print(f"❌ Setup failed with error: {e}")
            print(f"Traceback: {traceback.format_exc()}")
            raise

# Build the graph
def create_ecommerce_graph():
    """Create and compile the ecommerce command processing graph"""
    workflow = StateGraph(EcommerceAgentState)
    
    # Add nodes
    workflow.add_node("agent", call_agent)
    workflow.add_node("tools", tool_node)
    
    # Set entry point
    workflow.add_edge(START, "agent")
    
    # Conditional edge: check if agent wants to call tools
    workflow.add_conditional_edges(
        "agent",
        should_continue,
        {
            "tools": "tools",
            "__end__": END
        }
    )
    
    # After tools execute, loop back to agent to process results
    workflow.add_edge("tools", "agent")
    
    # Add memory - PostgreSQL checkpoint saver using shared connection pool
    # Use langgraph schema for isolation
    from db_pool import get_pool
    
    pool = get_pool()
    # Ensure langgraph schema exists before creating PostgresSaver
    try:
        with pool.connection() as setup_conn:
            with setup_conn.cursor() as cur:
                # Ensure langgraph schema exists
                cur.execute("CREATE SCHEMA IF NOT EXISTS langgraph")
    except Exception as e:
        print(f"Note: Could not create langgraph schema (may already exist): {e}")
    
    # PostgresSaver accepts a ConnectionPool directly as the first argument (conn)
    # Since PostgresSaver doesn't have a direct schema parameter, we use LangGraphSchemaSaver
    # which modifies SQL to use schema-qualified table names (langgraph.checkpoints, etc.)
    memory = LangGraphSchemaSaver(pool)
    
    # Setup tables if they don't exist (only needed on first run)
    # Tables will be created in langgraph schema
    try:
        print("Setting up PostgresSaver tables in langgraph schema...")
        memory.setup()
        print("✓ PostgresSaver setup completed - tables created in langgraph schema")
    except Exception as e:
        # If setup fails, try to create tables manually as fallback
        import traceback
        error_msg = str(e).lower()
        print(f"⚠ PostgresSaver setup encountered an issue: {e}")
        print("Attempting to create tables manually as fallback...")
        
        # Check if tables exist first
        try:
            with pool.connection() as check_conn:
                with check_conn.cursor() as cur:
                    cur.execute("""
                        SELECT table_name 
                        FROM information_schema.tables 
                        WHERE table_schema = 'langgraph' 
                        AND table_name LIKE 'checkpoint%'
                        ORDER BY table_name
                    """)
                    existing_tables = [row[0] for row in cur.fetchall()]
                    
                    if "checkpoints" in existing_tables:
                        print(f"✓ Checkpoint tables already exist: {', '.join(existing_tables)}")
                    else:
                        print("⚠ Tables don't exist, creating them manually...")
                        # Manually create the essential tables
                        try:
                            # Create checkpoint_migrations table
                            cur.execute("""
                                CREATE TABLE IF NOT EXISTS langgraph.checkpoint_migrations (
                                    v INTEGER PRIMARY KEY
                                )
                            """)
                            
                            # Create checkpoints table
                            cur.execute("""
                                CREATE TABLE IF NOT EXISTS langgraph.checkpoints (
                                    thread_id TEXT NOT NULL,
                                    checkpoint_ns TEXT NOT NULL DEFAULT '',
                                    checkpoint_id TEXT NOT NULL,
                                    parent_checkpoint_id TEXT,
                                    type TEXT,
                                    checkpoint JSONB NOT NULL,
                                    metadata JSONB NOT NULL DEFAULT '{}',
                                    PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id)
                                )
                            """)
                            
                            # Create checkpoint_blobs table
                            cur.execute("""
                                CREATE TABLE IF NOT EXISTS langgraph.checkpoint_blobs (
                                    thread_id TEXT NOT NULL,
                                    checkpoint_ns TEXT NOT NULL DEFAULT '',
                                    channel TEXT NOT NULL,
                                    version TEXT NOT NULL,
                                    type TEXT NOT NULL,
                                    blob BYTEA,
                                    PRIMARY KEY (thread_id, checkpoint_ns, channel, version)
                                )
                            """)
                            
                            # Create checkpoint_writes table
                            cur.execute("""
                                CREATE TABLE IF NOT EXISTS langgraph.checkpoint_writes (
                                    thread_id TEXT NOT NULL,
                                    checkpoint_ns TEXT NOT NULL DEFAULT '',
                                    checkpoint_id TEXT NOT NULL,
                                    task_id TEXT NOT NULL,
                                    task_path TEXT NOT NULL DEFAULT '',
                                    idx INTEGER NOT NULL,
                                    channel TEXT NOT NULL,
                                    type TEXT,
                                    blob BYTEA NOT NULL,
                                    PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id, task_id, idx)
                                )
                            """)
                            
                            # Create indexes
                            try:
                                cur.execute("""
                                    CREATE INDEX IF NOT EXISTS checkpoints_thread_id_idx 
                                    ON langgraph.checkpoints(thread_id)
                                """)
                            except:
                                pass  # Index might already exist or creation might fail
                            
                            try:
                                cur.execute("""
                                    CREATE INDEX IF NOT EXISTS checkpoint_blobs_thread_id_idx 
                                    ON langgraph.checkpoint_blobs(thread_id)
                                """)
                            except:
                                pass
                            
                            try:
                                cur.execute("""
                                    CREATE INDEX IF NOT EXISTS checkpoint_writes_thread_id_idx 
                                    ON langgraph.checkpoint_writes(thread_id)
                                """)
                            except:
                                pass
                            
                            # Initialize migrations table
                            cur.execute("""
                                INSERT INTO langgraph.checkpoint_migrations (v) 
                                SELECT 0 WHERE NOT EXISTS (SELECT 1 FROM langgraph.checkpoint_migrations WHERE v = 0)
                            """)
                            
                            print("✓ Manually created checkpoint tables in langgraph schema")
                        except Exception as create_error:
                            print(f"❌ Failed to create tables manually: {create_error}")
                            raise RuntimeError(f"Could not create checkpoint tables: {create_error}")
        except Exception as check_error:
            print(f"❌ Could not verify/create tables: {check_error}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            # Don't fail completely - let it try to work with existing tables
            print("⚠ Continuing despite table creation issues. Tables may need to be created manually.")
    
    # Compile the graph
    app = workflow.compile(checkpointer=memory)
    
    return app

# Global graph instance
_ecommerce_graph = None

def get_ecommerce_graph():
    """Get or create the ecommerce graph instance"""
    global _ecommerce_graph
    if _ecommerce_graph is None:
        _ecommerce_graph = create_ecommerce_graph()
    return _ecommerce_graph

def _ollama_base_url() -> str:
    return os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

def is_ollama_connection_error(error: Exception) -> bool:
    """Detect whether an exception is likely due to Ollama being unreachable."""
    error_msg = str(error).lower()
    return (
        "ollama" in error_msg
        or "connection refused" in error_msg
        or "errno 61" in error_msg
        or "connecterror" in error_msg
    )

def ollama_unavailable_result(thread_id: Optional[str] = None) -> dict:
    return {
        "success": False,
        "message": "AI assistant is currently unavailable. Make sure Ollama is running (default: http://localhost:11434).",
        "error": "ollama_unavailable",
        "ollama_url": _ollama_base_url(),
    }

def process_command_with_graph(command: str, thread_id: Optional[str] = None) -> dict:
    """
    Process a natural language command using LangGraph
    
    Args:
        command: The user's command
        thread_id: Optional thread ID. If None, uses current date (YYYY-MM-DD) as thread_id
    """
    import traceback
    from langchain_core.messages import ToolMessage, HumanMessage
    
    try:
        graph = get_ecommerce_graph()
        if graph is None:
            return ollama_unavailable_result(thread_id)
    except Exception as e:
        error_msg = str(e) if str(e) else repr(e)
        print(f"Error getting graph: {error_msg}")
        print(f"Traceback: {traceback.format_exc()}")
        if is_ollama_connection_error(e):
            return ollama_unavailable_result(thread_id)
        return {
            "success": False,
            "message": f"Error initializing graph: {error_msg}",
            "error": error_msg
        }
    
    # Use date-based thread_id if not provided (one thread per day)
    if thread_id is None:
        thread_id = datetime.now().strftime("%Y-%m-%d")
    
    # Create initial state with user message as HumanMessage object
    try:
        initial_state = {
            "messages": [HumanMessage(content=command)]
        }
    except Exception as e:
        error_msg = str(e) if str(e) else repr(e)
        print(f"Error creating initial state: {error_msg}")
        return {
            "success": False,
            "message": f"Error creating message: {error_msg}",
            "error": error_msg
        }
    
    # Configuration with thread_id for memory (date-based)
    config = {"configurable": {"thread_id": thread_id}}
    
    # Set user_id in both context variable and global map for tools to access
    # thread_id IS the user_id (set in backend)
    print(f"DEBUG: Setting user_id to thread_id: {thread_id}")
    set_current_user_id(thread_id, thread_id)
    
    # Verify it was set
    verify_user_id = get_current_user_id()
    print(f"DEBUG: Verified user_id after setting: {verify_user_id}")
    
    try:
        # Run the graph
        final_state = graph.invoke(initial_state, config)
    except Exception as e:
        error_msg = str(e) if str(e) else repr(e)
        error_type = type(e).__name__
        print(f"Graph invocation error ({error_type}): {error_msg}")
        print(f"Traceback: {traceback.format_exc()}")
        set_current_user_id(None, thread_id)  # Clear on error
        if is_ollama_connection_error(e):
            return ollama_unavailable_result(thread_id)
        return {
            "success": False,
            "message": f"Error executing command ({error_type}): {error_msg}",
            "error": error_msg,
            "error_type": error_type
        }
    finally:
        # Don't clear the mapping immediately - tools might still need it
        # It will be overwritten on next request with same thread_id
        pass
    
    # Extract result from tool messages or final agent response
    result = {"success": False, "message": "No result"}
    
    try:
        # Look for ToolMessage objects
        for msg in reversed(final_state.get("messages", [])):
            if isinstance(msg, ToolMessage):
                tool_result = msg.content
                
                if isinstance(tool_result, dict):
                    result = tool_result
                    break
                elif isinstance(tool_result, str):
                    try:
                        import json
                        parsed = json.loads(tool_result)
                        if isinstance(parsed, dict):
                            result = parsed
                            break
                    except:
                        result = {"success": True, "message": tool_result}
                        break
        
        # If no tool result found, use the final agent response
        if not result.get("success") and final_state.get("messages"):
            final_message = final_state["messages"][-1]
            if hasattr(final_message, 'content'):
                content = final_message.content
                if isinstance(content, str):
                    result = {"success": True, "message": content}
                else:
                    result = {"success": True, "message": str(content)}
            elif isinstance(final_message, dict) and "content" in final_message:
                result = {"success": True, "message": str(final_message["content"])}
    except Exception as e:
        error_msg = str(e) if str(e) else repr(e)
        error_type = type(e).__name__
        print(f"Error extracting result ({error_type}): {error_msg}")
        print(f"Traceback: {traceback.format_exc()}")
        result = {
            "success": False,
            "message": f"Error extracting result: {error_msg}",
            "error": error_msg,
            "error_type": error_type
        }
    
    return result

def process_command_with_graph_stream(command: str, thread_id: Optional[str] = None):
    """
    Process a natural language command using LangGraph with streaming updates
    
    Args:
        command: The user's command
        thread_id: Optional thread ID. If None, uses current date (YYYY-MM-DD) as thread_id
    
    Yields:
        dict: Updates with type 'status', 'tool_call', 'tool_result', or 'result'
    """
    import traceback
    from langchain_core.messages import ToolMessage, HumanMessage, AIMessage
    
    # Store tool results in function attribute (per-call storage)
    last_tool_result = {}
    
    try:
        graph = get_ecommerce_graph()
        if graph is None:
            yield {
                "type": "error",
                "message": "Error: Failed to initialize ecommerce graph. Please check backend logs.",
                "success": False
            }
            return
    except Exception as e:
        error_msg = str(e) if str(e) else repr(e)
        print(f"Error getting graph: {error_msg}")
        print(f"Traceback: {traceback.format_exc()}")
        yield {
            "type": "error",
            "message": f"Error initializing graph: {error_msg}",
            "success": False,
            "error": error_msg
        }
        return
    
    # Use date-based thread_id if not provided
    if thread_id is None:
        thread_id = datetime.now().strftime("%Y-%m-%d")
    
    # Create initial state
    try:
        initial_state = {
            "messages": [HumanMessage(content=command)]
        }
    except Exception as e:
        error_msg = str(e) if str(e) else repr(e)
        print(f"Error creating initial state: {error_msg}")
        yield {
            "type": "error",
            "message": f"Error creating message: {error_msg}",
            "success": False,
            "error": error_msg
        }
        return
    
    config = {"configurable": {"thread_id": thread_id}}
    
    # Set user_id for tools
    set_current_user_id(thread_id, thread_id)
    
    # Send initial status
    yield {
        "type": "status",
        "message": "Processing your request..."
    }
    
    try:
        # Create a queue for status updates from tools
        status_queue = queue.Queue()
        set_status_queue(status_queue)
        
        # Use regular stream but process status queue frequently
        final_state = None
        last_chunk = None
        all_messages_collected = []
        
        # Stream the graph execution
        for chunk in graph.stream(initial_state, config):
            last_chunk = chunk
            
            # FIRST: Process status updates from tools (these happen during tool execution)
            # Check queue multiple times to catch updates as they happen
            for _ in range(10):  # Check up to 10 times per chunk
                try:
                    status_update = status_queue.get_nowait()
                    yield status_update
                except queue.Empty:
                    break
            
            # Collect messages from this chunk
            for node_name, node_output in chunk.items():
                if "messages" in node_output:
                    all_messages_collected.extend(node_output.get("messages", []))
                    
                    # Also check for tool results in this chunk and store them
                    for msg in node_output.get("messages", []):
                        if isinstance(msg, ToolMessage):
                            if isinstance(msg.content, dict):
                                last_tool_result = msg.content  # Update stored result
                            elif isinstance(msg.content, str):
                                try:
                                    import json
                                    parsed = json.loads(msg.content)
                                    if isinstance(parsed, dict):
                                        last_tool_result = parsed  # Update stored result
                                except:
                                    pass
            
            # Process each chunk to extract tool calls and results
            for node_name, node_output in chunk.items():
                if node_name == "agent":
                    yield {
                        "type": "status",
                        "message": "Calling LLM to understand your request..."
                    }
                    messages = node_output.get("messages", [])
                    for msg in messages:
                        if isinstance(msg, AIMessage):
                            # Check for tool calls
                            if hasattr(msg, 'tool_calls') and msg.tool_calls:
                                yield {
                                    "type": "status",
                                    "message": f"LLM selected {len(msg.tool_calls)} tool(s) to use"
                                }
                                for tool_call in msg.tool_calls:
                                    tool_name = tool_call.get("name", "unknown")
                                    tool_args = tool_call.get("args", {})
                                    yield {
                                        "type": "tool_call",
                                        "tool": tool_name,
                                        "args": tool_args,
                                        "message": f"Calling tool: {tool_name}"
                                    }
                            else:
                                # LLM response without tool calls
                                yield {
                                    "type": "status",
                                    "message": "LLM generated response..."
                                }
                elif node_name == "tools":
                    yield {
                        "type": "status",
                        "message": "Executing tool(s)..."
                    }
                    messages = node_output.get("messages", [])
                    for msg in messages:
                        if isinstance(msg, ToolMessage):
                            tool_name = getattr(msg, 'name', 'unknown')
                            yield {
                                "type": "status",
                                "message": f"Tool '{tool_name}' completed successfully"
                            }
                            yield {
                                "type": "tool_result",
                                "tool": tool_name,
                                "result": str(msg.content)[:200],  # Truncate long results
                                "message": f"Tool {tool_name} completed"
                            }
                            # Store the tool result for final extraction
                            if isinstance(msg.content, dict):
                                last_tool_result.clear()
                                last_tool_result.update(msg.content)  # Store for later use
                                if msg.content.get("success"):
                                    yield {
                                        "type": "status",
                                        "message": f"✓ {msg.content.get('message', 'Operation completed')}"
                                    }
                            elif isinstance(msg.content, str):
                                try:
                                    import json
                                    parsed = json.loads(msg.content)
                                    if isinstance(parsed, dict):
                                        last_tool_result.clear()
                                        last_tool_result.update(parsed)  # Store for later use
                                except:
                                    pass
                elif node_name == "__end__":
                    yield {
                        "type": "status",
                        "message": "Finalizing response..."
                    }
                    final_state = node_output
            
            # Process any remaining status updates from tools after processing chunk
            for _ in range(10):  # Check multiple times
                try:
                    status_update = status_queue.get_nowait()
                    yield status_update
                except queue.Empty:
                    break
        
        # Process any remaining status updates
        try:
            while True:
                status_update = status_queue.get_nowait()
                yield status_update
        except queue.Empty:
            pass
        
        # Clear the queue
        set_status_queue(None)
        
        # Extract final result from the last state we saw
        result = {"success": False, "message": "No result"}
        
        # First, check if we stored a tool result during streaming
        print(f"DEBUG: Checking last_tool_result: {last_tool_result}")
        if last_tool_result and last_tool_result.get("success"):
            result = last_tool_result.copy()  # Make a copy to avoid reference issues
            print(f"DEBUG: Using stored tool result: {result.get('message', 'no message')}, products={len(result.get('products', []))}")
        else:
            # Use collected messages or final_state messages
            all_messages = []
            if final_state:
                all_messages = final_state.get("messages", [])
            elif all_messages_collected:
                all_messages = all_messages_collected
            elif last_chunk:
                # Extract messages from last chunk
                for node_name, node_output in last_chunk.items():
                    if "messages" in node_output:
                        all_messages.extend(node_output.get("messages", []))
            
            print(f"DEBUG: Extracting result from {len(all_messages)} messages (final_state={'set' if final_state else 'None'})")
            
            # First, look for ToolMessage with dict result (most reliable)
            for msg in reversed(all_messages):
                if isinstance(msg, ToolMessage):
                    tool_result = msg.content
                    print(f"DEBUG: Found ToolMessage with content type: {type(tool_result)}")
                    
                    if isinstance(tool_result, dict):
                        result = tool_result
                        print(f"DEBUG: Using tool result dict: {result.get('message', 'no message')}, products={len(result.get('products', []))}")
                        break
                    elif isinstance(tool_result, str):
                        try:
                            import json
                            parsed = json.loads(tool_result)
                            if isinstance(parsed, dict):
                                result = parsed
                                print(f"DEBUG: Parsed tool result from string: {result.get('message', 'no message')}")
                                break
                        except:
                            result = {"success": True, "message": tool_result}
                            print(f"DEBUG: Using tool result as string: {tool_result[:50]}")
                            break
            
            # If no tool result found, use the final AI message
            if result.get("message") == "No result" or not result.get("success"):
                for msg in reversed(all_messages):
                    if isinstance(msg, AIMessage) and not (hasattr(msg, 'tool_calls') and msg.tool_calls):
                        result = {"success": True, "message": msg.content}
                        print(f"DEBUG: Using AI message as result: {msg.content[:50]}")
                        break
        
        # Send final result
        print(f"DEBUG: Sending final result: success={result.get('success')}, message={result.get('message', '')[:50]}, has_products={bool(result.get('products'))}")
        yield {
            "type": "result",
            "result": result,
            "message": result.get("message", ""),
            "success": result.get("success", False)
        }
        
    except Exception as e:
        error_msg = str(e) if str(e) else repr(e)
        error_type = type(e).__name__
        print(f"Graph streaming error ({error_type}): {error_msg}")
        print(f"Traceback: {traceback.format_exc()}")
        set_current_user_id(None, thread_id)
        if is_ollama_connection_error(e):
            yield {
                "type": "error",
                "message": ollama_unavailable_result(thread_id)["message"],
                "success": False,
                "error": "ollama_unavailable",
                "error_type": error_type,
            }
        else:
            yield {
                "type": "error",
                "message": f"Error executing command ({error_type}): {error_msg}",
                "success": False,
                "error": error_msg,
                "error_type": error_type
            }
    finally:
        set_current_user_id(None, thread_id)
