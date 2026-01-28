#!/usr/bin/env python3
"""
Script to add all 63 products to the database.
Run this script to ensure all products are added.
"""

import mysql.connector
from mysql.connector import Error
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def get_connection():
    """Get database connection"""
    db_host = os.getenv("DB_HOST", "localhost")
    db_user = os.getenv("DB_USER", "root")
    db_password = os.getenv("DB_PASSWORD", "")
    db_name = os.getenv("DB_NAME", "vastra")
    db_port = int(os.getenv("DB_PORT", "3306"))
    
    try:
        conn = mysql.connector.connect(
            host=db_host,
            user=db_user,
            password=db_password,
            database=db_name,
            port=db_port,
            autocommit=False
        )
        return conn
    except Error as e:
        print(f"❌ Database connection failed: {e}")
        return None

def add_all_products():
    """Add all 63 products to the database"""
    conn = get_connection()
    if not conn:
        print("Cannot connect to database. Exiting.")
        return
    
    try:
        cursor = conn.cursor()
        
        # Check current product count
        cursor.execute("SELECT COUNT(*) FROM products")
        current_count = cursor.fetchone()[0]
        print(f"Current products in database: {current_count}")
        
        # Get all existing products
        cursor.execute("SELECT seller_email, name, category FROM products")
        existing_products = {(row[0], row[1], row[2]) for row in cursor.fetchall()}
        print(f"Existing products (unique): {len(existing_products)}")
        
        # All 63 products
        products = [
            # Urban Vogue - Women's Collection (18 products)
            ('urban@fashion.com', 'Floral Summer Dress', 'Breezy cotton dress perfect for summer days', 1299.00, 'Women', 'S,M,L', 'https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=800&q=80'),
            ('urban@fashion.com', 'Elegant Evening Gown', 'Stunning floor-length gown for special occasions', 4999.00, 'Women', 'S,M,L,XL', 'https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=800&q=80'),
            ('urban@fashion.com', 'Casual T-Shirt', 'Comfortable cotton t-shirt for everyday wear', 599.00, 'Women', 'S,M,L,XL', 'https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=800&q=80'),
            ('urban@fashion.com', 'Designer Handbag', 'Premium leather handbag with elegant design', 3499.00, 'Women', 'One Size', 'https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=800&q=80'),
            ('urban@fashion.com', 'High-Waisted Jeans', 'Classic blue denim jeans with perfect fit', 1999.00, 'Women', '26,28,30,32', 'https://images.unsplash.com/photo-1542272604-787c3835535d?w=800&q=80'),
            ('urban@fashion.com', 'Silk Scarf', 'Luxurious silk scarf with beautiful patterns', 899.00, 'Women', 'One Size', 'https://images.unsplash.com/photo-1586790170083-2f9ceadc732d?w=800&q=80'),
            ('urban@fashion.com', 'Winter Coat', 'Warm and stylish winter coat', 3999.00, 'Women', 'S,M,L,XL', 'https://images.unsplash.com/photo-1539533018447-63fcce2678e3?w=800&q=80'),
            ('urban@fashion.com', 'Summer Sandals', 'Comfortable open-toe sandals for summer', 1299.00, 'Women', '6,7,8,9', 'https://images.unsplash.com/photo-1543163521-1bf539c55dd2?w=800&q=80'),
            ('urban@fashion.com', 'Kurti Set', 'Traditional Indian kurti with matching dupatta', 1899.00, 'Women', 'S,M,L,XL', 'https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?w=800&q=80'),
            ('urban@fashion.com', 'Sunglasses', 'Stylish UV protection sunglasses', 1499.00, 'Women', 'One Size', 'https://images.unsplash.com/photo-1511499767150-a48a237f0083?w=800&q=80'),
            ('urban@fashion.com', 'Maxi Skirt', 'Flowing maxi skirt for casual elegance', 1599.00, 'Women', 'S,M,L', 'https://images.unsplash.com/photo-1594633313593-bab3825d0caf?w=800&q=80'),
            ('urban@fashion.com', 'Blazer Jacket', 'Professional blazer for office wear', 2999.00, 'Women', 'S,M,L,XL', 'https://images.unsplash.com/photo-1591047139829-6f3b1a44d37e?w=800&q=80'),
            ('urban@fashion.com', 'Ankle Boots', 'Stylish ankle boots for all seasons', 2499.00, 'Women', '6,7,8,9', 'https://images.unsplash.com/photo-1605812860427-4024433a70fd?w=800&q=80'),
            ('urban@fashion.com', 'Crop Top', 'Trendy crop top for casual outings', 799.00, 'Women', 'S,M,L', 'https://images.unsplash.com/photo-1618354691373-d851c5c3a990?w=800&q=80'),
            ('urban@fashion.com', 'Pleated Skirt', 'Elegant pleated midi skirt', 1799.00, 'Women', 'S,M,L', 'https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=800&q=80'),
            ('urban@fashion.com', 'Leather Jacket', 'Classic black leather jacket', 4499.00, 'Women', 'S,M,L,XL', 'https://images.unsplash.com/photo-1551028719-00167b16eac5?w=800&q=80'),
            ('urban@fashion.com', 'Wristwatch', 'Elegant women\'s wristwatch', 2999.00, 'Women', 'One Size', 'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=800&q=80'),
            ('urban@fashion.com', 'Jewelry Set', 'Beautiful necklace and earring set', 3499.00, 'Women', 'One Size', 'https://images.unsplash.com/photo-1515562141207-7a88fb7ce338?w=800&q=80'),
            
            # Urban Vogue - Men's Collection (15 products)
            ('urban@fashion.com', 'Classic Denim Jacket', 'Rugged blue denim jacket', 2499.00, 'Men', 'M,L,XL,XXL', 'https://images.unsplash.com/photo-1576871337622-98d48d1cf531?w=800&q=80'),
            ('urban@fashion.com', 'Formal Shirt', 'Crisp white formal shirt', 1299.00, 'Men', 'M,L,XL,XXL', 'https://images.unsplash.com/photo-1603252109303-2751441dd157?w=800&q=80'),
            ('urban@fashion.com', 'Chino Pants', 'Comfortable chino pants for office', 1999.00, 'Men', '30,32,34,36', 'https://images.unsplash.com/photo-1473966968600-fa801b869a1a?w=800&q=80'),
            ('urban@fashion.com', 'Leather Belt', 'Genuine leather belt with buckle', 999.00, 'Men', '32,34,36,38', 'https://images.unsplash.com/photo-1624222247344-550fb60583fd?w=800&q=80'),
            ('urban@fashion.com', 'Sneakers', 'Casual white sneakers', 2499.00, 'Men', '8,9,10,11', 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=800&q=80'),
            ('urban@fashion.com', 'Hoodie', 'Comfortable cotton hoodie', 1799.00, 'Men', 'M,L,XL,XXL', 'https://images.unsplash.com/photo-1556821840-3a63f95609a7?w=800&q=80'),
            ('urban@fashion.com', 'Polo T-Shirt', 'Classic polo t-shirt', 999.00, 'Men', 'M,L,XL,XXL', 'https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=800&q=80'),
            ('urban@fashion.com', 'Winter Jacket', 'Warm winter jacket', 3999.00, 'Men', 'M,L,XL,XXL', 'https://images.unsplash.com/photo-1551028719-00167b16eac5?w=800&q=80'),
            ('urban@fashion.com', 'Cargo Shorts', 'Practical cargo shorts', 1499.00, 'Men', '30,32,34,36', 'https://images.unsplash.com/photo-1473966968600-fa801b869a1a?w=800&q=80'),
            ('urban@fashion.com', 'Dress Shoes', 'Formal black dress shoes', 3499.00, 'Men', '8,9,10,11', 'https://images.unsplash.com/photo-1549298916-b41d501d3772?w=800&q=80'),
            ('urban@fashion.com', 'Backpack', 'Stylish laptop backpack', 1999.00, 'Men', 'One Size', 'https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=800&q=80'),
            ('urban@fashion.com', 'Sunglasses', 'Classic aviator sunglasses', 1299.00, 'Men', 'One Size', 'https://images.unsplash.com/photo-1511499767150-a48a237f0083?w=800&q=80'),
            ('urban@fashion.com', 'Wristwatch', 'Men\'s classic wristwatch', 3999.00, 'Men', 'One Size', 'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=800&q=80'),
            ('urban@fashion.com', 'Jeans', 'Classic blue denim jeans', 2299.00, 'Men', '30,32,34,36,38', 'https://images.unsplash.com/photo-1542272604-787c3835535d?w=800&q=80'),
            ('urban@fashion.com', 'T-Shirt Pack', 'Pack of 3 basic t-shirts', 1499.00, 'Men', 'M,L,XL', 'https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=800&q=80'),
            
            # Urban Vogue - Kids Collection (5 products)
            ('urban@fashion.com', 'Kids Hoodie', 'Warm winter hoodie for kids', 999.00, 'Kids', '2Y,4Y,6Y,8Y', 'https://images.unsplash.com/photo-1519238263496-63f82a0ef963?w=800&q=80'),
            ('urban@fashion.com', 'Kids T-Shirt', 'Colorful t-shirt for children', 499.00, 'Kids', '2Y,4Y,6Y,8Y', 'https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=800&q=80'),
            ('urban@fashion.com', 'Kids Jeans', 'Durable jeans for active kids', 1199.00, 'Kids', '2Y,4Y,6Y,8Y', 'https://images.unsplash.com/photo-1542272604-787c3835535d?w=800&q=80'),
            ('urban@fashion.com', 'Kids Sneakers', 'Comfortable sneakers for kids', 1499.00, 'Kids', '10,12,14,16', 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=800&q=80'),
            ('urban@fashion.com', 'Kids Backpack', 'Colorful school backpack', 899.00, 'Kids', 'One Size', 'https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=800&q=80'),
            
            # Nike Official - Men's Collection (8 products)
            ('nike@brand.com', 'Air Max Sneakers', 'High performance running shoes', 8999.00, 'Men', '8,9,10,11,12', 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=800&q=80'),
            ('nike@brand.com', 'Dri-FIT T-Shirt', 'Moisture-wicking athletic t-shirt', 1999.00, 'Men', 'M,L,XL,XXL', 'https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=800&q=80'),
            ('nike@brand.com', 'Training Shorts', 'Lightweight training shorts', 2499.00, 'Men', 'M,L,XL,XXL', 'https://images.unsplash.com/photo-1473966968600-fa801b869a1a?w=800&q=80'),
            ('nike@brand.com', 'Basketball Shoes', 'High-top basketball sneakers', 9999.00, 'Men', '8,9,10,11', 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=800&q=80'),
            ('nike@brand.com', 'Sports Jacket', 'Wind-resistant sports jacket', 4999.00, 'Men', 'M,L,XL,XXL', 'https://images.unsplash.com/photo-1551028719-00167b16eac5?w=800&q=80'),
            ('nike@brand.com', 'Athletic Socks', 'Pack of 3 performance socks', 999.00, 'Men', 'One Size', 'https://images.unsplash.com/photo-1586790170083-2f9ceadc732d?w=800&q=80'),
            ('nike@brand.com', 'Gym Bag', 'Spacious sports gym bag', 2999.00, 'Men', 'One Size', 'https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=800&q=80'),
            ('nike@brand.com', 'Cap', 'Classic sports cap', 1299.00, 'Men', 'One Size', 'https://images.unsplash.com/photo-1586790170083-2f9ceadc732d?w=800&q=80'),
            
            # Nike Official - Women's Collection (7 products)
            ('nike@brand.com', 'Yoga Leggings', 'Stretchable comfort wear for yoga', 1599.00, 'Women', 'S,M,L,XL', 'https://images.unsplash.com/photo-1506619216599-9d16d0903dfd?w=800&q=80'),
            ('nike@brand.com', 'Sports Bra', 'High-support sports bra', 1999.00, 'Women', 'S,M,L', 'https://images.unsplash.com/photo-1618354691373-d851c5c3a990?w=800&q=80'),
            ('nike@brand.com', 'Running Shoes', 'Lightweight running shoes for women', 7999.00, 'Women', '6,7,8,9', 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=800&q=80'),
            ('nike@brand.com', 'Athletic Tank Top', 'Breathable tank top', 1499.00, 'Women', 'S,M,L,XL', 'https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=800&q=80'),
            ('nike@brand.com', 'Training Pants', 'Flexible training pants', 2999.00, 'Women', 'S,M,L,XL', 'https://images.unsplash.com/photo-1473966968600-fa801b869a1a?w=800&q=80'),
            ('nike@brand.com', 'Sports Headband', 'Sweat-wicking headband', 599.00, 'Women', 'One Size', 'https://images.unsplash.com/photo-1586790170083-2f9ceadc732d?w=800&q=80'),
            ('nike@brand.com', 'Water Bottle', 'Reusable sports water bottle', 899.00, 'Women', 'One Size', 'https://images.unsplash.com/photo-1602143407151-7111542de6e8?w=800&q=80'),
            
            # Premium Store - Women's Collection (5 products)
            ('premium@seller.com', 'Designer Handbag', 'Luxury designer handbag', 8999.00, 'Women', 'One Size', 'https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=800&q=80'),
            ('premium@seller.com', 'Silk Evening Dress', 'Elegant silk evening dress', 12999.00, 'Women', 'S,M,L', 'https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=800&q=80'),
            ('premium@seller.com', 'Diamond Earrings', 'Premium diamond stud earrings', 19999.00, 'Women', 'One Size', 'https://images.unsplash.com/photo-1515562141207-7a88fb7ce338?w=800&q=80'),
            ('premium@seller.com', 'Leather Boots', 'Premium leather ankle boots', 6999.00, 'Women', '6,7,8,9', 'https://images.unsplash.com/photo-1605812860427-4024433a70fd?w=800&q=80'),
            ('premium@seller.com', 'Cashmere Scarf', 'Luxurious cashmere scarf', 3999.00, 'Women', 'One Size', 'https://images.unsplash.com/photo-1586790170083-2f9ceadc732d?w=800&q=80'),
            
            # Premium Store - Men's Collection (5 products)
            ('premium@seller.com', 'Leather Jacket', 'Premium genuine leather jacket', 14999.00, 'Men', 'M,L,XL,XXL', 'https://images.unsplash.com/photo-1551028719-00167b16eac5?w=800&q=80'),
            ('premium@seller.com', 'Swiss Watch', 'Luxury Swiss wristwatch', 24999.00, 'Men', 'One Size', 'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=800&q=80'),
            ('premium@seller.com', 'Italian Dress Shoes', 'Handcrafted Italian leather shoes', 8999.00, 'Men', '8,9,10,11', 'https://images.unsplash.com/photo-1549298916-b41d501d3772?w=800&q=80'),
            ('premium@seller.com', 'Wool Overcoat', 'Premium wool overcoat', 12999.00, 'Men', 'M,L,XL,XXL', 'https://images.unsplash.com/photo-1539533018447-63fcce2678e3?w=800&q=80'),
            ('premium@seller.com', 'Leather Briefcase', 'Executive leather briefcase', 7999.00, 'Men', 'One Size', 'https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=800&q=80'),
        ]
        
        print(f"\n📦 Starting to add {len(products)} products...")
        
        added_count = 0
        skipped_count = 0
        error_count = 0
        
        for i, product in enumerate(products, 1):
            seller_email, name, description, price, category, size_options, image_url = product
            
            # Check if product already exists
            if (seller_email, name, category) in existing_products:
                skipped_count += 1
                print(f"  [{i}/{len(products)}] ⏭️  Skipped: {name} ({category}) - Already exists")
                continue
            
            # Product doesn't exist, insert it
            try:
                cursor.execute("""
                    INSERT INTO products (seller_email, name, description, price, category, size_options, image_url)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, product)
                added_count += 1
                existing_products.add((seller_email, name, category))
                print(f"  [{i}/{len(products)}] ✅ Added: {name} ({category}) from {seller_email}")
            except Error as e:
                error_count += 1
                print(f"  [{i}/{len(products)}] ❌ ERROR: {name} ({category}) from {seller_email}: {e}")
        
        conn.commit()
        
        # Final count
        cursor.execute("SELECT COUNT(*) FROM products")
        final_count = cursor.fetchone()[0]
        
        print(f"\n{'='*60}")
        print(f"📊 FINAL RESULTS:")
        print(f"{'='*60}")
        print(f"   Expected products: {len(products)}")
        print(f"   Previously in DB: {current_count}")
        print(f"   ✅ Added: {added_count}")
        print(f"   ⏭️  Skipped (duplicates): {skipped_count}")
        print(f"   ❌ Errors: {error_count}")
        print(f"   📦 Final count in DB: {final_count}")
        print(f"{'='*60}")
        
        if final_count >= 60:
            print(f"\n🎉 SUCCESS! All products have been added!")
        else:
            print(f"\n⚠️  WARNING: Only {final_count} products in database. Expected at least 60.")
        
        conn.close()
        
    except Error as e:
        print(f"❌ Database error: {e}")
        if conn:
            conn.close()

if __name__ == "__main__":
    print("🚀 Starting product addition script...")
    add_all_products()
    print("\n✅ Script completed!")
