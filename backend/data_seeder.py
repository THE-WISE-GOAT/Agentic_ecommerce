"""
Data seeder for populating the database with initial data
"""
from database import get_db_connection, return_db_connection


def seed_products():
    """Seed database with sample products"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Check if products already exist
        cursor.execute("SELECT COUNT(*) FROM products")
        count = cursor.fetchone()[0]
        
        if count == 0:
            sample_products = [
                ("Laptop Pro 15", "High-performance laptop with 16GB RAM and 512GB SSD", 1299.99, 10, "Electronics", "https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=400&h=300&fit=crop"),
                ("Wireless Mouse", "Ergonomic wireless mouse with long battery life", 29.99, 50, "Electronics", "https://images.unsplash.com/photo-1527814050087-3793815479db?w=400&h=300&fit=crop"),
                ("Mechanical Keyboard", "RGB mechanical keyboard with blue switches", 89.99, 30, "Electronics", "https://images.unsplash.com/photo-1587829741301-dc798b83add3?w=400&h=300&fit=crop"),
                ("Monitor 27\"", "4K 27-inch monitor with HDR support", 399.99, 15, "Electronics", "https://images.unsplash.com/photo-1527443224154-c4a3942d3acf?w=400&h=300&fit=crop"),
                ("Coffee Maker", "Programmable coffee maker with thermal carafe", 79.99, 25, "Appliances", "https://images.unsplash.com/photo-1517487881594-2787fef5ebf7?w=400&h=300&fit=crop"),
                ("Desk Lamp", "LED desk lamp with adjustable brightness", 34.99, 40, "Furniture", "https://images.unsplash.com/photo-1507473885765-e6ed057f782c?w=400&h=300&fit=crop"),
                ("Office Chair", "Ergonomic office chair with lumbar support", 199.99, 20, "Furniture", "https://images.unsplash.com/photo-1506439773649-6e0eb8cfb237?w=400&h=300&fit=crop"),
                ("Standing Desk", "Adjustable height standing desk", 299.99, 12, "Furniture", "https://images.unsplash.com/photo-1586953208448-b95a79798f07?w=400&h=300&fit=crop"),
                ("Notebook Set", "Premium notebook set with 3 notebooks", 19.99, 100, "Stationery", "https://images.unsplash.com/photo-1544947950-fa07a98d237f?w=400&h=300&fit=crop"),
                ("Pen Set", "Professional pen set with 5 pens", 14.99, 80, "Stationery", "https://images.unsplash.com/photo-1583484963886-cfe2bff2945f?w=400&h=300&fit=crop"),
            ]
            
            cursor.executemany("""
                INSERT INTO products (name, description, price, stock, category, image_url)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, sample_products)
            
            conn.commit()
            print(f"Seeded {len(sample_products)} products")
    finally:
        return_db_connection(conn)
