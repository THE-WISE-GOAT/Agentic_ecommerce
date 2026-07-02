from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr
from typing import List, Optional
from datetime import datetime, timedelta
from jose import JWTError, jwt
import json
import os

# Load environment variables from .env file if available
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # dotenv not installed, continue without it
    pass

# Configure LangSmith tracing
os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
if "LANGCHAIN_API_KEY" not in os.environ:
    langsmith_key = os.getenv("LANGCHAIN_API_KEY", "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")
    os.environ["LANGCHAIN_API_KEY"] = langsmith_key
if "LANGCHAIN_PROJECT" not in os.environ:
    os.environ.setdefault("LANGCHAIN_PROJECT", "agentic-ecommerce")
from database import (
    get_all_products, get_product_by_id, search_products,
    create_user, verify_user, get_user_by_id, hash_password,
    get_cart_items_for_user, add_to_cart_for_user, clear_cart_for_user,
    get_cart_total_for_user, get_cart_count_for_user, create_order,
    remove_from_cart, update_cart_item_quantity, get_orders_for_user
)

# Lazy import to avoid startup errors if dependencies are missing
def get_process_command_function():
    """Lazy import of process_command_with_graph"""
    try:
        from ecommerce_graph import process_command_with_graph
        return process_command_with_graph
    except ImportError as e:
        raise ImportError(
            f"Failed to import ecommerce_graph. Make sure all dependencies are installed: {e}\n"
            "Run: uv sync or pip install langchain langchain-ollama langgraph"
        )

app = FastAPI(title="Ecommerce API")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# JWT Configuration
SECRET_KEY = "your-secret-key-change-in-production"  # Change this in production!
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

security = HTTPBearer()

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create JWT access token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    """Verify JWT token and return user info"""
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        return {"user_id": user_id}
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    """Get current authenticated user and ensure they exist in database"""
    user_info = verify_token(credentials)
    user_id = user_info["user_id"]
    
    # Ensure user exists in database (create if missing)
    # This handles cases where tokens were created but user wasn't saved
    user = get_user_by_id(user_id)
    if not user:
        # User doesn't exist - this shouldn't happen with normal auth flow
        # But we'll create a minimal user record to prevent foreign key errors
        # Note: This is a fallback - normal flow should create users via register/login
        from database import get_db_connection, return_db_connection
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            # Try to create user with a placeholder email
            # We use the user_id as email prefix to make it unique
            placeholder_email = f"user_{user_id}@system.local"
            # Generate a secure password hash for system-generated users
            # They won't be able to login with password, but account exists for cart/orders
            password_hash = hash_password(f"system_{user_id}")
            try:
                cursor.execute("""
                    INSERT INTO users (id, email, password_hash)
                    VALUES (%s, %s, %s)
                """, (user_id, placeholder_email, password_hash))
                conn.commit()
                print(f"INFO: Auto-created user account for user_id: {user_id}")
            except Exception as e:
                # User might have been created concurrently, or email conflict
                conn.rollback()
                # Try to get user again
                user = get_user_by_id(user_id)
                if not user:
                    print(f"ERROR: Failed to auto-create user {user_id}: {e}")
                    raise HTTPException(
                        status_code=500, 
                        detail=f"User account not found and could not be created. Please register or login again."
                    )
        finally:
            return_db_connection(conn)
    
    return user_info

# Pydantic models
class Product(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    price: float
    stock: int
    category: Optional[str] = None
    image_url: Optional[str] = None
    created_at: Optional[str] = None

class CartItem(BaseModel):
    id: int
    product_id: int
    quantity: int
    added_at: Optional[str] = None
    name: Optional[str] = None
    price: Optional[float] = None
    subtotal: Optional[float] = None

class AddToCartRequest(BaseModel):
    product_id: int
    quantity: int = 1

class UpdateCartRequest(BaseModel):
    quantity: int

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class CheckoutRequest(BaseModel):
    pass  # No additional data needed, uses cart items

# Auth endpoints
@app.post("/auth/register")
def register(request: RegisterRequest):
    """Register a new user"""
    user_id = create_user(request.email, request.password)
    if not user_id:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Create access token
    access_token = create_access_token(data={"sub": user_id, "email": request.email})
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user_id,
        "email": request.email
    }

@app.post("/auth/login")
def login(request: LoginRequest):
    """Login user and return JWT token"""
    user = verify_user(request.email, request.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    # Create access token
    access_token = create_access_token(data={"sub": user["id"], "email": user["email"]})
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user["id"],
        "email": user["email"]
    }

@app.get("/auth/me")
def get_current_user_info(current_user: dict = Depends(get_current_user)):
    """Get current user information"""
    user = get_user_by_id(current_user["user_id"])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

# Product endpoints
@app.get("/")
def read_root():
    return {"message": "Ecommerce API is running"}

@app.get("/products", response_model=List[Product])
def get_products():
    """Get all products"""
    products = get_all_products()
    return products

@app.get("/products/{product_id}", response_model=Product)
def get_product(product_id: int):
    """Get a specific product by ID"""
    product = get_product_by_id(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product

@app.get("/products/search/{query}")
def search_products_endpoint(query: str):
    """Search products by name, description, or category"""
    products = search_products(query)
    return products

# Cart endpoints (user-specific)
@app.get("/cart", response_model=List[CartItem])
def get_cart(current_user: dict = Depends(get_current_user)):
    """Get all cart items for current user"""
    items = get_cart_items_for_user(current_user["user_id"])
    return items

@app.get("/cart/summary")
def get_cart_summary(current_user: dict = Depends(get_current_user)):
    """Get cart summary (total items and total price) for current user"""
    items = get_cart_items_for_user(current_user["user_id"])
    total = get_cart_total_for_user(current_user["user_id"])
    count = get_cart_count_for_user(current_user["user_id"])
    return {
        "item_count": count,
        "total": total,
        "items": items
    }

@app.post("/cart/add")
def add_to_cart_endpoint(request: AddToCartRequest, current_user: dict = Depends(get_current_user)):
    """Add product to cart"""
    product = get_product_by_id(request.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    if product["stock"] < request.quantity:
        raise HTTPException(
            status_code=400,
            detail=f"Not enough stock. Only {product['stock']} available"
        )
    
    success = add_to_cart_for_user(current_user["user_id"], request.product_id, request.quantity)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to add to cart")
    
    return {"message": f"Added {request.quantity} x {product['name']} to cart"}

@app.delete("/cart/item/{cart_item_id}")
def remove_cart_item(cart_item_id: int, current_user: dict = Depends(get_current_user)):
    """Remove item from cart by cart item ID"""
    # Verify item belongs to user and remove
    success = remove_from_cart(cart_item_id, current_user["user_id"])
    if not success:
        raise HTTPException(status_code=404, detail="Cart item not found")
    return {"message": "Item removed from cart"}

@app.put("/cart/item/{cart_item_id}")
def update_cart_item(cart_item_id: int, request: UpdateCartRequest, current_user: dict = Depends(get_current_user)):
    """Update cart item quantity"""
    # Verify item belongs to user
    items = get_cart_items_for_user(current_user["user_id"])
    item = next((i for i in items if i['id'] == cart_item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    
    if request.quantity <= 0:
        success = remove_from_cart(cart_item_id, current_user["user_id"])
        if not success:
            raise HTTPException(status_code=500, detail="Failed to remove item")
        return {"message": "Item removed from cart"}
    
    product = get_product_by_id(item['product_id'])
    if product and product['stock'] < request.quantity:
        raise HTTPException(
            status_code=400,
            detail=f"Not enough stock. Only {product['stock']} available"
        )
    
    success = update_cart_item_quantity(cart_item_id, request.quantity, current_user["user_id"])
    if not success:
        raise HTTPException(status_code=500, detail="Failed to update cart item")
    
    return {"message": f"Updated cart item quantity to {request.quantity}"}

@app.delete("/cart")
def clear_cart_endpoint(current_user: dict = Depends(get_current_user)):
    """Clear all items from user's cart"""
    clear_cart_for_user(current_user["user_id"])
    return {"message": "Cart cleared successfully"}

# Checkout endpoint
@app.post("/checkout")
def checkout(current_user: dict = Depends(get_current_user)):
    """Checkout and create order from cart"""
    cart_items = get_cart_items_for_user(current_user["user_id"])
    
    if not cart_items:
        raise HTTPException(status_code=400, detail="Cart is empty")
    
    # Verify stock availability
    for item in cart_items:
        product = get_product_by_id(item['product_id'])
        if not product:
            raise HTTPException(status_code=404, detail=f"Product {item['product_id']} not found")
        if product['stock'] < item['quantity']:
            raise HTTPException(
                status_code=400,
                detail=f"Not enough stock for {product['name']}. Only {product['stock']} available"
            )
    
    # Create order
    order_id = create_order(current_user["user_id"], cart_items)
    if not order_id:
        raise HTTPException(status_code=500, detail="Failed to create order")
    
    return {
        "message": "Order placed successfully",
        "order_id": order_id,
        "items_count": len(cart_items),
        "status": "ORDER_SUCCESS"
    }

# Order history endpoint
@app.get("/orders")
def get_orders(current_user: dict = Depends(get_current_user)):
    """Get order history for the current user"""
    orders = get_orders_for_user(current_user["user_id"])
    return {"orders": orders}

# LangGraph command processing endpoint (requires authentication) - streaming version
@app.post("/process-command-stream")
def process_command_stream(command: str, current_user: dict = Depends(get_current_user)):
    """
    Process natural language command using LangGraph with streaming updates
    
    Uses user's UUID as thread_id for persistent memory per user.
    Streams intermediate steps (tool calls, processing status) to the frontend via SSE.
    """
    def generate_updates():
        import sys
        try:
            # Lazy import to avoid startup errors
            from ecommerce_graph import process_command_with_graph_stream
            # Use user's UUID as thread_id for persistent memory
            thread_id = current_user["user_id"]
            
            # Stream the graph execution
            for update in process_command_with_graph_stream(command, thread_id):
                message = f"data: {json.dumps(update)}\n\n"
                yield message
                # Force flush to ensure immediate delivery
                sys.stdout.flush()
            
        except Exception as e:
            import traceback
            error_details = str(e) if str(e) else repr(e)
            error_traceback = traceback.format_exc()
            print(f"Error processing command: {error_details}")
            print(f"Traceback: {error_traceback}")
            
            yield f"data: {json.dumps({'type': 'error', 'error': error_details, 'message': f'Error: {error_details}', 'success': False})}\n\n"
            sys.stdout.flush()
    
    return StreamingResponse(
        generate_updates(), 
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Disable nginx buffering if present
        }
    )

# LangGraph command processing endpoint (requires authentication) - non-streaming version for backward compatibility
@app.post("/process-command")
def process_command(command: str, current_user: dict = Depends(get_current_user)):
    """
    Process natural language command using LangGraph and return action result
    
    Uses user's UUID as thread_id for persistent memory per user.
    """
    try:
        # Lazy import to avoid startup errors
        process_command_with_graph = get_process_command_function()
        # Use user's UUID as thread_id for persistent memory
        thread_id = current_user["user_id"]
        result = process_command_with_graph(command, thread_id)
        
        return {
            "result": result,
            "message": result.get("message", ""),
            "success": result.get("success", False)
        }
    except Exception as e:
        import traceback
        error_details = str(e) if str(e) else repr(e)
        error_traceback = traceback.format_exc()
        print(f"Error processing command: {error_details}")
        print(f"Traceback: {error_traceback}")
        
        return {
            "result": {"success": False, "message": f"Error processing command: {error_details}"},
            "message": f"Error: {error_details}",
            "success": False,
            "error": error_details,
            "traceback": error_traceback
        }

@app.delete("/chat/history")
def clear_chat_history(current_user: dict = Depends(get_current_user)):
    """
    Clear chat history for the current user by deleting all LangGraph checkpoints
    """
    try:
        from langgraph.checkpoint.postgres import PostgresSaver
        from db_pool import get_pool
        
        # Get user's UUID (which is used as thread_id)
        thread_id = current_user["user_id"]
        
        # Use shared connection pool with langgraph schema
        pool = get_pool()
        # Create a wrapper that uses langgraph schema (same as in ecommerce_graph.py)
        from ecommerce_graph import LangGraphSchemaSaver
        checkpoint_saver = LangGraphSchemaSaver(pool)
        
        # Delete all checkpoints for this thread_id
        # PostgresSaver.delete_thread takes thread_id directly as a string
        checkpoint_saver.delete_thread(thread_id)
        
        return {
            "success": True,
            "message": "Chat history cleared successfully"
        }
    except Exception as e:
        import traceback
        error_details = str(e) if str(e) else repr(e)
        error_traceback = traceback.format_exc()
        print(f"Error clearing chat history: {error_details}")
        print(f"Traceback: {error_traceback}")
        
        raise HTTPException(
            status_code=500,
            detail=f"Failed to clear chat history: {error_details}"
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
