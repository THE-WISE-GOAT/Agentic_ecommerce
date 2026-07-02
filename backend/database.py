"""
PostgreSQL database setup and operations for ecommerce application
Uses 'public' schema for e-commerce tables
"""
import os
import uuid
import hashlib
from typing import List, Dict, Optional
from db_pool import get_pool
from psycopg import errors as psycopg_errors

def get_db_connection():
    """Get database connection from pool (uses public schema)"""
    pool = get_pool()
    conn = pool.getconn()
    # Set search_path to public schema for e-commerce tables
    # Include public first, then langgraph so we can still access langgraph if needed
    with conn.cursor() as cur:
        cur.execute("SET search_path TO public, langgraph")
    return conn

def return_db_connection(conn):
    """Return connection to pool"""
    pool = get_pool()
    pool.putconn(conn)

def init_database():
    """Initialize database with products, cart, and users tables in public schema"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Ensure we're using public schema
        cursor.execute("SET search_path TO public")
        
        # Users table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id VARCHAR(255) PRIMARY KEY,
                email VARCHAR(255) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Products table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id SERIAL PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                description TEXT,
                price DECIMAL(10, 2) NOT NULL,
                stock INTEGER NOT NULL DEFAULT 0,
                category VARCHAR(100),
                image_url TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Cart table (now user-specific)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cart (
                id SERIAL PRIMARY KEY,
                user_id VARCHAR(255) NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (product_id) REFERENCES products (id),
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        """)
        
        # Orders table for checkout (using UUID for order ID)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                user_id VARCHAR(255) NOT NULL,
                total DECIMAL(10, 2) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        """)
        
        # Order items table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS order_items (
                id SERIAL PRIMARY KEY,
                order_id UUID NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                price DECIMAL(10, 2) NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders (id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products (id)
            )
        """)
        
        conn.commit()
    finally:
        return_db_connection(conn)

def get_all_products() -> List[Dict]:
    """Get all products"""
    from decimal import Decimal
    from datetime import datetime as dt
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products ORDER BY name")
        # Convert rows to dicts
        columns = [desc[0] for desc in cursor.description]
        products = []
        for row in cursor.fetchall():
            product = dict(zip(columns, row))
            # Convert Decimal to float for price
            if 'price' in product and isinstance(product['price'], Decimal):
                product['price'] = float(product['price'])
            # Convert datetime to string for created_at
            if 'created_at' in product and isinstance(product['created_at'], dt):
                product['created_at'] = product['created_at'].isoformat()
            products.append(product)
        return products
    finally:
        return_db_connection(conn)

def get_product_by_id(product_id: int) -> Optional[Dict]:
    """Get product by ID"""
    from decimal import Decimal
    from datetime import datetime as dt
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products WHERE id = %s", (product_id,))
        row = cursor.fetchone()
        if row:
            columns = [desc[0] for desc in cursor.description]
            product = dict(zip(columns, row))
            # Convert Decimal to float for price
            if 'price' in product and isinstance(product['price'], Decimal):
                product['price'] = float(product['price'])
            # Convert datetime to string for created_at
            if 'created_at' in product and isinstance(product['created_at'], dt):
                product['created_at'] = product['created_at'].isoformat()
            return product
        return None
    finally:
        return_db_connection(conn)

def search_products(query: str) -> List[Dict]:
    """Search products by name, description, or category"""
    from decimal import Decimal
    from datetime import datetime as dt
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        search_term = f"%{query}%"
        cursor.execute("""
            SELECT * FROM products 
            WHERE name ILIKE %s OR description ILIKE %s OR category ILIKE %s
            ORDER BY name
        """, (search_term, search_term, search_term))
        columns = [desc[0] for desc in cursor.description]
        products = []
        for row in cursor.fetchall():
            product = dict(zip(columns, row))
            # Convert Decimal to float for price
            if 'price' in product and isinstance(product['price'], Decimal):
                product['price'] = float(product['price'])
            # Convert datetime to string for created_at
            if 'created_at' in product and isinstance(product['created_at'], dt):
                product['created_at'] = product['created_at'].isoformat()
            products.append(product)
        return products
    finally:
        return_db_connection(conn)

def get_cart_items() -> List[Dict]:
    """Get all cart items with product details"""
    from decimal import Decimal
    from datetime import datetime as dt
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT c.id, c.product_id, c.quantity, c.added_at,
                   p.name, p.price, p.stock, p.description
            FROM cart c
            JOIN products p ON c.product_id = p.id
            ORDER BY c.added_at DESC
        """)
        columns = [desc[0] for desc in cursor.description]
        items = []
        for row in cursor.fetchall():
            item = dict(zip(columns, row))
            # Convert Decimal to float for price
            if 'price' in item and isinstance(item['price'], Decimal):
                item['price'] = float(item['price'])
            # Convert datetime to string for added_at
            if 'added_at' in item and isinstance(item['added_at'], dt):
                item['added_at'] = item['added_at'].isoformat()
            item['subtotal'] = float(item['price']) * int(item['quantity'])
            items.append(item)
        return items
    finally:
        return_db_connection(conn)

def add_to_cart(product_id: int, quantity: int = 1) -> bool:
    """Add product to cart"""
    # Check if product exists and has stock
    product = get_product_by_id(product_id)
    if not product:
        return False
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Check if item already in cart
        cursor.execute("SELECT id, quantity FROM cart WHERE product_id = %s", (product_id,))
        existing = cursor.fetchone()
        
        if existing:
            # Update quantity
            columns = [desc[0] for desc in cursor.description]
            existing_dict = dict(zip(columns, existing))
            new_quantity = existing_dict['quantity'] + quantity
            cursor.execute("UPDATE cart SET quantity = %s WHERE id = %s", (new_quantity, existing_dict['id']))
        else:
            # Add new item (note: user_id is required in new schema, but this function is legacy)
            # For backward compatibility, we'll skip user_id here
            cursor.execute("INSERT INTO cart (product_id, quantity) VALUES (%s, %s)", (product_id, quantity))
        
        conn.commit()
        return True
    finally:
        return_db_connection(conn)

def remove_from_cart(cart_item_id: int, user_id: Optional[str] = None) -> bool:
    """Remove item from cart by cart item ID (optionally verify user_id)"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        if user_id:
            cursor.execute("DELETE FROM cart WHERE id = %s AND user_id = %s", (cart_item_id, user_id))
        else:
            cursor.execute("DELETE FROM cart WHERE id = %s", (cart_item_id,))
        conn.commit()
        deleted = cursor.rowcount > 0
        return deleted
    finally:
        return_db_connection(conn)

def remove_product_from_cart(product_id: int) -> bool:
    """Remove product from cart by product ID"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM cart WHERE product_id = %s", (product_id,))
        conn.commit()
        deleted = cursor.rowcount > 0
        return deleted
    finally:
        return_db_connection(conn)

def update_cart_item_quantity(cart_item_id: int, quantity: int, user_id: Optional[str] = None) -> bool:
    """Update cart item quantity (optionally verify user_id)"""
    if quantity <= 0:
        return remove_from_cart(cart_item_id, user_id)
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        if user_id:
            cursor.execute("UPDATE cart SET quantity = %s WHERE id = %s AND user_id = %s", (quantity, cart_item_id, user_id))
        else:
            cursor.execute("UPDATE cart SET quantity = %s WHERE id = %s", (quantity, cart_item_id))
        conn.commit()
        updated = cursor.rowcount > 0
        return updated
    finally:
        return_db_connection(conn)

def clear_cart() -> bool:
    """Clear all items from cart"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM cart")
        conn.commit()
        return True
    finally:
        return_db_connection(conn)

def get_cart_total() -> float:
    """Calculate total cart value"""
    items = get_cart_items()
    return sum(item['subtotal'] for item in items)

def get_cart_count() -> int:
    """Get total number of items in cart"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT SUM(quantity) as total FROM cart")
        result = cursor.fetchone()
        if result and result[0]:
            return int(result[0])
        return 0
    finally:
        return_db_connection(conn)

# Auth functions
def hash_password(password: str) -> str:
    """Hash password using SHA256"""
    return hashlib.sha256(password.encode()).hexdigest()

def create_user(email: str, password: str) -> Optional[str]:
    """Create a new user and return user ID"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        user_id = str(uuid.uuid4())
        password_hash = hash_password(password)
        
        try:
            cursor.execute("""
                INSERT INTO users (id, email, password_hash)
                VALUES (%s, %s, %s)
            """, (user_id, email, password_hash))
            conn.commit()
            return user_id
        except psycopg_errors.UniqueViolation:
            # Email already exists
            conn.rollback()
            return None
    finally:
        return_db_connection(conn)

def verify_user(email: str, password: str) -> Optional[Dict]:
    """Verify user credentials and return user info"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        password_hash = hash_password(password)
        cursor.execute("""
            SELECT id, email FROM users
            WHERE email = %s AND password_hash = %s
        """, (email, password_hash))
        
        row = cursor.fetchone()
        
        if row:
            return {"id": row[0], "email": row[1]}
        return None
    finally:
        return_db_connection(conn)

def get_user_by_id(user_id: str) -> Optional[Dict]:
    """Get user by ID"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id, email FROM users WHERE id = %s", (user_id,))
        row = cursor.fetchone()
        if row:
            return {"id": row[0], "email": row[1]}
        return None
    finally:
        return_db_connection(conn)

# User-specific cart functions
def get_cart_items_for_user(user_id: str) -> List[Dict]:
    """Get all cart items for a specific user"""
    from decimal import Decimal
    from datetime import datetime as dt
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT c.id, c.product_id, c.quantity, c.added_at,
                   p.name, p.price, p.stock, p.description
            FROM cart c
            JOIN products p ON c.product_id = p.id
            WHERE c.user_id = %s
            ORDER BY c.added_at DESC
        """, (user_id,))
        columns = [desc[0] for desc in cursor.description]
        items = []
        for row in cursor.fetchall():
            item = dict(zip(columns, row))
            # Convert Decimal to float for price
            if 'price' in item and isinstance(item['price'], Decimal):
                item['price'] = float(item['price'])
            # Convert datetime to string for added_at
            if 'added_at' in item and isinstance(item['added_at'], dt):
                item['added_at'] = item['added_at'].isoformat()
            item['subtotal'] = float(item['price']) * int(item['quantity'])
            items.append(item)
        return items
    finally:
        return_db_connection(conn)

def add_to_cart_for_user(user_id: str, product_id: int, quantity: int = 1) -> bool:
    """Add product to user's cart"""
    product = get_product_by_id(product_id)
    if not product:
        return False
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        cursor.execute("SELECT id, quantity FROM cart WHERE user_id = %s AND product_id = %s", (user_id, product_id))
        existing = cursor.fetchone()
        
        if existing:
            columns = [desc[0] for desc in cursor.description]
            existing_dict = dict(zip(columns, existing))
            new_quantity = existing_dict['quantity'] + quantity
            cursor.execute("UPDATE cart SET quantity = %s WHERE id = %s", (new_quantity, existing_dict['id']))
        else:
            cursor.execute("INSERT INTO cart (user_id, product_id, quantity) VALUES (%s, %s, %s)", (user_id, product_id, quantity))
        
        conn.commit()
        return True
    finally:
        return_db_connection(conn)

def clear_cart_for_user(user_id: str) -> bool:
    """Clear all items from user's cart"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM cart WHERE user_id = %s", (user_id,))
        conn.commit()
        return True
    finally:
        return_db_connection(conn)

def get_cart_total_for_user(user_id: str) -> float:
    """Calculate total cart value for user"""
    items = get_cart_items_for_user(user_id)
    return sum(item['subtotal'] for item in items)

def get_cart_count_for_user(user_id: str) -> int:
    """Get total number of items in user's cart"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT SUM(quantity) as total FROM cart WHERE user_id = %s", (user_id,))
        result = cursor.fetchone()
        if result and result[0]:
            return int(result[0])
        return 0
    finally:
        return_db_connection(conn)

# Order functions
def create_order(user_id: str, cart_items: List[Dict]) -> Optional[str]:
    """Create an order from cart items and return order ID (UUID)"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Calculate total
        total = sum(item['subtotal'] for item in cart_items)
        
        # Generate UUID for order
        order_id = str(uuid.uuid4())
        
        # Create order with explicit UUID
        cursor.execute("""
            INSERT INTO orders (id, user_id, total)
            VALUES (%s, %s, %s)
        """, (order_id, user_id, total))
        
        # Create order items and update product stock
        for item in cart_items:
            cursor.execute("""
                INSERT INTO order_items (order_id, product_id, quantity, price)
                VALUES (%s, %s, %s, %s)
            """, (order_id, item['product_id'], item['quantity'], item['price']))
            
            # Update product stock
            cursor.execute("""
                UPDATE products 
                SET stock = stock - %s 
                WHERE id = %s
            """, (item['quantity'], item['product_id']))
        
        # Clear user's cart
        cursor.execute("DELETE FROM cart WHERE user_id = %s", (user_id,))
        
        conn.commit()
        return str(order_id)  # Return as string
    except Exception as e:
        conn.rollback()
        print(f"Error creating order: {e}")
        return None
    finally:
        return_db_connection(conn)

def get_orders_for_user(user_id: str) -> List[Dict]:
    """Get all orders for a specific user with order items"""
    from decimal import Decimal
    from datetime import datetime as dt
    
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        # Get all orders for the user
        cursor.execute("""
            SELECT id, total, created_at
            FROM orders
            WHERE user_id = %s
            ORDER BY created_at DESC
        """, (user_id,))
        
        orders = []
        for order_row in cursor.fetchall():
            order_id, total, created_at = order_row
            
            # Get order items for this order
            cursor.execute("""
                SELECT oi.id, oi.product_id, oi.quantity, oi.price,
                       p.name, p.description
                FROM order_items oi
                JOIN products p ON oi.product_id = p.id
                WHERE oi.order_id = %s
                ORDER BY oi.id
            """, (order_id,))
            
            items = []
            for item_row in cursor.fetchall():
                item_id, product_id, quantity, price, name, description = item_row
                item = {
                    'id': item_id,
                    'product_id': product_id,
                    'quantity': quantity,
                    'price': float(price) if isinstance(price, Decimal) else price,
                    'name': name,
                    'description': description,
                    'subtotal': float(price) * quantity if isinstance(price, Decimal) else price * quantity
                }
                items.append(item)
            
            order = {
                'id': str(order_id),  # Convert UUID to string
                'total': float(total) if isinstance(total, Decimal) else total,
                'created_at': created_at.isoformat() if isinstance(created_at, dt) else str(created_at),
                'items': items,
                'items_count': len(items)
            }
            orders.append(order)
        
        return orders
    finally:
        return_db_connection(conn)

# Initialize database on import (only if not already initialized)
# Note: This will run on module import, so be careful in production
# The seed_products() function already checks if products exist before seeding
try:
    init_database()
    # Import seeder here to avoid circular imports
    from data_seeder import seed_products
    seed_products()  # This only seeds if no products exist (count == 0)
except Exception as e:
    # If initialization fails (e.g., tables already exist), that's okay
    print(f"Note: Database initialization: {e}")
