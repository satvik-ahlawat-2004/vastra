import streamlit as st
import mysql.connector
from mysql.connector import Error
import pandas as pd
import time
import random
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# ============ 1. DATABASE CONNECTION ============
def get_connection():
    """Get database connection, supports both local and production environments"""
    # Get database config from environment variables (for production) or use defaults (for local)
    db_host = os.getenv("DB_HOST", "localhost")
    db_user = os.getenv("DB_USER", "root")
    db_password = os.getenv("DB_PASSWORD", "")
    db_name = os.getenv("DB_NAME", "vastra")
    db_port = int(os.getenv("DB_PORT", "3306"))
    
    # If using environment variables (production), try direct connection
    if os.getenv("DB_HOST") and os.getenv("DB_HOST") != "localhost":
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
            try:
                st.error(f"❌ Database connection failed: {e}")
            except:
                print(f"❌ Database connection failed: {e}")
            return None
    
    # Local development: try different password options
    passwords_to_try = [db_password, "", "123456"] if db_password else ["", "123456"]
    
    for password in passwords_to_try:
        try:
            conn = mysql.connector.connect(
                host=db_host,
                user=db_user,
                password=password,
                database=db_name,
                port=db_port
            )
            return conn
        except Error as e:
            if e.errno == 1049:  # Database doesn't exist
                create_database(password, db_host, db_user, db_port)
                # Try again after creating database
                try:
                    return mysql.connector.connect(
                        host=db_host,
                        user=db_user,
                        password=password,
                        database=db_name,
                        port=db_port
                    )
                except:
                    continue
            elif e.errno == 1045:  # Access denied - wrong password
                continue  # Try next password
            else:
                if password == passwords_to_try[-1]:  # Last password attempt
                    return None
                continue
    
    return None

def create_database(password="", host="localhost", user="root", port=3306):
    """Create database if it doesn't exist"""
    try:
        conn = mysql.connector.connect(host=host, user=user, password=password, port=port)
        cursor = conn.cursor()
        cursor.execute("CREATE DATABASE IF NOT EXISTS vastra CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        conn.commit()
        conn.close()
    except Error as e:
        # Only show error if we're in Streamlit context
        try:
            st.error(f"DB Error: {e}")
        except:
            print(f"DB Error: {e}")

# ============ 2. RBAC SYSTEM ============
def init_rbac_tables(cursor):
    """Initialize RBAC tables: roles, permissions, role_permissions, user_roles, audit_logs"""
    
    # Drop existing RBAC tables
    cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
    cursor.execute("DROP TABLE IF EXISTS audit_logs")
    cursor.execute("DROP TABLE IF EXISTS user_roles")
    cursor.execute("DROP TABLE IF EXISTS role_permissions")
    cursor.execute("DROP TABLE IF EXISTS permissions")
    cursor.execute("DROP TABLE IF EXISTS roles")
    cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
    
    # Create roles table
    cursor.execute("""
        CREATE TABLE roles (
            id INT AUTO_INCREMENT PRIMARY KEY,
            role_name VARCHAR(50) UNIQUE NOT NULL,
            role_type ENUM('Customer', 'Seller', 'Admin', 'Delivery') NOT NULL,
            parent_role_id INT NULL,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (parent_role_id) REFERENCES roles(id) ON DELETE SET NULL
        )
    """)
    
    # Create permissions table
    cursor.execute("""
        CREATE TABLE permissions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            permission_name VARCHAR(100) UNIQUE NOT NULL,
            permission_code VARCHAR(100) UNIQUE NOT NULL,
            description TEXT,
            resource_type VARCHAR(50),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Create role_permissions mapping
    cursor.execute("""
        CREATE TABLE role_permissions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            role_id INT NOT NULL,
            permission_id INT NOT NULL,
            granted BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE,
            FOREIGN KEY (permission_id) REFERENCES permissions(id) ON DELETE CASCADE,
            UNIQUE KEY unique_role_permission (role_id, permission_id)
        )
    """)
    
    # Create user_roles mapping
    cursor.execute("""
        CREATE TABLE user_roles (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_email VARCHAR(100) NOT NULL,
            user_type ENUM('Customer', 'Seller', 'Admin', 'Delivery') NOT NULL,
            role_id INT NOT NULL,
            assigned_by VARCHAR(100),
            assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP NULL,
            is_active BOOLEAN DEFAULT TRUE,
            FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE,
            INDEX idx_user_email (user_email),
            INDEX idx_user_type (user_type)
        )
    """)
    
    # Create audit_logs table
    cursor.execute("""
        CREATE TABLE audit_logs (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_email VARCHAR(100),
            action VARCHAR(100) NOT NULL,
            resource_type VARCHAR(50),
            resource_id INT,
            old_value TEXT,
            new_value TEXT,
            ip_address VARCHAR(45),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_user_email (user_email),
            INDEX idx_created_at (created_at)
        )
    """)

def seed_rbac_data(cursor):
    """Seed roles, permissions, and role-permission mappings"""
    
    # Insert Roles
    roles_data = [
        # Customer Roles
        ('Guest Customer', 'Customer', None, 'Unregistered visitors browsing the platform'),
        ('Registered Customer', 'Customer', None, 'Basic registered user'),
        ('Premium Customer', 'Customer', None, 'Subscribed premium members'),
        ('VIP Customer', 'Customer', None, 'High-value customers with special status'),
        
        # Seller Roles
        ('Seller Applicant', 'Seller', None, 'Pending seller registration'),
        ('Basic Seller', 'Seller', None, 'Newly approved seller with limited features'),
        ('Verified Seller', 'Seller', None, 'Established seller with verified status'),
        ('Store Manager', 'Seller', None, 'Manages multiple seller accounts or store locations'),
        ('Premium Seller', 'Seller', None, 'Top-performing sellers with enhanced features'),
        
        # Admin Roles
        ('Support Admin', 'Admin', None, 'Customer service and support staff'),
        ('Content Moderator', 'Admin', None, 'Manages platform content'),
        ('Operations Admin', 'Admin', None, 'Manages day-to-day operations'),
        ('Seller Manager', 'Admin', None, 'Manages seller accounts and relationships'),
        ('Finance Admin', 'Admin', None, 'Manages financial operations'),
        ('System Admin', 'Admin', None, 'Technical administration'),
        ('Super Admin', 'Admin', None, 'Full platform access'),
        
        # Delivery Roles
        ('Delivery Partner', 'Delivery', None, 'Standard delivery personnel'),
        ('Delivery Supervisor', 'Delivery', None, 'Manages delivery operations'),
    ]
    
    cursor.executemany(
        "INSERT INTO roles (role_name, role_type, parent_role_id, description) VALUES (%s, %s, %s, %s)",
        roles_data
    )
    
    # Insert Permissions
    permissions_data = [
        # Product Permissions
        ('view_products', 'product.view', 'View product catalog', 'Product'),
        ('search_products', 'product.search', 'Search products', 'Product'),
        ('create_product', 'product.create', 'Create product listings', 'Product'),
        ('edit_own_product', 'product.edit.own', 'Edit own products', 'Product'),
        ('edit_any_product', 'product.edit.any', 'Edit any product', 'Product'),
        ('delete_product', 'product.delete', 'Delete products', 'Product'),
        ('approve_product', 'product.approve', 'Approve product listings', 'Product'),
        
        # Order Permissions
        ('place_order', 'order.create', 'Place orders', 'Order'),
        ('view_own_orders', 'order.view.own', 'View own orders', 'Order'),
        ('view_all_orders', 'order.view.all', 'View all orders', 'Order'),
        ('update_order_status', 'order.update.status', 'Update order status', 'Order'),
        ('cancel_order', 'order.cancel', 'Cancel orders', 'Order'),
        ('process_refund', 'order.refund', 'Process refunds', 'Order'),
        
        # User Management Permissions
        ('view_own_profile', 'user.view.own', 'View own profile', 'User'),
        ('edit_own_profile', 'user.edit.own', 'Edit own profile', 'User'),
        ('view_other_users', 'user.view.other', 'View other users', 'User'),
        ('create_user', 'user.create', 'Create users', 'User'),
        ('edit_user', 'user.edit', 'Edit users', 'User'),
        ('delete_user', 'user.delete', 'Delete users', 'User'),
        ('assign_roles', 'user.role.assign', 'Assign roles to users', 'User'),
        
        # Analytics Permissions
        ('view_own_analytics', 'analytics.view.own', 'View own analytics', 'Analytics'),
        ('view_seller_analytics', 'analytics.view.seller', 'View seller analytics', 'Analytics'),
        ('view_financial_reports', 'analytics.view.financial', 'View financial reports', 'Analytics'),
        ('view_platform_analytics', 'analytics.view.platform', 'View platform analytics', 'Analytics'),
        
        # Seller Management Permissions
        ('approve_seller', 'seller.approve', 'Approve seller applications', 'Seller'),
        ('manage_seller', 'seller.manage', 'Manage seller accounts', 'Seller'),
        ('manage_seller_analytics', 'seller.analytics', 'View seller analytics (management)', 'Seller'),
        
        # Delivery Permissions
        ('view_assigned_orders', 'delivery.view.assigned', 'View assigned delivery orders', 'Delivery'),
        ('update_delivery_status', 'delivery.update.status', 'Update delivery status', 'Delivery'),
        ('assign_delivery', 'delivery.assign', 'Assign orders to delivery partners', 'Delivery'),
        ('manage_delivery_partners', 'delivery.manage', 'Manage delivery partners', 'Delivery'),
        
        # System Permissions
        ('manage_system_config', 'system.config', 'Manage system configuration', 'System'),
        ('view_audit_logs', 'system.audit', 'View audit logs', 'System'),
        ('manage_roles', 'system.roles', 'Manage roles and permissions', 'System'),
    ]
    
    # Insert permissions with duplicate handling
    for perm in permissions_data:
        try:
            cursor.execute(
                "INSERT INTO permissions (permission_name, permission_code, description, resource_type) VALUES (%s, %s, %s, %s) ON DUPLICATE KEY UPDATE description=VALUES(description), resource_type=VALUES(resource_type)",
                perm
            )
        except Error as e:
            # If ON DUPLICATE KEY doesn't work, try INSERT IGNORE
            if e.errno == 1062:  # Duplicate entry
                try:
                    cursor.execute(
                        "INSERT IGNORE INTO permissions (permission_name, permission_code, description, resource_type) VALUES (%s, %s, %s, %s)",
                        perm
                    )
                except:
                    pass  # Skip if still fails
            else:
                raise
    
    # Get role IDs for mapping
    cursor.execute("SELECT id, role_name FROM roles")
    role_map = {name: id for id, name in cursor.fetchall()}
    
    cursor.execute("SELECT id, permission_code FROM permissions")
    perm_map = {code: id for id, code in cursor.fetchall()}
    
    # Define role-permission mappings
    role_permissions = {
        'Guest Customer': ['product.view', 'product.search'],
        'Registered Customer': ['product.view', 'product.search', 'order.create', 'order.view.own', 'user.view.own', 'user.edit.own', 'analytics.view.own'],
        'Premium Customer': ['product.view', 'product.search', 'order.create', 'order.view.own', 'user.view.own', 'user.edit.own', 'analytics.view.own'],
        'VIP Customer': ['product.view', 'product.search', 'order.create', 'order.view.own', 'user.view.own', 'user.edit.own', 'analytics.view.own'],
        
        'Basic Seller': ['product.view', 'product.search', 'product.create', 'product.edit.own', 'order.view.own', 'order.update.status', 'user.view.own', 'user.edit.own', 'analytics.view.own'],
        'Verified Seller': ['product.view', 'product.search', 'product.create', 'product.edit.own', 'product.delete', 'order.view.own', 'order.update.status', 'user.view.own', 'user.edit.own', 'analytics.view.own', 'analytics.view.seller'],
        'Store Manager': ['product.view', 'product.search', 'product.create', 'product.edit.own', 'product.delete', 'order.view.own', 'order.update.status', 'user.view.own', 'user.edit.own', 'analytics.view.own', 'analytics.view.seller', 'user.view.other'],
        'Premium Seller': ['product.view', 'product.search', 'product.create', 'product.edit.own', 'product.delete', 'order.view.own', 'order.update.status', 'user.view.own', 'user.edit.own', 'analytics.view.own', 'analytics.view.seller'],
        
        'Support Admin': ['order.view.all', 'order.update.status', 'order.cancel', 'order.refund', 'user.view.other', 'system.audit'],
        'Content Moderator': ['product.view', 'product.edit.any', 'product.approve', 'product.delete'],
        'Operations Admin': ['order.view.all', 'order.update.status', 'delivery.view.assigned', 'delivery.assign', 'delivery.manage', 'analytics.view.platform'],
        'Seller Manager': ['seller.approve', 'seller.manage', 'user.view.other', 'user.edit', 'user.role.assign', 'analytics.view.seller'],
        'Finance Admin': ['order.view.all', 'order.refund', 'analytics.view.financial', 'analytics.view.platform'],
        'System Admin': ['system.config', 'system.audit', 'system.roles'],
        'Super Admin': [p for p in perm_map.keys()],  # All permissions
        
        'Delivery Partner': ['delivery.view.assigned', 'delivery.update.status'],
        'Delivery Supervisor': ['delivery.view.assigned', 'delivery.update.status', 'delivery.assign', 'delivery.manage', 'order.view.all'],
    }
    
    # Insert role-permission mappings
    for role_name, perm_codes in role_permissions.items():
        role_id = role_map.get(role_name)
        if role_id:
            for perm_code in perm_codes:
                perm_id = perm_map.get(perm_code)
                if perm_id:
                    cursor.execute(
                        "INSERT INTO role_permissions (role_id, permission_id) VALUES (%s, %s) ON DUPLICATE KEY UPDATE granted=TRUE",
                        (role_id, perm_id)
                    )

def get_user_role(user_email, user_type):
    """Get the primary active role for a user"""
    conn = get_connection()
    if not conn: return None
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT r.role_name, r.role_type, ur.role_id
            FROM user_roles ur
            JOIN roles r ON ur.role_id = r.id
            WHERE ur.user_email = %s AND ur.user_type = %s AND ur.is_active = TRUE
            AND (ur.expires_at IS NULL OR ur.expires_at > NOW())
            ORDER BY ur.assigned_at DESC
            LIMIT 1
        """, (user_email, user_type))
        result = cursor.fetchone()
        return result
    except Error as e:
        try:
            st.error(f"Error getting user role: {e}")
        except:
            print(f"Error getting user role: {e}")
        return None
    finally:
        if conn:
            conn.close()

def assign_role_to_user(user_email, user_type, role_name, assigned_by=None):
    """Assign a role to a user"""
    conn = get_connection()
    if not conn: return False
    try:
        cursor = conn.cursor()
        # Get role ID
        cursor.execute("SELECT id FROM roles WHERE role_name = %s", (role_name,))
        role_result = cursor.fetchone()
        if not role_result:
            return False
        role_id = role_result[0]
        
        # Deactivate existing roles for this user
        cursor.execute("""
            UPDATE user_roles SET is_active = FALSE 
            WHERE user_email = %s AND user_type = %s
        """, (user_email, user_type))
        
        # Assign new role
        cursor.execute("""
            INSERT INTO user_roles (user_email, user_type, role_id, assigned_by)
            VALUES (%s, %s, %s, %s)
        """, (user_email, user_type, role_id, assigned_by))
        
        # Log the action
        log_audit(user_email, 'role_assigned', 'User', None, None, f"Role: {role_name}")
        
        conn.commit()
        return True
    except Error as e:
        st.error(f"Error assigning role: {e}")
        return False
    finally:
        conn.close()

def has_permission(user_email, user_type, permission_code):
    """Check if user has a specific permission"""
    conn = get_connection()
    if not conn: return False
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*) > 0
            FROM user_roles ur
            JOIN role_permissions rp ON ur.role_id = rp.role_id
            JOIN permissions p ON rp.permission_id = p.id
            WHERE ur.user_email = %s 
            AND ur.user_type = %s 
            AND ur.is_active = TRUE
            AND (ur.expires_at IS NULL OR ur.expires_at > NOW())
            AND p.permission_code = %s
            AND rp.granted = TRUE
        """, (user_email, user_type, permission_code))
        result = cursor.fetchone()
        return result[0] if result else False
    except Error as e:
        return False
    finally:
        conn.close()

def log_audit(user_email, action, resource_type, resource_id, old_value, new_value):
    """Log an action to audit trail"""
    conn = get_connection()
    if not conn: return
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO audit_logs (user_email, action, resource_type, resource_id, old_value, new_value)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (user_email, action, resource_type, resource_id, old_value, new_value))
        conn.commit()
    except Error as e:
        pass  # Don't fail on audit log errors
    finally:
        conn.close()

# ============ 3. INIT DB & SEED DATA ============
def init_db():
    conn = get_connection()
    if not conn: return
    try:
        cursor = conn.cursor()
        
        # --- RESET TABLES (Clean Slate) ---
        cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
        cursor.execute("DROP TABLE IF EXISTS order_logs")
        cursor.execute("DROP TABLE IF EXISTS orders")
        cursor.execute("DROP TABLE IF EXISTS payments")
        cursor.execute("DROP TABLE IF EXISTS products")
        cursor.execute("DROP TABLE IF EXISTS users")
        cursor.execute("DROP TABLE IF EXISTS sellers")
        cursor.execute("DROP TABLE IF EXISTS delivery_partners")
        cursor.execute("SET FOREIGN_KEY_CHECKS = 1")

        # --- CREATE RBAC TABLES ---
        init_rbac_tables(cursor)
        
        # --- CREATE BUSINESS TABLES ---
        tables = [
            """CREATE TABLE users (
                id INT AUTO_INCREMENT PRIMARY KEY, full_name VARCHAR(100), email VARCHAR(100) UNIQUE, phone VARCHAR(20), address TEXT)""",
            """CREATE TABLE sellers (
                id INT AUTO_INCREMENT PRIMARY KEY, brand_name VARCHAR(100), email VARCHAR(100) UNIQUE, phone VARCHAR(20), warehouse_addr TEXT)""",
            """CREATE TABLE delivery_partners (
                id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(100), email VARCHAR(100) UNIQUE, phone VARCHAR(20), vehicle_no VARCHAR(20), status VARCHAR(20) DEFAULT 'Available')""",
            """CREATE TABLE products (
                id INT AUTO_INCREMENT PRIMARY KEY, seller_email VARCHAR(100), name VARCHAR(100), description TEXT, price DECIMAL(10, 2), 
                category VARCHAR(50), size_options VARCHAR(50), image_url VARCHAR(255))""",
            """CREATE TABLE payments (
                payment_id INT AUTO_INCREMENT PRIMARY KEY, 
                order_id INT NULL, 
                customer_email VARCHAR(100), 
                amount DECIMAL(10, 2) NOT NULL, 
                payment_method VARCHAR(50) NOT NULL, 
                payment_status ENUM('Pending', 'Completed', 'Failed', 'Refunded') DEFAULT 'Pending',
                transaction_id VARCHAR(100), 
                payment_date DATETIME DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_customer_email (customer_email),
                INDEX idx_payment_status (payment_status),
                INDEX idx_order_id (order_id)
            )""",
            """CREATE TABLE orders (
                order_id INT AUTO_INCREMENT PRIMARY KEY, customer_email VARCHAR(100), seller_email VARCHAR(100), delivery_email VARCHAR(100) DEFAULT NULL,
                product_name VARCHAR(100), selected_size VARCHAR(10), quantity INT, total_price DECIMAL(10, 2), address TEXT, 
                payment_id INT DEFAULT NULL, status VARCHAR(50) DEFAULT 'Placed', created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_payment_id (payment_id)
            )""",
            """CREATE TABLE order_logs (id INT AUTO_INCREMENT PRIMARY KEY, order_id INT, status VARCHAR(50), updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"""
        ]
        for t in tables: cursor.execute(t)

        # --- SEED RBAC DATA ---
        seed_rbac_data(cursor)
        conn.commit()  # Commit RBAC data first

        # --- SEED BUSINESS DATA ---
        # 1. Users
        users = [('Satvik', 'satvik@example.com', '9999999999', 'Flat 101, Bandra, Mumbai'),
                 ('rohit', 'rohit@example.com', '8888888888', 'Villa 22, Koramangala, Bangalore'),
                 ('premium_user', 'premium@example.com', '7777777777', 'Premium Address, Mumbai')]
        cursor.executemany("INSERT INTO users (full_name, email, phone, address) VALUES (%s, %s, %s, %s)", users)

        # 2. Sellers (Brands)
        sellers = [('Urban Vogue', 'urban@fashion.com', '7777777777', 'Indiranagar Warehouse'),
                   ('Nike Official', 'nike@brand.com', '6666666666', 'Delhi Hub'),
                   ('Premium Store', 'premium@seller.com', '5555555555', 'Mumbai Hub')]
        cursor.executemany("INSERT INTO sellers (brand_name, email, phone, warehouse_addr) VALUES (%s, %s, %s, %s)", sellers)

        # 3. Delivery
        agents = [('FastKart Logistics', 'rider@logistics.com', '5555555555', 'MH-01-AB-1234', 'Available'),
                  ('Super Delivery', 'super@delivery.com', '4444444444', 'DL-02-CD-5678', 'Available')]
        cursor.executemany("INSERT INTO delivery_partners (name, email, phone, vehicle_no, status) VALUES (%s, %s, %s, %s, %s)", agents)

        # 4. Admin users
        admin_users = [('Super Admin', 'admin@vastra.com', '1111111111', 'Admin Office')]
        cursor.executemany("INSERT INTO users (full_name, email, phone, address) VALUES (%s, %s, %s, %s)", admin_users)

        # 5. Products (Fashion)
        products = [
            ('urban@fashion.com', 'Floral Summer Dress', 'Breezy cotton dress for summer', 1299.00, 'Women', 'S,M,L', 'https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=800&q=80'),
            ('urban@fashion.com', 'Classic Denim Jacket', 'Rugged blue denim', 2499.00, 'Men', 'M,L,XL', 'https://images.unsplash.com/photo-1576871337622-98d48d1cf531?w=800&q=80'),
            ('nike@brand.com', 'Air Max Sneakers', 'High performance running shoes', 8999.00, 'Men', '8,9,10', 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=800&q=80'),
            ('nike@brand.com', 'Yoga Leggings', 'Stretchable comfort wear', 1599.00, 'Women', 'S,M,L,XL', 'https://images.unsplash.com/photo-1506619216599-9d16d0903dfd?w=800&q=80'),
            ('urban@fashion.com', 'Kids Hoodie', 'Warm winter wear', 999.00, 'Kids', '2Y,4Y,6Y', 'https://images.unsplash.com/photo-1519238263496-63f82a0ef963?w=800&q=80')
        ]
        cursor.executemany("INSERT INTO products (seller_email, name, description, price, category, size_options, image_url) VALUES (%s, %s, %s, %s, %s, %s, %s)", products)
        
        conn.commit()  # Commit business data
        
        # Assign roles to users (after all data is committed)
        assign_role_to_user('satvik@example.com', 'Customer', 'Registered Customer', 'system')
        assign_role_to_user('rohit@example.com', 'Customer', 'Registered Customer', 'system')
        assign_role_to_user('premium@example.com', 'Customer', 'Premium Customer', 'system')
        assign_role_to_user('urban@fashion.com', 'Seller', 'Basic Seller', 'system')
        assign_role_to_user('nike@brand.com', 'Seller', 'Verified Seller', 'system')
        assign_role_to_user('premium@seller.com', 'Seller', 'Premium Seller', 'system')
        assign_role_to_user('rider@logistics.com', 'Delivery', 'Delivery Partner', 'system')
        assign_role_to_user('super@delivery.com', 'Delivery', 'Delivery Supervisor', 'system')
        assign_role_to_user('admin@vastra.com', 'Admin', 'Super Admin', 'system')

        # 5. Products (Fashion)
        products = [
            ('urban@fashion.com', 'Floral Summer Dress', 'Breezy cotton dress for summer', 1299.00, 'Women', 'S,M,L', 'https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=800&q=80'),
            ('urban@fashion.com', 'Classic Denim Jacket', 'Rugged blue denim', 2499.00, 'Men', 'M,L,XL', 'https://images.unsplash.com/photo-1576871337622-98d48d1cf531?w=800&q=80'),
            ('nike@brand.com', 'Air Max Sneakers', 'High performance running shoes', 8999.00, 'Men', '8,9,10', 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=800&q=80'),
            ('nike@brand.com', 'Yoga Leggings', 'Stretchable comfort wear', 1599.00, 'Women', 'S,M,L,XL', 'https://images.unsplash.com/photo-1506619216599-9d16d0903dfd?w=800&q=80'),
            ('urban@fashion.com', 'Kids Hoodie', 'Warm winter wear', 999.00, 'Kids', '2Y,4Y,6Y', 'https://images.unsplash.com/photo-1519238263496-63f82a0ef963?w=800&q=80')
        ]
        cursor.executemany("INSERT INTO products (seller_email, name, description, price, category, size_options, image_url) VALUES (%s, %s, %s, %s, %s, %s, %s)", products)
        
        conn.commit()
        print("✅ Database initialized successfully!")
    except Error as e:
        error_msg = f"Init Error: {e}"
        try:
            st.error(error_msg)
        except:
            print(error_msg)
    finally: 
        if conn:
            conn.close()

# ============ 4. DATA HELPERS ============
def find_user_type(email):
    """Find which table the user belongs to"""
    conn = get_connection()
    if not conn: return None
    
    try:
        cursor = conn.cursor(dictionary=True)
        
        # Check users table (Customer/Admin)
        cursor.execute("SELECT 'Customer' as user_type FROM users WHERE email=%s LIMIT 1", (email,))
        if cursor.fetchone():
            return "Customer"
        
        # Check sellers table
        cursor.execute("SELECT 'Seller' as user_type FROM sellers WHERE email=%s LIMIT 1", (email,))
        if cursor.fetchone():
            return "Seller"
        
        # Check delivery_partners table
        cursor.execute("SELECT 'Delivery' as user_type FROM delivery_partners WHERE email=%s LIMIT 1", (email,))
        if cursor.fetchone():
            return "Delivery"
        
        return None
    except Error:
        return None
    finally:
        if conn:
            conn.close()

def register_customer(full_name, email, phone, address):
    """Register a new customer in the database"""
    conn = get_connection()
    if not conn:
        st.error("❌ Cannot connect to database. Please check MySQL is running.")
        return False
    
    try:
        cursor = conn.cursor(dictionary=True)
        
        # Check if email already exists
        cursor.execute("SELECT email FROM users WHERE email=%s", (email,))
        if cursor.fetchone():
            st.error(f"❌ Email '{email}' is already registered. Please use a different email or login.")
            conn.close()
            return False
        
        # Check if email exists in other tables (sellers, delivery, etc.)
        cursor.execute("SELECT email FROM sellers WHERE email=%s", (email,))
        if cursor.fetchone():
            st.error(f"❌ Email '{email}' is already registered as a Seller. Please use a different email.")
            conn.close()
            return False
        
        cursor.execute("SELECT email FROM delivery_partners WHERE email=%s", (email,))
        if cursor.fetchone():
            st.error(f"❌ Email '{email}' is already registered as a Delivery Partner. Please use a different email.")
            conn.close()
            return False
        
        # Insert new customer
        cursor.execute("""
            INSERT INTO users (full_name, email, phone, address)
            VALUES (%s, %s, %s, %s)
        """, (full_name, email, phone, address))
        
        user_id = cursor.lastrowid
        conn.commit()
        
        # Assign default "Registered Customer" role
        role_assigned = assign_role_to_user(email, "Customer", "Registered Customer", assigned_by="system")
        
        if role_assigned:
            # Log registration in audit logs
            log_audit(email, 'user_registered', 'User', user_id, None, 
                     f"New customer registered: {full_name}")
            
            conn.close()
            return True
        else:
            # User created but role assignment failed - rollback?
            st.warning("⚠️ Account created but role assignment failed. Please contact administrator.")
            conn.close()
            return False
            
    except Error as e:
        st.error(f"❌ Registration failed: {e}")
        if conn:
            conn.close()
        return False

def check_login(email, role_type):
    """Check if user exists and get their role"""
    conn = get_connection()
    if not conn: 
        try:
            st.error("❌ Cannot connect to database. Please check MySQL is running.")
        except:
            print("❌ Cannot connect to database")
        return None
    
    try:
        cursor = conn.cursor(dictionary=True)
        table = "users" if role_type == "Customer" else "sellers" if role_type == "Seller" else "delivery_partners" if role_type == "Delivery" else "users"
        cursor.execute(f"SELECT * FROM {table} WHERE email=%s", (email,))
        user = cursor.fetchone()
        
        if not user:
            # Try to find which table the user actually belongs to
            actual_type = find_user_type(email)
            if actual_type:
                try:
                    st.warning(f"❌ User '{email}' is a **{actual_type}**, not a **{role_type}**. Please select '{actual_type}' as the role type.")
                except:
                    print(f"User '{email}' is a {actual_type}, not a {role_type}")
            else:
                try:
                    st.error(f"❌ User '{email}' not found in database. Please check the email address.")
                except:
                    print(f"User '{email}' not found")
            return None
        
        # User exists, check for role
        user_role = get_user_role(email, role_type)
        if not user_role:
            try:
                st.warning(f"⚠️ User '{email}' exists but has no active role assigned. Please contact administrator.")
            except:
                print(f"User '{email}' exists but has no role")
            return None
        
        return user_role
    except Error as e:
        try:
            st.error(f"Database error: {e}")
        except:
            print(f"Database error: {e}")
        return None
    finally:
        if conn:
            conn.close()

def fetch_products(category="All", user_email=None, user_type=None):
    """Fetch products with permission check"""
    if not has_permission(user_email, user_type, 'product.view'):
        return []
    
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    if category == "All":
        cursor.execute("SELECT * FROM products ORDER BY id DESC")
    else:
        cursor.execute("SELECT * FROM products WHERE category=%s ORDER BY id DESC", (category,))
    return cursor.fetchall()

def add_product(seller_email, name, description, price, category, size_options, image_url, user_email=None, user_type=None):
    """Add a new product with permission check"""
    if not has_permission(user_email, user_type, 'product.create'):
        st.error("You don't have permission to create products")
        return False
    
    conn = get_connection()
    if not conn:
        st.error("Database connection failed")
        return False
    
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO products (seller_email, name, description, price, category, size_options, image_url)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (seller_email, name, description, price, category, size_options, image_url))
        conn.commit()
        log_audit(user_email, 'product_created', 'Product', cursor.lastrowid, None, f"Product: {name}")
        conn.close()
        return True
    except Error as e:
        st.error(f"Error adding product: {e}")
        conn.close()
        return False

def update_customer_details(user_email, full_name, phone, address, user_type=None):
    """Update customer details in database"""
    if not has_permission(user_email, user_type, 'user.edit.own'):
        st.error("You don't have permission to edit your profile")
        return False
    
    conn = get_connection()
    if not conn:
        st.error("Database connection failed")
        return False
    
    try:
        cursor = conn.cursor(dictionary=True)
        # Get old values for audit
        cursor.execute("SELECT * FROM users WHERE email=%s", (user_email,))
        old_profile = cursor.fetchone()
        
        if not old_profile:
            st.error("User profile not found")
            conn.close()
            return False
        
        # Update profile
        cursor.execute("""
            UPDATE users 
            SET full_name=%s, phone=%s, address=%s 
            WHERE email=%s
        """, (full_name, phone, address, user_email))
        
        conn.commit()
        log_audit(user_email, 'profile_updated', 'User', old_profile['id'], 
                 f"Name: {old_profile['full_name']}, Phone: {old_profile['phone']}", 
                 f"Name: {full_name}, Phone: {phone}")
        conn.close()
        return True
    except Error as e:
        st.error(f"Error updating profile: {e}")
        conn.close()
        return False

def update_product(product_id, seller_email, name, description, price, category, size_options, image_url, user_email=None, user_type=None):
    """Update an existing product with permission check"""
    if not has_permission(user_email, user_type, 'product.edit.own'):
        st.error("You don't have permission to edit products")
        return False
    
    conn = get_connection()
    if not conn:
        st.error("Database connection failed")
        return False
    
    try:
        # Verify product belongs to seller
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM products WHERE id=%s AND seller_email=%s", (product_id, seller_email))
        product = cursor.fetchone()
        
        if not product:
            st.error("Product not found or you don't have permission to edit this product")
            conn.close()
            return False
        
        # Update product
        cursor.execute("""
            UPDATE products 
            SET name=%s, description=%s, price=%s, category=%s, size_options=%s, image_url=%s
            WHERE id=%s AND seller_email=%s
        """, (name, description, price, category, size_options, image_url, product_id, seller_email))
        
        conn.commit()
        log_audit(user_email, 'product_updated', 'Product', product_id, f"Old: {product['name']}", f"New: {name}")
        conn.close()
        return True
    except Error as e:
        st.error(f"Error updating product: {e}")
        conn.close()
        return False

def process_payment(order_id, customer_email, amount, payment_method, transaction_id=None):
    """Process payment and create payment record"""
    conn = get_connection()
    if not conn:
        return None
    
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO payments (order_id, customer_email, amount, payment_method, payment_status, transaction_id)
            VALUES (%s, %s, %s, %s, 'Completed', %s)
        """, (order_id, customer_email, amount, payment_method, transaction_id or f"TXN{int(time.time())}{random.randint(1000, 9999)}"))
        
        payment_id = cursor.lastrowid
        conn.commit()
        
        # Update order with payment_id
        cursor.execute("UPDATE orders SET payment_id=%s WHERE order_id=%s", (payment_id, order_id))
        conn.commit()
        
        log_audit(customer_email, 'payment_processed', 'Payment', payment_id, None, f"Amount: ₹{amount}, Method: {payment_method}")
        conn.close()
        return payment_id
    except Error as e:
        st.error(f"Payment processing error: {e}")
        conn.close()
        return None

def place_order(user_email, cart, address, payment_method="Credit Card", transaction_id=None):
    """Place order with payment processing"""
    if not has_permission(user_email, 'Customer', 'order.create'):
        st.error("You don't have permission to place orders")
        return False
    
    conn = get_connection()
    if not conn:
        st.error("Database connection failed")
        return False
    
    try:
        cursor = conn.cursor()
        total_amount = sum([item['price'] for item in cart])
        
        # Generate transaction ID if not provided
        if not transaction_id:
            transaction_id = f"TXN{int(time.time())}{random.randint(1000, 9999)}"
        
        # Create payment record first
        cursor.execute("""
            INSERT INTO payments (customer_email, amount, payment_method, payment_status, transaction_id)
            VALUES (%s, %s, %s, 'Completed', %s)
        """, (user_email, total_amount, payment_method, transaction_id))
        payment_id = cursor.lastrowid
        
        # Create orders with payment_id
        order_ids = []
        for item in cart:
            cursor.execute("""INSERT INTO orders (customer_email, seller_email, product_name, selected_size, quantity, total_price, address, payment_id, status) 
                              VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Placed')""", 
                           (user_email, item['seller'], item['name'], item['size'], 1, item['price'], address, payment_id))
            order_ids.append(cursor.lastrowid)
        
        # Update payment with first order_id (for reference)
        if order_ids:
            cursor.execute("UPDATE payments SET order_id=%s WHERE payment_id=%s", (order_ids[0], payment_id))
        
        conn.commit()
        log_audit(user_email, 'order_placed', 'Order', order_ids[0] if order_ids else None, None, f"Cart: {len(cart)} items, Payment: ₹{total_amount}, TXN: {transaction_id}")
        conn.close()
        return True
    except Error as e:
        st.error(f"Error placing order: {e}")
        if conn:
            conn.close()
        return False

def update_status(order_id, status, delivery_email=None, user_email=None, user_type=None):
    """Update order status with permission check"""
    conn = get_connection()
    if not conn:
        st.error("Database connection failed")
        return False
    
    try:
        cursor = conn.cursor(dictionary=True)
        
        # First, get the order to check ownership
        cursor.execute("SELECT * FROM orders WHERE order_id=%s", (order_id,))
        order = cursor.fetchone()
        
        if not order:
            st.error("Order not found")
            conn.close()
            return False
        
        # Check if user has permission or owns the order
        has_permission_to_update = False
        
        # Sellers can update their own orders
        if user_type == "Seller" and order.get('seller_email') == user_email:
            has_permission_to_update = True
        # Delivery partners can update assigned orders
        elif user_type == "Delivery" and (order.get('delivery_email') == user_email or order.get('status') == 'Shipped'):
            has_permission_to_update = True
        # Customers can cancel their own orders (if status is Placed)
        elif user_type == "Customer" and order.get('customer_email') == user_email and status == 'Cancelled':
            has_permission_to_update = True
        # Admins and others need explicit permission
        else:
            has_permission_to_update = has_permission(user_email, user_type, 'order.update.status')
        
        if not has_permission_to_update:
            st.error("You don't have permission to update this order status")
            conn.close()
            return False
        
        # Update the order
        if delivery_email:
            cursor.execute("UPDATE orders SET status=%s, delivery_email=%s WHERE order_id=%s", (status, delivery_email, order_id))
        else:
            cursor.execute("UPDATE orders SET status=%s WHERE order_id=%s", (status, order_id))
        
        cursor.execute("INSERT INTO order_logs (order_id, status) VALUES (%s, %s)", (order_id, status))
        conn.commit()
        log_audit(user_email, 'order_status_updated', 'Order', order_id, order.get('status'), status)
        conn.close()
        st.toast(f"Order Updated: {status}")
        time.sleep(0.5)
        st.rerun()
        return True
    except Error as e:
        st.error(f"Error updating order: {e}")
        if conn:
            conn.close()
        return False

def get_orders(email, role_type, user_email=None, user_type=None):
    """Get orders with permission check"""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    
    if role_type == "Customer":
        if not has_permission(user_email, user_type, 'order.view.own'):
            return []
        cursor.execute("""SELECT o.*, p.payment_method, p.transaction_id, p.payment_status 
                        FROM orders o 
                        LEFT JOIN payments p ON o.payment_id = p.payment_id 
                        WHERE o.customer_email=%s 
                        ORDER BY o.created_at DESC""", (email,))
    elif role_type == "Seller":
        if not has_permission(user_email, user_type, 'order.view.own'):
            return []
        cursor.execute("""SELECT o.*, p.payment_method, p.transaction_id, p.payment_status 
                        FROM orders o 
                        LEFT JOIN payments p ON o.payment_id = p.payment_id 
                        WHERE o.seller_email=%s 
                        ORDER BY o.created_at DESC""", (email,))
    elif role_type == "Delivery":
        if not has_permission(user_email, user_type, 'delivery.view.assigned'):
            return []
        cursor.execute("""SELECT o.*, p.payment_method, p.transaction_id, p.payment_status 
                        FROM orders o 
                        LEFT JOIN payments p ON o.payment_id = p.payment_id 
                        WHERE (o.status='Shipped') OR (o.delivery_email=%s) 
                        ORDER BY o.created_at DESC""", (email,))
    elif role_type == "Admin":
        if not has_permission(user_email, user_type, 'order.view.all'):
            return []
        cursor.execute("""SELECT o.*, p.payment_method, p.transaction_id, p.payment_status 
                        FROM orders o 
                        LEFT JOIN payments p ON o.payment_id = p.payment_id 
                        ORDER BY o.created_at DESC""")
    return cursor.fetchall()

# ============ 5. APP UI ============
def main():
    st.set_page_config(page_title="Vastra Fashion", page_icon="👗", layout="wide")
    
    # Init DB Once
    if "db_init" not in st.session_state:
        with st.spinner("Initializing database..."):
            try:
                init_db()
                st.session_state["db_init"] = True
                st.session_state["cart"] = []
                st.success("✅ Database initialized successfully!")
                time.sleep(1)  # Show success message briefly
            except Exception as e:
                st.error(f"❌ Database initialization failed: {e}")
                st.info("Please check your MySQL connection and try refreshing the page.")
                st.stop()

    # Custom CSS
    st.markdown("""
    <style>
        .stButton button { width: 100%; border-radius: 5px; }
        .product-card { border: 1px solid #ddd; padding: 10px; border-radius: 10px; }
        .role-badge { padding: 5px 10px; border-radius: 15px; font-size: 0.8em; }
        /* Fix product image sizing in New Arrivals */
        div[data-testid="stImage"] img {
            width: 100% !important;
            height: auto !important;
            min-height: 250px !important;
            max-height: 400px !important;
            object-fit: cover !important;
            border-radius: 8px;
            display: block !important;
        }
        /* Ensure product cards have proper spacing and minimum height */
        [data-testid="stVerticalBlock"] > [data-testid="element-container"] {
            min-height: 400px;
        }
        /* Fix image container sizing */
        [data-testid="stImage"] {
            width: 100% !important;
        }
    </style>
    """, unsafe_allow_html=True)

    # --- LOGIN / REGISTRATION ---
    if "user" not in st.session_state:
        c1, c2, c3 = st.columns([1,2,1])
        with c2:
            st.title("🛍️ Vastra Fashion")
            
            # Show test accounts info
            with st.expander("ℹ️ Test Accounts", expanded=False):
                st.markdown("""
                **Customer:**
                - `satvik@example.com` (Registered Customer)
                - `rohit@example.com` (Registered Customer)
                - `premium@example.com` (Premium Customer)
                
                **Seller:**
                - `urban@fashion.com` (Basic Seller)
                - `nike@brand.com` (Verified Seller)
                - `premium@seller.com` (Premium Seller)
                
                **Delivery:**
                - `rider@logistics.com` (Delivery Partner)
                - `super@delivery.com` (Delivery Supervisor)
                
                **Admin:**
                - `admin@vastra.com` (Super Admin)
                """)
            
            # Create tabs for Login and Registration
            tab1, tab2 = st.tabs(["🔐 Login", "📝 New Customer Registration"])
            
            # === LOGIN TAB ===
            with tab1:
                st.subheader("Login to Your Account")
                with st.form("login"):
                    email = st.text_input("Email", "satvik@example.com")
                    role_type = st.selectbox("Role Type", ["Customer", "Seller", "Delivery", "Admin"], 
                                             help="Select the type of account you want to log in as")
                    
                    # Auto-detect role type hint
                    if email and "@" in email:
                        detected_type = find_user_type(email)
                        if detected_type and detected_type != role_type:
                            st.info(f"💡 Tip: '{email}' is registered as a **{detected_type}**. Consider selecting '{detected_type}' as the role type.")
                    
                    if st.form_submit_button("Login", type="primary", use_container_width=True):
                        user_role = check_login(email, role_type)
                        if user_role:
                            st.session_state["user"] = email
                            st.session_state["role_type"] = role_type
                            st.session_state["role_name"] = user_role['role_name']
                            st.session_state["role_id"] = user_role['role_id']
                            st.success(f"✅ Logged in as {user_role['role_name']}!")
                            time.sleep(0.5)
                            st.rerun()
                        # Error message is already shown in check_login function
            
            # === REGISTRATION TAB ===
            with tab2:
                st.subheader("Create Your Account")
                st.info("👋 Welcome! Fill in the details below to create your customer account.")
                
                with st.form("register", clear_on_submit=True):
                    reg_name = st.text_input("Full Name *", placeholder="Enter your full name", 
                                            help="Your complete name as it should appear on orders")
                    reg_email = st.text_input("Email Address *", placeholder="your.email@example.com", 
                                            help="This will be your login email")
                    reg_phone = st.text_input("Phone Number *", placeholder="10-digit mobile number", 
                                            help="10-digit phone number for order updates")
                    reg_address = st.text_area("Delivery Address *", placeholder="Enter your complete delivery address", 
                                              height=100, help="Your default delivery address")
                    
                    st.markdown("---")
                    st.caption("By registering, you agree to our Terms & Conditions and Privacy Policy")
                    
                    if st.form_submit_button("🚀 Create Account", type="primary", use_container_width=True):
                        # Validation
                        if not all([reg_name, reg_email, reg_phone, reg_address]):
                            st.error("❌ Please fill in all required fields (*)")
                        elif "@" not in reg_email or "." not in reg_email.split("@")[1]:
                            st.error("❌ Please enter a valid email address")
                        elif len(reg_phone) < 10 or not reg_phone.isdigit():
                            st.error("❌ Please enter a valid 10-digit phone number")
                        elif len(reg_name.strip()) < 2:
                            st.error("❌ Please enter a valid name (at least 2 characters)")
                        elif len(reg_address.strip()) < 10:
                            st.error("❌ Please enter a complete delivery address (at least 10 characters)")
                        else:
                            # Register the customer
                            if register_customer(reg_name.strip(), reg_email.strip().lower(), reg_phone.strip(), reg_address.strip()):
                                st.success("✅ Account created successfully! You can now login.")
                                st.balloons()
                                st.info("💡 Switch to the 'Login' tab to access your account.")
                                time.sleep(2)
                                # Auto-switch to login tab (this will be handled by rerun)
                                st.rerun()

    # --- DASHBOARDS ---
    else:
        role_type = st.session_state["role_type"]
        role_name = st.session_state["role_name"]
        user = st.session_state["user"]
        
        with st.sidebar:
            st.title(f"Hello, {user.split('@')[0]}")
            st.markdown(f'<div class="role-badge" style="background-color: #4CAF50; color: white; display: inline-block;">{role_name}</div>', unsafe_allow_html=True)
            st.caption(role_type)
            if st.button("Logout"):
                del st.session_state["user"]
                st.rerun()

        # === CUSTOMER ===
        if role_type == "Customer":
            menu_options = ["Shop", "Cart", "My Orders", "Customer Details"]
            menu = st.sidebar.radio("Menu", menu_options)
            # Map "Customer Details" to "Profile" for internal processing
            if menu == "Customer Details":
                menu = "Profile"
            
            if menu == "Shop":
                if has_permission(user, role_type, 'product.view'):
                    st.subheader("New Arrivals 🌟")
                    cat = st.selectbox("Filter Category", ["All", "Men", "Women", "Kids"])
                    products = fetch_products(cat, user, role_type)
                    
                    cols = st.columns(4)
                    for i, p in enumerate(products):
                        with cols[i % 4]:
                            with st.container(border=True):
                                # Handle image display with proper sizing and fallback
                                image_url = p.get('image_url', '') or ''
                                if not image_url or image_url.strip() == "":
                                    image_url = "https://via.placeholder.com/400x500/cccccc/666666?text=No+Image"
                                
                                # Display image with proper sizing - fills the card width
                                try:
                                    st.image(image_url, use_container_width=True, caption="")
                                except Exception as e:
                                    # Fallback to placeholder if image fails to load
                                    try:
                                        st.image("https://via.placeholder.com/400x500/cccccc/666666?text=Image+Error", 
                                                use_container_width=True, caption="")
                                    except:
                                        st.write("🖼️ Image unavailable")
                                
                                st.write(f"**{p['name']}**")
                                st.caption(p['category'])
                                st.write(f"**₹{p['price']}**")
                                
                                sizes = p['size_options'].split(',')
                                size = st.selectbox("Size", sizes, key=f"s_{p['id']}")
                                
                                if st.button("Add to Bag", key=f"add_{p['id']}"):
                                    st.session_state["cart"].append({
                                        "name": p['name'], "price": p['price'], 
                                        "seller": p['seller_email'], "size": size
                                    })
                                    st.toast("Added to Bag!")
                else:
                    st.error("You don't have permission to view products")

            elif menu == "Cart":
                st.subheader("Shopping Bag 🛍️")
                if not st.session_state["cart"]:
                    st.info("Your bag is empty.")
                else:
                    cart_df = pd.DataFrame(st.session_state["cart"])
                    st.dataframe(cart_df[['name', 'size', 'price']], use_container_width=True)
                    
                    total_amount = cart_df['price'].sum()
                    st.divider()
                    
                    col1, col2 = st.columns(2)
                    with col1:
                        st.metric("Subtotal", f"₹{total_amount:.2f}")
                        st.metric("Total Amount", f"₹{total_amount:.2f}", help="Including all charges")
                    
                    with col2:
                        st.write("")
                        st.write("")
                    
                    st.divider()
                    st.subheader("💳 Payment & Delivery")
                    
                    # Get user's saved address from database
                    conn_addr = get_connection()
                    saved_address = "Flat 101, Mumbai"  # Default
                    if conn_addr:
                        cursor_addr = conn_addr.cursor(dictionary=True)
                        cursor_addr.execute("SELECT address FROM users WHERE email=%s", (user,))
                        user_data = cursor_addr.fetchone()
                        if user_data and user_data.get('address'):
                            saved_address = user_data['address']
                        conn_addr.close()
                    
                    col_addr1, col_addr2 = st.columns([3, 1])
                    with col_addr1:
                        addr = st.text_input("Delivery Address *", saved_address, help="Enter your complete delivery address")
                    with col_addr2:
                        st.write("")
                        st.write("")
                        if st.button("📝 Update in Profile", help="Update your default address in Customer Details"):
                            st.info("Go to 'Customer Details' menu to update your default address")
                    
                    payment_method = st.selectbox("Payment Method *", 
                                                  ["Credit Card", "Debit Card", "UPI", "Net Banking", "Cash on Delivery"],
                                                  help="Select your preferred payment method")
                    
                    # Payment details based on method
                    if payment_method in ["Credit Card", "Debit Card"]:
                        col_card1, col_card2 = st.columns(2)
                        with col_card1:
                            card_number = st.text_input("Card Number", placeholder="1234 5678 9012 3456", max_chars=19)
                        with col_card2:
                            card_cvv = st.text_input("CVV", placeholder="123", max_chars=3, type="password")
                        
                        col_exp1, col_exp2 = st.columns(2)
                        with col_exp1:
                            card_exp_month = st.selectbox("Expiry Month", range(1, 13), format_func=lambda x: f"{x:02d}")
                        with col_exp2:
                            card_exp_year = st.selectbox("Expiry Year", range(2024, 2035))
                    
                    elif payment_method == "UPI":
                        upi_id = st.text_input("UPI ID", placeholder="yourname@paytm")
                    
                    elif payment_method == "Net Banking":
                        bank = st.selectbox("Select Bank", ["State Bank of India", "HDFC Bank", "ICICI Bank", "Axis Bank", "Kotak Mahindra Bank"])
                    
                    elif payment_method == "Cash on Delivery":
                        st.info("💰 You will pay cash when the order is delivered")
                    
                    st.divider()
                    
                    if st.button("💳 Proceed to Payment", type="primary", use_container_width=True):
                        if not addr or addr.strip() == "":
                            st.error("Please enter a delivery address")
                        else:
                            # Validate payment details
                            payment_valid = True
                            if payment_method in ["Credit Card", "Debit Card"]:
                                if not card_number or len(card_number.replace(" ", "")) < 16:
                                    st.error("Please enter a valid card number")
                                    payment_valid = False
                                if not card_cvv or len(card_cvv) < 3:
                                    st.error("Please enter a valid CVV")
                                    payment_valid = False
                            elif payment_method == "UPI":
                                if not upi_id or "@" not in upi_id:
                                    st.error("Please enter a valid UPI ID")
                                    payment_valid = False
                            
                            if payment_valid:
                                # Process payment and place order
                                with st.spinner("Processing payment..."):
                                    time.sleep(1)  # Simulate payment processing
                                    
                                    transaction_id = f"TXN{int(time.time())}{random.randint(1000, 9999)}"
                                    
                                    if place_order(user, st.session_state["cart"], addr, payment_method, transaction_id):
                                        st.success(f"✅ Payment Successful! Transaction ID: {transaction_id}")
                                        st.balloons()
                                        
                                        # Show payment summary
                                        st.info(f"""
                                        **Payment Summary:**
                                        - Amount: ₹{total_amount:.2f}
                                        - Method: {payment_method}
                                        - Transaction ID: {transaction_id}
                                        - Status: Completed
                                        """)
                                        
                                        st.session_state["cart"] = []
                                        time.sleep(2)
                                        st.rerun()
                                    else:
                                        st.error("Payment failed. Please try again.")

            elif menu == "My Orders":
                if has_permission(user, role_type, 'order.view.own'):
                    st.subheader("Order History")
                    orders = get_orders(user, role_type, user, role_type)
                    
                    if not orders:
                        st.info("You haven't placed any orders yet.")
                    else:
                        for o in orders:
                            with st.container(border=True):
                                c1, c2, c3 = st.columns([2,1,1])
                                c1.write(f"**{o['product_name']}** (Size: {o['selected_size']})")
                                c1.caption(f"Sold by: {o['seller_email']}")
                                
                                # Show payment info if available
                                if o.get('payment_method'):
                                    payment_status_icon = "✅" if o.get('payment_status') == 'Completed' else "⏳"
                                    c1.caption(f"{payment_status_icon} Paid via {o['payment_method']}")
                                    if o.get('transaction_id'):
                                        c1.caption(f"Transaction ID: {o['transaction_id']}")
                                
                                c2.write(f"₹{o['total_price']}")
                                
                                color = "orange" if o['status']=="Placed" else "blue" if o['status']=="Shipped" else "green"
                                c3.markdown(f"<span style='color:{color}'><b>{o['status']}</b></span>", unsafe_allow_html=True)
                                st.progress(20 if o['status']=="Placed" else 50 if o['status']=="Packed" else 80 if o['status']=="Shipped" else 100)
                else:
                    st.error("You don't have permission to view orders")

            elif menu == "Profile":
                st.subheader("👤 Customer Details")
                
                if has_permission(user, role_type, 'user.view.own'):
                    conn = get_connection()
                    cursor = conn.cursor(dictionary=True)
                    cursor.execute("SELECT * FROM users WHERE email=%s", (user,))
                    profile = cursor.fetchone()
                    
                    if not profile:
                        st.error("Profile not found")
                        conn.close()
                    else:
                        # Initialize edit mode in session state
                        if "editing_profile" not in st.session_state:
                            st.session_state["editing_profile"] = False
                        
                        # Display or Edit mode
                        if not st.session_state["editing_profile"]:
                            # View Mode
                            st.info("Click 'Edit Profile' to update your details")
                            
                            col1, col2 = st.columns([2, 1])
                            
                            with col1:
                                st.markdown("### Personal Information")
                                with st.container(border=True):
                                    st.write(f"**Full Name:** {profile['full_name']}")
                                    st.write(f"**Email:** {profile['email']}")
                                    st.write(f"**Phone:** {profile['phone']}")
                                    st.write(f"**Default Address:** {profile['address']}")
                                
                                st.markdown("### Account Information")
                                with st.container(border=True):
                                    st.write(f"**Account Type:** {role_name}")
                                    st.write(f"**Member Since:** Registered Customer")
                                    
                                    # Get order statistics
                                    cursor.execute("SELECT COUNT(*) as total_orders, SUM(total_price) as total_spent FROM orders WHERE customer_email=%s", (user,))
                                    stats = cursor.fetchone()
                                    if stats:
                                        st.write(f"**Total Orders:** {stats['total_orders'] or 0}")
                                        st.write(f"**Total Spent:** ₹{stats['total_spent'] or 0:.2f}")
                            
                            with col2:
                                if st.button("✏️ Edit Profile", type="primary", use_container_width=True):
                                    st.session_state["editing_profile"] = True
                                    st.rerun()
                                
                                if st.button("📋 View Order History", use_container_width=True):
                                    # This will be handled by the menu radio button
                                    pass
                        else:
                            # Edit Mode
                            st.markdown("### Edit Customer Details")
                            
                            with st.form("edit_profile_form", clear_on_submit=False):
                                edit_name = st.text_input("Full Name *", value=profile['full_name'])
                                edit_email = st.text_input("Email *", value=profile['email'], disabled=True, 
                                                          help="Email cannot be changed")
                                edit_phone = st.text_input("Phone Number *", value=profile['phone'], 
                                                        placeholder="10-digit phone number")
                                edit_address = st.text_area("Default Delivery Address *", value=profile['address'], 
                                                           height=100, placeholder="Enter your complete address")
                                
                                col_btn1, col_btn2 = st.columns(2)
                                
                                with col_btn1:
                                    save_btn = st.form_submit_button("💾 Save Changes", type="primary", use_container_width=True)
                                with col_btn2:
                                    cancel_btn = st.form_submit_button("❌ Cancel", use_container_width=True)
                                
                                if save_btn:
                                    # Validation
                                    if not all([edit_name, edit_phone, edit_address]):
                                        st.error("Please fill in all required fields (*)")
                                    elif len(edit_phone) < 10:
                                        st.error("Please enter a valid 10-digit phone number")
                                    else:
                                        # Update profile using dedicated function
                                        if update_customer_details(user, edit_name, edit_phone, edit_address, role_type):
                                            st.success("✅ Profile updated successfully!")
                                            st.session_state["editing_profile"] = False
                                            time.sleep(1)
                                            st.rerun()
                                
                                if cancel_btn:
                                    st.session_state["editing_profile"] = False
                                    st.rerun()
                    
                    conn.close()
                else:
                    st.error("You don't have permission to view your profile")

        # === SELLER ===
        elif role_type == "Seller":
            menu = st.sidebar.radio("Menu", ["Dashboard", "Add Product", "Products", "Orders", "Analytics"])
            
            if menu == "Dashboard":
                st.title("🏭 Brand Dashboard")
                orders = get_orders(user, role_type, user, role_type)
                pending = len([o for o in orders if o['status'] == 'Placed'])
                st.metric("Pending Orders", pending)
                
                st.divider()
                st.subheader("Manage Orders")
                for o in orders:
                    if o['status'] not in ['Delivered', 'Out for Delivery']:
                        with st.container(border=True):
                            c1, c2, c3 = st.columns([3, 1, 1])
                            c1.write(f"**{o['product_name']}** (Size: {o['selected_size']})")
                            c1.write(f"Address: {o['address']}")
                            c2.info(o['status'])
                            
                            if o['status'] == 'Placed':
                                if c3.button("📦 Pack Order", key=f"pack_{o['order_id']}"):
                                    update_status(o['order_id'], "Packed", None, user, role_type)
                            elif o['status'] == 'Packed':
                                if c3.button("🚚 Ship Order", key=f"ship_{o['order_id']}"):
                                    update_status(o['order_id'], "Shipped", None, user, role_type)
                            else:
                                c3.success("In Transit")
            
            elif menu == "Add Product":
                st.subheader("➕ Add New Product")
                st.info("Products added here will appear directly on the customer shop page.")
                
                if has_permission(user, role_type, 'product.create'):
                    with st.form("add_product_form", clear_on_submit=True):
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            product_name = st.text_input("Product Name *", placeholder="e.g., Summer T-Shirt")
                            product_category = st.selectbox("Category *", ["Men", "Women", "Kids"])
                            product_price = st.number_input("Price (₹) *", min_value=0.0, step=0.01, format="%.2f")
                        
                        with col2:
                            product_description = st.text_area("Description *", placeholder="Describe your product...", height=100)
                            size_options_input = st.text_input("Size Options *", placeholder="e.g., S,M,L,XL or 8,9,10", 
                                                           help="Enter sizes separated by commas")
                            product_image_url = st.text_input("Image URL (Optional)", placeholder="https://images.unsplash.com/...", 
                                                             help="Leave empty to use a default placeholder image")
                        
                        submitted = st.form_submit_button("Add Product", type="primary", use_container_width=True)
                        
                        if submitted:
                            # Validation
                            if not all([product_name, product_description, product_price, size_options_input]):
                                st.error("Please fill in all required fields (*)")
                            elif product_price <= 0:
                                st.error("Price must be greater than 0")
                            else:
                                # Clean size options (remove spaces, ensure proper format)
                                size_options_clean = ','.join([s.strip() for s in size_options_input.split(',')])
                                
                                # Use default placeholder image if URL is not provided
                                if not product_image_url or product_image_url.strip() == "":
                                    product_image_url = "https://via.placeholder.com/400x400?text=No+Image"
                                
                                if add_product(user, product_name, product_description, product_price, 
                                             product_category, size_options_clean, product_image_url, user, role_type):
                                    st.success(f"✅ Product '{product_name}' added successfully! It will now appear on the customer shop page.")
                                    st.balloons()
                                    time.sleep(1)
                                    st.rerun()
                else:
                    st.error("You don't have permission to create products. Please contact an administrator.")
            
            elif menu == "Products":
                st.subheader("My Products")
                if has_permission(user, role_type, 'product.view'):
                    # Initialize edit state
                    if "editing_product_id" not in st.session_state:
                        st.session_state["editing_product_id"] = None
                    
                    conn = get_connection()
                    cursor = conn.cursor(dictionary=True)
                    cursor.execute("SELECT * FROM products WHERE seller_email=%s ORDER BY id DESC", (user,))
                    products = cursor.fetchall()
                    
                    if not products:
                        st.info("You haven't added any products yet. Go to 'Add Product' to create your first product!")
                    else:
                        st.metric("Total Products", len(products))
                        
                        # Show edit form if a product is being edited
                        if st.session_state["editing_product_id"]:
                            product_to_edit = next((p for p in products if p['id'] == st.session_state["editing_product_id"]), None)
                            
                            if product_to_edit:
                                st.divider()
                                st.subheader(f"✏️ Edit Product: {product_to_edit['name']}")
                                
                                with st.form("edit_product_form", clear_on_submit=False):
                                    col1, col2 = st.columns(2)
                                    
                                    with col1:
                                        edit_name = st.text_input("Product Name *", value=product_to_edit['name'])
                                        edit_category = st.selectbox("Category *", ["Men", "Women", "Kids"], 
                                                                   index=["Men", "Women", "Kids"].index(product_to_edit['category']) if product_to_edit['category'] in ["Men", "Women", "Kids"] else 0)
                                        edit_price = st.number_input("Price (₹) *", min_value=0.0, step=0.01, format="%.2f", value=float(product_to_edit['price']))
                                    
                                    with col2:
                                        edit_description = st.text_area("Description *", value=product_to_edit['description'], height=100)
                                        edit_size_options = st.text_input("Size Options *", value=product_to_edit['size_options'], 
                                                                        placeholder="e.g., S,M,L,XL")
                                        edit_image_url = st.text_input("Image URL (Optional)", value=product_to_edit['image_url'] if product_to_edit['image_url'] else "", 
                                                                     placeholder="https://images.unsplash.com/...")
                                    
                                    col_btn1, col_btn2, col_btn3 = st.columns([1, 1, 2])
                                    
                                    with col_btn1:
                                        save_btn = st.form_submit_button("💾 Save Changes", type="primary", use_container_width=True)
                                    with col_btn2:
                                        cancel_btn = st.form_submit_button("❌ Cancel", use_container_width=True)
                                    
                                    if save_btn:
                                        # Validation
                                        if not all([edit_name, edit_description, edit_price, edit_size_options]):
                                            st.error("Please fill in all required fields (*)")
                                        elif edit_price <= 0:
                                            st.error("Price must be greater than 0")
                                        else:
                                            # Clean size options
                                            size_options_clean = ','.join([s.strip() for s in edit_size_options.split(',')])
                                            
                                            # Use default placeholder if URL is empty
                                            if not edit_image_url or edit_image_url.strip() == "":
                                                edit_image_url = "https://via.placeholder.com/400x400?text=No+Image"
                                            
                                            if update_product(st.session_state["editing_product_id"], user, edit_name, edit_description, 
                                                            edit_price, edit_category, size_options_clean, edit_image_url, user, role_type):
                                                st.success(f"✅ Product '{edit_name}' updated successfully!")
                                                st.session_state["editing_product_id"] = None
                                                time.sleep(1)
                                                st.rerun()
                                    
                                    if cancel_btn:
                                        st.session_state["editing_product_id"] = None
                                        st.rerun()
                                
                                st.divider()
                        
                        # Display products list
                        for p in products:
                            with st.container(border=True):
                                col1, col2, col3 = st.columns([1, 3, 1])
                                with col1:
                                    st.image(p['image_url'], width=150)
                                with col2:
                                    st.write(f"**{p['name']}**")
                                    st.caption(f"Category: {p['category']} | Size Options: {p['size_options']}")
                                    st.write(f"**₹{p['price']}**")
                                    st.text(p['description'])
                                    st.caption(f"📊 Database ID: {p['id']}")
                                with col3:
                                    if has_permission(user, role_type, 'product.edit.own'):
                                        if st.button("✏️ Edit", key=f"edit_{p['id']}"):
                                            st.session_state["editing_product_id"] = p['id']
                                            st.rerun()
                                    st.caption(f"ID: {p['id']}")
                    conn.close()
            
            elif menu == "Analytics":
                if has_permission(user, role_type, 'analytics.view.own'):
                    st.subheader("Sales Analytics")
                    orders = get_orders(user, role_type, user, role_type)
                    total_revenue = sum([o['total_price'] for o in orders])
                    st.metric("Total Revenue", f"₹{total_revenue:.2f}")
                    st.metric("Total Orders", len(orders))
                else:
                    st.error("You don't have permission to view analytics")

        # === DELIVERY ===
        elif role_type == "Delivery":
            st.title("🚚 Logistics Dashboard")
            orders = get_orders(user, role_type, user, role_type)
            
            for o in orders:
                if o['status'] in ['Shipped', 'Out for Delivery']:
                    with st.container(border=True):
                        c1, c2 = st.columns([3, 1])
                        c1.write(f"**Order #{o['order_id']}**")
                        c1.write(f"Drop: {o['address']}")
                        
                        if o['status'] == 'Shipped':
                            st.info("Package ready at Warehouse.")
                            if c2.button("Pickup", key=f"pick_{o['order_id']}"):
                                update_status(o['order_id'], "Out for Delivery", user, user, role_type)
                        elif o['status'] == 'Out for Delivery':
                            st.warning("You are delivering this.")
                            if c2.button("Mark Delivered", key=f"del_{o['order_id']}"):
                                update_status(o['order_id'], "Delivered", None, user, role_type)

        # === ADMIN ===
        elif role_type == "Admin":
            menu = st.sidebar.radio("Menu", ["Dashboard", "Users", "Orders", "Payments", "Sellers", "System", "Audit Logs"])
            
            if menu == "Dashboard":
                st.title("🔐 Admin Dashboard")
                st.write(f"**Role:** {role_name}")
                
                # Show metrics based on permissions
                if has_permission(user, role_type, 'order.view.all'):
                    conn = get_connection()
                    cursor = conn.cursor()
                    cursor.execute("SELECT COUNT(*) FROM orders")
                    total_orders = cursor.fetchone()[0]
                    st.metric("Total Orders", total_orders)
                    conn.close()
            
            elif menu == "Users":
                if has_permission(user, role_type, 'user.view.other'):
                    st.subheader("User Management")
                    conn = get_connection()
                    cursor = conn.cursor(dictionary=True)
                    cursor.execute("SELECT * FROM users LIMIT 20")
                    users = cursor.fetchall()
                    st.dataframe(users)
                    conn.close()
                else:
                    st.error("You don't have permission to view users")
            
            elif menu == "Orders":
                if has_permission(user, role_type, 'order.view.all'):
                    st.subheader("All Orders")
                    orders = get_orders(None, role_type, user, role_type)
                    if orders:
                        st.dataframe(orders, use_container_width=True)
                    else:
                        st.info("No orders found")
                else:
                    st.error("You don't have permission to view all orders")
            
            elif menu == "Payments":
                if has_permission(user, role_type, 'analytics.view.financial'):
                    st.subheader("💳 Payment Management")
                    
                    conn = get_connection()
                    if conn:
                        cursor = conn.cursor(dictionary=True)
                        
                        # Payment Statistics
                        col1, col2, col3, col4 = st.columns(4)
                        cursor.execute("SELECT COUNT(*) as count FROM payments")
                        total_payments = cursor.fetchone()['count']
                        col1.metric("Total Payments", total_payments)
                        
                        cursor.execute("SELECT SUM(amount) as total FROM payments WHERE payment_status='Completed'")
                        total_revenue = cursor.fetchone()['total'] or 0
                        col2.metric("Total Revenue", f"₹{total_revenue:.2f}")
                        
                        cursor.execute("SELECT COUNT(*) as count FROM payments WHERE payment_status='Completed'")
                        completed = cursor.fetchone()['count']
                        col3.metric("Completed", completed)
                        
                        cursor.execute("SELECT COUNT(*) as count FROM payments WHERE payment_status='Failed'")
                        failed = cursor.fetchone()['count']
                        col4.metric("Failed", failed)
                        
                        st.divider()
                        
                        # Payment List
                        cursor.execute("""
                            SELECT 
                                p.payment_id,
                                p.transaction_id,
                                p.customer_email,
                                p.amount,
                                p.payment_method,
                                p.payment_status,
                                p.payment_date,
                                o.order_id,
                                o.product_name
                            FROM payments p
                            LEFT JOIN orders o ON p.payment_id = o.payment_id
                            ORDER BY p.payment_date DESC
                            LIMIT 100
                        """)
                        payments = cursor.fetchall()
                        
                        if payments:
                            st.subheader("Recent Payments")
                            st.dataframe(payments, use_container_width=True)
                        else:
                            st.info("No payments found")
                        
                        conn.close()
                else:
                    st.error("You don't have permission to view payments")
            
            elif menu == "Audit Logs":
                if has_permission(user, role_type, 'system.audit'):
                    st.subheader("Audit Logs")
                    conn = get_connection()
                    cursor = conn.cursor(dictionary=True)
                    cursor.execute("SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 50")
                    logs = cursor.fetchall()
                    st.dataframe(logs)
                    conn.close()
                else:
                    st.error("You don't have permission to view audit logs")

if __name__ == "__main__":
    main()
