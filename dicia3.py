import streamlit as st
import mysql.connector
from mysql.connector import Error
import pandas as pd
import time
import random
import json
import hashlib
import os
from dotenv import load_dotenv
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
import bcrypt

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
            _ensure_database_selected(conn, db_name)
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
                port=db_port,
                autocommit=False
            )
            _ensure_database_selected(conn, db_name)
            return conn
        except Error as e:
            if e.errno == 1049:  # Database doesn't exist
                create_database(password, db_host, db_user, db_port, db_name)
                # Try again after creating database
                try:
                    conn = mysql.connector.connect(
                        host=db_host,
                        user=db_user,
                        password=password,
                        database=db_name,
                        port=db_port,
                        autocommit=False
                    )
                    _ensure_database_selected(conn, db_name)
                    return conn
                except:
                    continue
            elif e.errno == 1045:  # Access denied - wrong password
                continue  # Try next password
            else:
                if password == passwords_to_try[-1]:  # Last password attempt
                    return None
                continue
    
    return None


def _ensure_database_selected(conn, db_name):
    """Ensure the connection's default database is set (fixes 'No database selected' errors)."""
    if not conn or not db_name:
        return
    try:
        cur = conn.cursor()
        cur.execute("USE `{}`".format(db_name.replace("`", "``")))
        cur.close()
    except Exception:
        pass


def create_database(password="", host="localhost", user="root", port=3306, db_name="vastra"):
    """Create database if it doesn't exist"""
    try:
        conn = mysql.connector.connect(host=host, user=user, password=password, port=port)
        cursor = conn.cursor()
        safe_name = db_name.replace("`", "``")
        cursor.execute("CREATE DATABASE IF NOT EXISTS `{}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci".format(safe_name))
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
        CREATE TABLE IF NOT EXISTS roles (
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
        CREATE TABLE IF NOT EXISTS permissions (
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
        CREATE TABLE IF NOT EXISTS role_permissions (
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
        CREATE TABLE IF NOT EXISTS user_roles (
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
        CREATE TABLE IF NOT EXISTS audit_logs (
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
            """CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY, full_name VARCHAR(100), email VARCHAR(100) UNIQUE, phone VARCHAR(20), address TEXT, password VARCHAR(255) DEFAULT NULL)""",
            """CREATE TABLE IF NOT EXISTS sellers (
                id INT AUTO_INCREMENT PRIMARY KEY, brand_name VARCHAR(100), email VARCHAR(100) UNIQUE, phone VARCHAR(20), warehouse_addr TEXT)""",
            """CREATE TABLE IF NOT EXISTS delivery_partners (
                id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(100), email VARCHAR(100) UNIQUE, phone VARCHAR(20), vehicle_no VARCHAR(20), status VARCHAR(20) DEFAULT 'Available')""",
            """CREATE TABLE IF NOT EXISTS products (
                id INT AUTO_INCREMENT PRIMARY KEY, seller_email VARCHAR(100), name VARCHAR(100), description TEXT, price DECIMAL(10, 2), 
                category VARCHAR(50), size_options VARCHAR(50), image_url VARCHAR(255))""",
            """CREATE TABLE IF NOT EXISTS payments (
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
            """CREATE TABLE IF NOT EXISTS orders (
                order_id INT AUTO_INCREMENT PRIMARY KEY, customer_email VARCHAR(100), seller_email VARCHAR(100), delivery_email VARCHAR(100) DEFAULT NULL,
                product_name VARCHAR(100), selected_size VARCHAR(10), quantity INT, total_price DECIMAL(10, 2), address TEXT, 
                payment_id INT DEFAULT NULL, status VARCHAR(50) DEFAULT 'Placed', created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_payment_id (payment_id)
            )""",
            """CREATE TABLE IF NOT EXISTS order_logs (id INT AUTO_INCREMENT PRIMARY KEY, order_id INT, status VARCHAR(50), updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""",
            """CREATE TABLE IF NOT EXISTS system_config (
                id INT AUTO_INCREMENT PRIMARY KEY,
                config_key VARCHAR(100) UNIQUE NOT NULL,
                config_value TEXT,
                config_type VARCHAR(50) DEFAULT 'string',
                category VARCHAR(50) DEFAULT 'general',
                description TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                updated_by VARCHAR(100)
            )"""
        ]
        for t in tables: cursor.execute(t)
        
        # Initialize default system configuration
        default_configs = [
            ('platform_name', 'Vastra Fashion', 'string', 'platform', 'Platform name displayed to users'),
            ('platform_email', 'admin@vastra.com', 'string', 'platform', 'Platform contact email'),
            ('platform_phone', '1111111111', 'string', 'platform', 'Platform contact phone'),
            ('order_auto_cancel_hours', '48', 'number', 'orders', 'Hours after which unpaid orders are auto-cancelled'),
            ('default_delivery_days', '5', 'number', 'orders', 'Default delivery timeframe in days'),
            ('seller_commission_rate', '10', 'number', 'payments', 'Default seller commission percentage'),
            ('tax_rate', '18', 'number', 'payments', 'Default tax rate percentage'),
            ('maintenance_mode', 'false', 'boolean', 'system', 'Enable/disable maintenance mode'),
            ('min_order_amount', '500', 'number', 'orders', 'Minimum order amount in INR'),
            ('max_order_amount', '100000', 'number', 'orders', 'Maximum order amount in INR'),
            ('email_notifications_enabled', 'true', 'boolean', 'notifications', 'Enable email notifications'),
            ('sms_notifications_enabled', 'false', 'boolean', 'notifications', 'Enable SMS notifications'),
            # Proof-of-Delivery (OTP)
            ('pod_otp_ttl_minutes', '1440', 'number', 'delivery', 'OTP validity in minutes for proof of delivery'),
            ('pod_max_attempts', '5', 'number', 'delivery', 'Max failed OTP attempts before escalation'),
            ('pod_auto_rto_on_max_attempts', 'true', 'boolean', 'delivery', 'Auto-initiate RTO after max failed OTP attempts (delivery-safe)'),
        ]
        cursor.executemany("""
            INSERT INTO system_config (config_key, config_value, config_type, category, description)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE config_value=VALUES(config_value)
        """, default_configs)

        # Add password column if it doesn't exist (for existing databases)
        try:
            cursor.execute("ALTER TABLE users ADD COLUMN password VARCHAR(255) DEFAULT NULL")
        except Error:
            pass  # Column already exists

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

        # 5. Products (Fashion) - 50+ Products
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

        # Set default passwords for test accounts
        set_default_test_passwords()
        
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

def register_customer(full_name, email, phone, address, password=None):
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
        
        # Hash password if provided
        hashed_password = None
        if password:
            hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        # Insert new customer
        cursor.execute("""
            INSERT INTO users (full_name, email, phone, address, password)
            VALUES (%s, %s, %s, %s, %s)
        """, (full_name, email, phone, address, hashed_password))
        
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

def register_seller(brand_name, email, phone, warehouse_addr):
    """Register a new seller in the database"""
    conn = get_connection()
    if not conn:
        st.error("❌ Cannot connect to database. Please check MySQL is running.")
        return False
    
    try:
        cursor = conn.cursor(dictionary=True)
        
        # Check if email already exists
        cursor.execute("SELECT email FROM sellers WHERE email=%s", (email,))
        if cursor.fetchone():
            st.error(f"❌ Email '{email}' is already registered as a Seller. Please use a different email or login.")
            conn.close()
            return False
        
        # Check if email exists in other tables (users, delivery, etc.)
        cursor.execute("SELECT email FROM users WHERE email=%s", (email,))
        if cursor.fetchone():
            st.error(f"❌ Email '{email}' is already registered as a Customer. Please use a different email.")
            conn.close()
            return False
        
        cursor.execute("SELECT email FROM delivery_partners WHERE email=%s", (email,))
        if cursor.fetchone():
            st.error(f"❌ Email '{email}' is already registered as a Delivery Partner. Please use a different email.")
            conn.close()
            return False
        
        # Insert new seller
        cursor.execute("""
            INSERT INTO sellers (brand_name, email, phone, warehouse_addr)
            VALUES (%s, %s, %s, %s)
        """, (brand_name, email, phone, warehouse_addr))
        
        seller_id = cursor.lastrowid
        conn.commit()
        
        # Assign default "Basic Seller" role
        role_assigned = assign_role_to_user(email, "Seller", "Basic Seller", assigned_by="system")
        
        if role_assigned:
            # Log registration in audit logs
            log_audit(email, 'seller_registered', 'Seller', seller_id, None, 
                     f"New seller registered: {brand_name}")
            
            conn.close()
            return True
        else:
            # Seller created but role assignment failed
            st.warning("⚠️ Account created but role assignment failed. Please contact administrator.")
            conn.close()
            return False
            
    except Error as e:
        st.error(f"❌ Registration failed: {e}")
        if conn:
            conn.close()
        return False

def register_delivery(name, email, phone, vehicle_no):
    """Register a new delivery partner in the database"""
    conn = get_connection()
    if not conn:
        st.error("❌ Cannot connect to database. Please check MySQL is running.")
        return False
    
    try:
        cursor = conn.cursor(dictionary=True)
        
        # Check if email already exists
        cursor.execute("SELECT email FROM delivery_partners WHERE email=%s", (email,))
        if cursor.fetchone():
            st.error(f"❌ Email '{email}' is already registered as a Delivery Partner. Please use a different email or login.")
            conn.close()
            return False
        
        # Check if email exists in other tables (users, sellers, etc.)
        cursor.execute("SELECT email FROM users WHERE email=%s", (email,))
        if cursor.fetchone():
            st.error(f"❌ Email '{email}' is already registered as a Customer. Please use a different email.")
            conn.close()
            return False
        
        cursor.execute("SELECT email FROM sellers WHERE email=%s", (email,))
        if cursor.fetchone():
            st.error(f"❌ Email '{email}' is already registered as a Seller. Please use a different email.")
            conn.close()
            return False
        
        # Insert new delivery partner
        cursor.execute("""
            INSERT INTO delivery_partners (name, email, phone, vehicle_no, status)
            VALUES (%s, %s, %s, %s, 'Available')
        """, (name, email, phone, vehicle_no))
        
        delivery_id = cursor.lastrowid
        conn.commit()
        
        # Assign default "Delivery Partner" role
        role_assigned = assign_role_to_user(email, "Delivery", "Delivery Partner", assigned_by="system")
        
        if role_assigned:
            # Log registration in audit logs
            log_audit(email, 'delivery_registered', 'Delivery', delivery_id, None, 
                     f"New delivery partner registered: {name}")
            
            conn.close()
            return True
        else:
            # Delivery partner created but role assignment failed
            st.warning("⚠️ Account created but role assignment failed. Please contact administrator.")
            conn.close()
            return False
            
    except Error as e:
        st.error(f"❌ Registration failed: {e}")
        if conn:
            conn.close()
        return False

def check_login(email, role_type, password=None):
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
        
        # For customers, verify password if provided
        if role_type == "Customer" and password:
            if not user.get('password'):
                try:
                    st.error("❌ Password not set for this account. Please contact administrator or use password reset.")
                except:
                    print("Password not set")
                return None
            
            # Verify password
            if not bcrypt.checkpw(password.encode('utf-8'), user['password'].encode('utf-8')):
                try:
                    st.error("❌ Incorrect password. Please try again.")
                except:
                    print("Incorrect password")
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

def fetch_products_with_total(
    category="All",
    user_email=None,
    user_type=None,
    search=None,
    seller_emails=None,
    price_min=None,
    price_max=None,
    sort: str = "Newest",
    limit=None,
    offset=None,
):
    """Fetch products + total count with filters (safe defaults for existing callers)."""
    if not has_permission(user_email, user_type, 'product.view'):
        return [], 0

    conn = get_connection()
    if not conn:
        return [], 0

    try:
        where = []
        params: list = []

        if category and category != "All":
            where.append("category=%s")
            params.append(category)

        if search:
            where.append("(name LIKE %s OR description LIKE %s)")
            like = f"%{search.strip()}%"
            params.extend([like, like])

        if seller_emails:
            placeholders = ",".join(["%s"] * len(seller_emails))
            where.append(f"seller_email IN ({placeholders})")
            params.extend(list(seller_emails))

        if price_min is not None:
            where.append("price >= %s")
            params.append(float(price_min))
        if price_max is not None:
            where.append("price <= %s")
            params.append(float(price_max))

        where_sql = f"WHERE {' AND '.join(where)}" if where else ""

        order_by = "id DESC"
        if sort == "Price: Low to High":
            order_by = "price ASC, id DESC"
        elif sort == "Price: High to Low":
            order_by = "price DESC, id DESC"
        elif sort == "Name: A to Z":
            order_by = "name ASC, id DESC"

        limit_sql = ""
        limit_params: list = []
        if limit is not None:
            limit_sql = " LIMIT %s"
            limit_params.append(int(limit))
            if offset is not None:
                limit_sql += " OFFSET %s"
                limit_params.append(int(offset))

        cursor = conn.cursor(dictionary=True)
        cursor.execute(f"SELECT COUNT(*) AS cnt FROM products {where_sql}", tuple(params))
        total = cursor.fetchone()["cnt"]

        cursor.execute(
            f"SELECT * FROM products {where_sql} ORDER BY {order_by}{limit_sql}",
            tuple(params + limit_params),
        )
        rows = cursor.fetchall()
        return rows, int(total)
    finally:
        conn.close()

def fetch_products(category="All", user_email=None, user_type=None):
    """Backwards-compatible product fetch used across the app."""
    rows, _total = fetch_products_with_total(category=category, user_email=user_email, user_type=user_type)
    return rows

def get_product_by_id(product_id, user_email=None, user_type=None):
    """Fetch a single product by id (used for Product Detail View)."""
    if not has_permission(user_email, user_type, 'product.view'):
        return None
    conn = get_connection()
    if not conn:
        return None
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM products WHERE id=%s", (int(product_id),))
        return cursor.fetchone()
    finally:
        conn.close()

def get_products_by_ids(product_ids, user_email=None, user_type=None):
    """Fetch multiple products by ids (used for Wishlist page)."""
    if not has_permission(user_email, user_type, 'product.view'):
        return []
    ids = [int(x) for x in (product_ids or []) if str(x).isdigit() or isinstance(x, int)]
    if not ids:
        return []
    conn = get_connection()
    if not conn:
        return []
    try:
        placeholders = ",".join(["%s"] * len(ids))
        cursor = conn.cursor(dictionary=True)
        cursor.execute(f"SELECT * FROM products WHERE id IN ({placeholders}) ORDER BY id DESC", tuple(ids))
        return cursor.fetchall()
    finally:
        conn.close()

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

def _ensure_checkout_attempts_table(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS checkout_attempts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_email VARCHAR(100) NOT NULL,
            idempotency_key VARCHAR(120) NOT NULL,
            cart_hash VARCHAR(255),
            amount DECIMAL(10,2),
            payment_method VARCHAR(50),
            payment_status VARCHAR(20),
            transaction_id VARCHAR(100),
            payment_id INT NULL,
            order_ids_json TEXT,
            status ENUM('Started','Completed','Failed') DEFAULT 'Started',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uniq_user_idempotency (user_email, idempotency_key),
            INDEX idx_user_created (user_email, created_at),
            INDEX idx_status (status)
        )
        """
    )


def _cart_fingerprint(cart) -> str:
    """Stable hash input for idempotency/debug (not security-sensitive)."""
    try:
        items = []
        for item in (cart or []):
            items.append(
                {
                    "product_id": int(item.get("product_id") or 0),
                    "name": str(item.get("name") or ""),
                    "seller": str(item.get("seller") or item.get("seller_email") or ""),
                    "size": str(item.get("size") or ""),
                    "qty": int(item.get("quantity") or 1),
                    "price": float(item.get("price") or 0.0),
                }
            )
        items = sorted(items, key=lambda x: (x["product_id"], x["size"], x["seller"], x["name"]))
        raw = json.dumps(items, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()
    except Exception:
        return ""


def place_order(user_email, cart, address, payment_method="Credit Card", transaction_id=None, idempotency_key=None):
    """Place order with payment processing.

    Returns a dict:
      { ok: bool, order_ids: [int], payment_id: int|None, transaction_id: str|None, payment_status: str|None, message: str|None }
    """
    if not has_permission(user_email, 'Customer', 'order.create'):
        st.error("You don't have permission to place orders")
        return {"ok": False, "message": "permission_denied"}
    
    conn = get_connection()
    if not conn:
        st.error("Database connection failed")
        return {"ok": False, "message": "db_connection_failed"}
    
    try:
        cursor = conn.cursor()
        total_amount = sum(
            [float(item['price']) * int(item.get('quantity', 1)) for item in cart]
        )
        
        # Generate transaction ID if not provided
        if not transaction_id:
            transaction_id = f"TXN{int(time.time())}{random.randint(1000, 9999)}"

        payment_status = "Pending" if payment_method == "Cash on Delivery" else "Completed"

        cart_hash = _cart_fingerprint(cart)

        # Transactional checkout (atomic orders + payment + logs)
        try:
            conn.start_transaction()
        except Exception:
            # If connector doesn't expose start_transaction for some reason, we still proceed and rely on commit/rollback.
            pass

        # Idempotency guard (prevents duplicate orders on reruns/double clicks)
        if idempotency_key:
            _ensure_checkout_attempts_table(cursor)
            cursor.execute(
                """
                SELECT status, payment_id, order_ids_json, transaction_id, payment_status
                FROM checkout_attempts
                WHERE user_email=%s AND idempotency_key=%s
                """,
                (user_email, idempotency_key),
            )
            existing = cursor.fetchone()
            if existing:
                existing_status, existing_payment_id, existing_order_ids_json, existing_txn, existing_pay_status = existing
                if existing_status == "Completed":
                    try:
                        order_ids = json.loads(existing_order_ids_json or "[]") or []
                    except Exception:
                        order_ids = []
                    conn.commit()
                    return {
                        "ok": True,
                        "order_ids": [int(x) for x in order_ids],
                        "payment_id": int(existing_payment_id) if existing_payment_id else None,
                        "transaction_id": existing_txn,
                        "payment_status": existing_pay_status,
                        "message": "idempotent_replay",
                    }
                if existing_status == "Started":
                    conn.rollback()
                    return {"ok": False, "message": "checkout_in_progress"}
                # Failed attempts fall through and can be retried by client with a new idempotency key.
            else:
                cursor.execute(
                    """
                    INSERT INTO checkout_attempts (user_email, idempotency_key, cart_hash, amount, payment_method, payment_status, transaction_id, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 'Started')
                    """,
                    (user_email, idempotency_key, cart_hash, float(total_amount), payment_method, payment_status, transaction_id),
                )
        
        # Create payment record first
        cursor.execute("""
            INSERT INTO payments (customer_email, amount, payment_method, payment_status, transaction_id)
            VALUES (%s, %s, %s, %s, %s)
        """, (user_email, total_amount, payment_method, payment_status, transaction_id))
        payment_id = cursor.lastrowid
        
        # Create orders with payment_id
        order_ids = []
        for item in cart:
            qty = int(item.get('quantity', 1))
            line_total = float(item['price']) * qty
            cursor.execute("""INSERT INTO orders (customer_email, seller_email, product_name, selected_size, quantity, total_price, address, payment_id, status) 
                              VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Placed')""", 
                           (user_email, item['seller'], item['name'], item['size'], qty, line_total, address, payment_id))
            order_ids.append(cursor.lastrowid)
        
        # For each created order, add an initial status log entry
        for oid in order_ids:
            cursor.execute(
                "INSERT INTO order_logs (order_id, status) VALUES (%s, %s)",
                (oid, "Placed"),
            )

        # Update payment with first order_id (for reference)
        if order_ids:
            cursor.execute("UPDATE payments SET order_id=%s WHERE payment_id=%s", (order_ids[0], payment_id))

        if idempotency_key:
            # Record successful completion for safe retries
            cursor.execute(
                """
                UPDATE checkout_attempts
                SET status='Completed', payment_id=%s, order_ids_json=%s
                WHERE user_email=%s AND idempotency_key=%s
                """,
                (payment_id, json.dumps(order_ids), user_email, idempotency_key),
            )
        
        conn.commit()
        log_audit(user_email, 'order_placed', 'Order', order_ids[0] if order_ids else None, None, f"Cart: {len(cart)} items, Payment: ₹{total_amount}, TXN: {transaction_id}")
        conn.close()
        return {
            "ok": True,
            "order_ids": order_ids,
            "payment_id": payment_id,
            "transaction_id": transaction_id,
            "payment_status": payment_status,
            "message": "created",
        }
    except Error as e:
        try:
            conn.rollback()
        except Exception:
            pass
        st.error(f"Error placing order: {e}")

        # Best-effort: mark attempt failed (in a separate connection so it persists even after rollback)
        if idempotency_key:
            try:
                conn2 = get_connection()
                if conn2:
                    cur2 = conn2.cursor()
                    _ensure_checkout_attempts_table(cur2)
                    cur2.execute(
                        """
                        UPDATE checkout_attempts
                        SET status='Failed'
                        WHERE user_email=%s AND idempotency_key=%s
                        """,
                        (user_email, idempotency_key),
                    )
                    conn2.commit()
                    conn2.close()
            except Exception:
                pass

        if conn:
            conn.close()
        return {"ok": False, "message": "db_error"}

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

        # Status transition validation (state machine)
        allowed_transitions = {
            "Placed": {"Packed", "Cancelled"},
            "Packed": {"Shipped", "Cancelled"},
            "Shipped": {"Out for Delivery", "RTO Initiated"},
            "Out for Delivery": {"Delivered", "RTO Initiated"},
            "RTO Initiated": set(),
            "Delivered": set(),
            "Cancelled": set(),
        }
        current_status = (order.get("status") or "Placed").strip()
        next_status = (status or "").strip()
        if next_status != current_status:
            if current_status not in allowed_transitions or next_status not in allowed_transitions[current_status]:
                st.error(f"Invalid status transition: {current_status} → {next_status}")
                conn.close()
                return False
        
        # Check if user has permission or owns the order
        has_permission_to_update = False
        
        # Sellers can update their own orders
        if user_type == "Seller" and order.get('seller_email') == user_email:
            # Seller ops: pack/ship only
            if next_status in {"Packed", "Shipped"}:
                has_permission_to_update = True
        # Delivery partners can update assigned orders
        elif user_type == "Delivery" and (order.get('delivery_email') == user_email or order.get('status') == 'Shipped'):
            # Delivery ops: pickup/deliver only
            if next_status in {"Out for Delivery", "Delivered", "RTO Initiated"}:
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

        # POD OTP: when rider picks up (Out for Delivery), generate an OTP for delivery confirmation.
        if next_status == "Out for Delivery":
            try:
                ttl = int(get_system_config("pod_otp_ttl_minutes", 1440) or 1440)
                ensure_active_delivery_otp(int(order_id), ttl_minutes=ttl)
            except Exception:
                pass

        # COD collection: when marked Delivered, mark payment Completed if it was pending COD.
        if next_status == "Delivered":
            try:
                pay_id = order.get("payment_id")
                if pay_id:
                    cursor.execute(
                        "SELECT payment_method, payment_status FROM payments WHERE payment_id=%s",
                        (pay_id,),
                    )
                    prow = cursor.fetchone()
                    if prow:
                        method = prow.get("payment_method")
                        pstatus = prow.get("payment_status")
                        if method == "Cash on Delivery" and pstatus == "Pending":
                            cursor.execute(
                                "UPDATE payments SET payment_status='Completed' WHERE payment_id=%s",
                                (pay_id,),
                            )
                            log_audit(user_email, 'cod_collected', 'Payment', int(pay_id), 'Pending', 'Completed')
            except Exception:
                pass
        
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

def get_available_delivery_partners():
    """Get list of available delivery partners"""
    conn = get_connection()
    if not conn:
        return []
    
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT email, name, phone, vehicle_no 
            FROM delivery_partners 
            WHERE status = 'Available' 
            ORDER BY name
        """)
        partners = cursor.fetchall()
        conn.close()
        return partners
    except Error:
        if conn:
            conn.close()
        return []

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


def get_order_timeline(order_id: int):
    """Return status history for an order (oldest -> newest)."""
    conn = get_connection()
    if not conn:
        return []
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT status, updated_at
            FROM order_logs
            WHERE order_id=%s
            ORDER BY updated_at ASC, id ASC
            """,
            (int(order_id),),
        )
        return cursor.fetchall() or []
    except Error:
        return []
    finally:
        conn.close()


# ============ 4.8. DELIVERY ATTEMPTS / EXCEPTIONS (PRODUCTION-LIKE) ============
def _ensure_delivery_attempts_table(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS delivery_attempts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            order_id INT NOT NULL,
            stage ENUM('Pickup','Delivery') NOT NULL,
            outcome ENUM('Success','Failed','Rescheduled','RTO') NOT NULL,
            reason_code VARCHAR(60),
            notes TEXT,
            scheduled_for DATETIME NULL,
            actor_email VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_order_stage (order_id, stage),
            INDEX idx_created_at (created_at),
            INDEX idx_outcome (outcome)
        )
        """
    )


def record_delivery_event(
    order_id: int,
    stage: str,
    outcome: str,
    reason_code: str = None,
    notes: str = None,
    scheduled_for=None,
    actor_email: str = None,
):
    """Append an operational delivery event (attempt/reschedule/exception) for an order."""
    conn = get_connection()
    if not conn:
        return False
    try:
        cursor = conn.cursor()
        _ensure_delivery_attempts_table(cursor)
        cursor.execute(
            """
            INSERT INTO delivery_attempts (order_id, stage, outcome, reason_code, notes, scheduled_for, actor_email)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                int(order_id),
                stage,
                outcome,
                reason_code,
                notes,
                scheduled_for,
                actor_email,
            ),
        )
        conn.commit()
        return True
    except Error:
        try:
            conn.rollback()
        except Exception:
            pass
        return False
    finally:
        conn.close()


def get_latest_delivery_event(order_id: int):
    """Get latest delivery_attempts row for quick UI context."""
    conn = get_connection()
    if not conn:
        return None
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT *
            FROM delivery_attempts
            WHERE order_id=%s
            ORDER BY created_at DESC, id DESC
            LIMIT 1
            """,
            (int(order_id),),
        )
        return cursor.fetchone()
    except Error:
        return None
    finally:
        conn.close()


def count_failed_delivery_attempts(order_id: int, stage: str = "Delivery") -> int:
    conn = get_connection()
    if not conn:
        return 0
    try:
        cursor = conn.cursor()
        _ensure_delivery_attempts_table(cursor)
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM delivery_attempts
            WHERE order_id=%s AND stage=%s AND outcome='Failed'
            """,
            (int(order_id), stage),
        )
        row = cursor.fetchone()
        return int(row[0]) if row else 0
    except Error:
        return 0
    finally:
        conn.close()


# ============ 4.9. PROOF OF DELIVERY (OTP) ============
def _ensure_delivery_otps_table(cursor):
    # NOTE: Storing plaintext OTP is for demo UX only.
    # In production, you'd store only a hash and deliver OTP via SMS/WhatsApp.
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS delivery_otps (
            id INT AUTO_INCREMENT PRIMARY KEY,
            order_id INT NOT NULL,
            otp_code VARCHAR(10) NOT NULL,
            expires_at DATETIME NULL,
            attempts INT NOT NULL DEFAULT 0,
            used_at DATETIME NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY uniq_order (order_id),
            INDEX idx_expires (expires_at),
            INDEX idx_used (used_at)
        )
        """
    )


def _generate_otp_code() -> str:
    return f"{random.randint(0, 999999):06d}"


def ensure_active_delivery_otp(order_id: int, ttl_minutes: int = 1440):
    """Create an OTP for an order if none exists or if expired/used."""
    conn = get_connection()
    if not conn:
        return None
    try:
        cursor = conn.cursor(dictionary=True)
        _ensure_delivery_otps_table(cursor)

        cursor.execute("SELECT * FROM delivery_otps WHERE order_id=%s", (int(order_id),))
        row = cursor.fetchone()

        now = datetime.now()
        if row:
            expires_at = row.get("expires_at")
            used_at = row.get("used_at")
            if used_at is None and (expires_at is None or expires_at >= now):
                return row.get("otp_code")

        otp = _generate_otp_code()
        expires_at = now + timedelta(minutes=int(ttl_minutes))
        cursor2 = conn.cursor()
        _ensure_delivery_otps_table(cursor2)
        cursor2.execute(
            """
            INSERT INTO delivery_otps (order_id, otp_code, expires_at, attempts, used_at)
            VALUES (%s, %s, %s, 0, NULL)
            ON DUPLICATE KEY UPDATE otp_code=VALUES(otp_code), expires_at=VALUES(expires_at), attempts=0, used_at=NULL
            """,
            (int(order_id), otp, expires_at),
        )
        conn.commit()
        return otp
    except Error:
        try:
            conn.rollback()
        except Exception:
            pass
        return None
    finally:
        conn.close()


def regenerate_delivery_otp(order_id: int, ttl_minutes: int = 1440):
    """Force-generate a fresh OTP for an order (resets attempts/used_at)."""
    conn = get_connection()
    if not conn:
        return None
    try:
        otp = _generate_otp_code()
        expires_at = datetime.now() + timedelta(minutes=int(ttl_minutes))
        cursor = conn.cursor()
        _ensure_delivery_otps_table(cursor)
        cursor.execute(
            """
            INSERT INTO delivery_otps (order_id, otp_code, expires_at, attempts, used_at)
            VALUES (%s, %s, %s, 0, NULL)
            ON DUPLICATE KEY UPDATE otp_code=VALUES(otp_code), expires_at=VALUES(expires_at), attempts=0, used_at=NULL
            """,
            (int(order_id), otp, expires_at),
        )
        conn.commit()
        return otp
    except Error:
        try:
            conn.rollback()
        except Exception:
            pass
        return None
    finally:
        conn.close()


def get_customer_delivery_otp(order_id: int, customer_email: str):
    """Return OTP if the order belongs to the customer and OTP is active."""
    conn = get_connection()
    if not conn:
        return None
    try:
        cursor = conn.cursor(dictionary=True)
        _ensure_delivery_otps_table(cursor)
        cursor.execute(
            """
            SELECT o.order_id, o.customer_email, o.status, d.otp_code, d.expires_at, d.used_at
            FROM orders o
            LEFT JOIN delivery_otps d ON d.order_id = o.order_id
            WHERE o.order_id=%s AND o.customer_email=%s
            """,
            (int(order_id), customer_email),
        )
        row = cursor.fetchone()
        if not row:
            return None
        if row.get("status") != "Out for Delivery":
            return None
        if row.get("used_at") is not None:
            return None
        expires_at = row.get("expires_at")
        if expires_at and expires_at < datetime.now():
            return None
        return row.get("otp_code")
    except Error:
        return None
    finally:
        conn.close()


def verify_and_consume_delivery_otp(order_id: int, otp_input: str):
    """Validate OTP and mark it used; increments attempts on failure.

    Returns: (ok: bool, reason: str, attempts: int, max_attempts: int)
    """
    otp_input = (otp_input or "").strip()
    max_attempts = int(get_system_config("pod_max_attempts", 5) or 5)
    if not otp_input:
        return False, "missing_otp", 0, max_attempts

    conn = get_connection()
    if not conn:
        return False, "db_connection_failed", 0, max_attempts
    try:
        cursor = conn.cursor(dictionary=True)
        _ensure_delivery_otps_table(cursor)
        cursor.execute("SELECT * FROM delivery_otps WHERE order_id=%s", (int(order_id),))
        row = cursor.fetchone()
        if not row:
            return False, "otp_not_found", 0, max_attempts
        if row.get("used_at") is not None:
            return False, "otp_already_used", int(row.get("attempts") or 0), max_attempts
        expires_at = row.get("expires_at")
        if expires_at and expires_at < datetime.now():
            return False, "otp_expired", int(row.get("attempts") or 0), max_attempts

        if otp_input != str(row.get("otp_code")):
            cursor2 = conn.cursor()
            cursor2.execute(
                "UPDATE delivery_otps SET attempts = attempts + 1 WHERE order_id=%s",
                (int(order_id),),
            )
            conn.commit()
            # Re-read attempts for UI / escalation logic
            cursor.execute("SELECT attempts FROM delivery_otps WHERE order_id=%s", (int(order_id),))
            arow = cursor.fetchone()
            attempts = int((arow or {}).get("attempts") or 0)
            return False, "otp_invalid", attempts, max_attempts

        cursor2 = conn.cursor()
        cursor2.execute(
            "UPDATE delivery_otps SET used_at=%s WHERE order_id=%s",
            (datetime.now(), int(order_id)),
        )
        conn.commit()
        return True, "otp_ok", int(row.get("attempts") or 0), max_attempts
    except Error:
        try:
            conn.rollback()
        except Exception:
            pass
        return False, "db_error", 0, max_attempts
    finally:
        conn.close()

# ============ 4. ANALYTICS & KPI FUNCTIONS ============

def get_seller_kpis(seller_email):
    """Calculate KPIs for a seller"""
    conn = get_connection()
    if not conn:
        return None
    
    cursor = conn.cursor(dictionary=True)
    
    # Total Revenue
    cursor.execute("SELECT COALESCE(SUM(total_price), 0) as revenue FROM orders WHERE seller_email=%s", (seller_email,))
    total_revenue = cursor.fetchone()['revenue']
    
    # Total Orders
    cursor.execute("SELECT COUNT(*) as count FROM orders WHERE seller_email=%s", (seller_email,))
    total_orders = cursor.fetchone()['count']
    
    # Completed Orders
    cursor.execute("SELECT COUNT(*) as count FROM orders WHERE seller_email=%s AND status='Delivered'", (seller_email,))
    completed_orders = cursor.fetchone()['count']
    
    # Average Order Value
    cursor.execute("SELECT COALESCE(AVG(total_price), 0) as avg FROM orders WHERE seller_email=%s", (seller_email,))
    avg_order_value = cursor.fetchone()['avg']
    
    # Orders by Status
    cursor.execute("""
        SELECT status, COUNT(*) as count 
        FROM orders 
        WHERE seller_email=%s 
        GROUP BY status
    """, (seller_email,))
    orders_by_status = cursor.fetchall()
    
    # Revenue by Month (last 6 months)
    cursor.execute("""
        SELECT DATE_FORMAT(created_at, '%Y-%m') as month, 
               COALESCE(SUM(total_price), 0) as revenue,
               COUNT(*) as orders
        FROM orders 
        WHERE seller_email=%s 
        AND created_at >= DATE_SUB(NOW(), INTERVAL 6 MONTH)
        GROUP BY DATE_FORMAT(created_at, '%Y-%m')
        ORDER BY month
    """, (seller_email,))
    monthly_revenue = cursor.fetchall()
    
    # Top Products by Revenue
    cursor.execute("""
        SELECT product_name, 
               SUM(total_price) as revenue,
               COUNT(*) as orders,
               SUM(quantity) as total_quantity
        FROM orders 
        WHERE seller_email=%s 
        GROUP BY product_name
        ORDER BY revenue DESC
        LIMIT 5
    """, (seller_email,))
    top_products = cursor.fetchall()
    
    # Conversion Rate (if we had product views, for now use order completion rate)
    conversion_rate = (completed_orders / total_orders * 100) if total_orders > 0 else 0
    
    conn.close()
    
    return {
        'total_revenue': total_revenue,
        'total_orders': total_orders,
        'completed_orders': completed_orders,
        'avg_order_value': avg_order_value,
        'orders_by_status': orders_by_status,
        'monthly_revenue': monthly_revenue,
        'top_products': top_products,
        'conversion_rate': conversion_rate
    }

def get_customer_kpis(customer_email):
    """Calculate KPIs for a customer"""
    conn = get_connection()
    if not conn:
        return None
    
    cursor = conn.cursor(dictionary=True)
    
    # Total Spent
    cursor.execute("SELECT COALESCE(SUM(total_price), 0) as total FROM orders WHERE customer_email=%s", (customer_email,))
    total_spent = cursor.fetchone()['total']
    
    # Total Orders
    cursor.execute("SELECT COUNT(*) as count FROM orders WHERE customer_email=%s", (customer_email,))
    total_orders = cursor.fetchone()['count']
    
    # Average Order Value
    cursor.execute("SELECT COALESCE(AVG(total_price), 0) as avg FROM orders WHERE customer_email=%s", (customer_email,))
    avg_order_value = cursor.fetchone()['avg']
    
    # Orders by Status
    cursor.execute("""
        SELECT status, COUNT(*) as count 
        FROM orders 
        WHERE customer_email=%s 
        GROUP BY status
    """, (customer_email,))
    orders_by_status = cursor.fetchall()
    
    # Spending by Month
    cursor.execute("""
        SELECT DATE_FORMAT(created_at, '%Y-%m') as month, 
               COALESCE(SUM(total_price), 0) as spent,
               COUNT(*) as orders
        FROM orders 
        WHERE customer_email=%s 
        AND created_at >= DATE_SUB(NOW(), INTERVAL 6 MONTH)
        GROUP BY DATE_FORMAT(created_at, '%Y-%m')
        ORDER BY month
    """, (customer_email,))
    monthly_spending = cursor.fetchall()
    
    # Favorite Categories
    cursor.execute("""
        SELECT p.category, COUNT(*) as orders, SUM(o.total_price) as spent
        FROM orders o
        JOIN products p ON o.product_name = p.name AND o.seller_email = p.seller_email
        WHERE o.customer_email=%s
        GROUP BY p.category
        ORDER BY orders DESC
    """, (customer_email,))
    favorite_categories = cursor.fetchall()
    
    conn.close()
    
    return {
        'total_spent': total_spent,
        'total_orders': total_orders,
        'avg_order_value': avg_order_value,
        'orders_by_status': orders_by_status,
        'monthly_spending': monthly_spending,
        'favorite_categories': favorite_categories
    }

def get_admin_kpis():
    """Calculate platform-wide KPIs for admin"""
    conn = get_connection()
    if not conn:
        return None
    
    cursor = conn.cursor(dictionary=True)
    
    # Total Revenue
    cursor.execute("SELECT COALESCE(SUM(total_price), 0) as revenue FROM orders")
    total_revenue = cursor.fetchone()['revenue']
    
    # Total Orders
    cursor.execute("SELECT COUNT(*) as count FROM orders")
    total_orders = cursor.fetchone()['count']
    
    # Total Customers
    cursor.execute("SELECT COUNT(DISTINCT customer_email) as count FROM orders")
    total_customers = cursor.fetchone()['count']
    
    # Total Sellers
    cursor.execute("SELECT COUNT(DISTINCT seller_email) as count FROM orders")
    total_sellers = cursor.fetchone()['count']
    
    # Orders by Status
    cursor.execute("""
        SELECT status, COUNT(*) as count 
        FROM orders 
        GROUP BY status
    """)
    orders_by_status = cursor.fetchall()
    
    # Revenue by Month
    cursor.execute("""
        SELECT DATE_FORMAT(created_at, '%Y-%m') as month, 
               COALESCE(SUM(total_price), 0) as revenue,
               COUNT(*) as orders
        FROM orders 
        WHERE created_at >= DATE_SUB(NOW(), INTERVAL 6 MONTH)
        GROUP BY DATE_FORMAT(created_at, '%Y-%m')
        ORDER BY month
    """)
    monthly_revenue = cursor.fetchall()
    
    # Top Sellers by Revenue
    cursor.execute("""
        SELECT seller_email, 
               SUM(total_price) as revenue,
               COUNT(*) as orders
        FROM orders 
        GROUP BY seller_email
        ORDER BY revenue DESC
        LIMIT 5
    """)
    top_sellers = cursor.fetchall()
    
    # Top Products
    cursor.execute("""
        SELECT product_name, 
               SUM(total_price) as revenue,
               COUNT(*) as orders
        FROM orders 
        GROUP BY product_name
        ORDER BY revenue DESC
        LIMIT 5
    """)
    top_products = cursor.fetchall()
    
    # Payment Status Distribution
    cursor.execute("""
        SELECT p.payment_status, COUNT(*) as count, SUM(p.amount) as total
        FROM payments p
        GROUP BY p.payment_status
    """)
    payment_status = cursor.fetchall()
    
    # Average Order Value
    avg_order_value = total_revenue / total_orders if total_orders > 0 else 0
    
    conn.close()
    
    return {
        'total_revenue': total_revenue,
        'total_orders': total_orders,
        'total_customers': total_customers,
        'total_sellers': total_sellers,
        'orders_by_status': orders_by_status,
        'monthly_revenue': monthly_revenue,
        'top_sellers': top_sellers,
        'top_products': top_products,
        'payment_status': payment_status,
        'avg_order_value': avg_order_value
    }


def get_supply_chain_kpis():
    """Calculate supply chain KPIs"""
    conn = get_connection()
    if not conn:
        return None
    
    cursor = conn.cursor(dictionary=True)
    
    # Total Suppliers
    cursor.execute("SELECT COUNT(*) as count FROM sellers")
    total_suppliers = cursor.fetchone()['count']
    
    # Total Delivery Partners
    cursor.execute("SELECT COUNT(*) as count FROM delivery_partners")
    total_delivery_partners = cursor.fetchone()['count']
    
    # Orders by Status (Supply Chain Stages)
    cursor.execute("""
        SELECT status, COUNT(*) as count 
        FROM orders 
        GROUP BY status
        ORDER BY 
            CASE status
                WHEN 'Placed' THEN 1
                WHEN 'Packed' THEN 2
                WHEN 'Shipped' THEN 3
                WHEN 'Out for Delivery' THEN 4
                WHEN 'Delivered' THEN 5
                ELSE 6
            END
    """)
    orders_by_status = cursor.fetchall()
    
    # Supplier Performance
    cursor.execute("""
        SELECT 
            s.email as seller_email,
            s.brand_name as supplier_name,
            s.warehouse_addr as warehouse_location,
            COUNT(o.order_id) as total_orders,
            SUM(o.total_price) as total_revenue,
            COUNT(CASE WHEN o.status = 'Delivered' THEN 1 END) as delivered_orders,
            COUNT(CASE WHEN o.status = 'Placed' THEN 1 END) as pending_orders,
            COUNT(CASE WHEN o.status = 'Packed' THEN 1 END) as packed_orders,
            COUNT(CASE WHEN o.status = 'Shipped' THEN 1 END) as shipped_orders,
            CASE 
                WHEN COUNT(o.order_id) > 0 
                THEN (COUNT(CASE WHEN o.status = 'Delivered' THEN 1 END) / COUNT(o.order_id)) * 100
                ELSE 0
            END as fulfillment_rate
        FROM sellers s
        LEFT JOIN orders o ON s.email = o.seller_email
        GROUP BY s.email, s.brand_name, s.warehouse_addr
        ORDER BY total_orders DESC
    """)
    supplier_performance = cursor.fetchall()
    
    # Delivery Partner Performance
    cursor.execute("""
        SELECT 
            dp.email,
            dp.name as delivery_partner_name,
            dp.vehicle_no,
            dp.status as availability_status,
            COUNT(o.order_id) as total_deliveries,
            COUNT(CASE WHEN o.status = 'Delivered' THEN 1 END) as successful_deliveries,
            COUNT(CASE WHEN o.status IN ('Shipped', 'Out for Delivery', 'RTO Initiated') THEN 1 END) as active_deliveries,
            CASE 
                WHEN COUNT(o.order_id) > 0 
                THEN (COUNT(CASE WHEN o.status = 'Delivered' THEN 1 END) / COUNT(o.order_id)) * 100
                ELSE 0
            END as success_rate
        FROM delivery_partners dp
        LEFT JOIN orders o ON dp.email = o.delivery_email
        GROUP BY dp.email, dp.name, dp.vehicle_no, dp.status
        ORDER BY total_deliveries DESC
    """)
    delivery_performance = cursor.fetchall()
    
    # Order Fulfillment Time Analysis
    cursor.execute("""
        SELECT 
            DATE(created_at) as order_date,
            COUNT(*) as orders_placed,
            AVG(CASE 
                WHEN status = 'Delivered' 
                THEN TIMESTAMPDIFF(HOUR, created_at, NOW())
                ELSE NULL
            END) as avg_fulfillment_hours
        FROM orders
        WHERE created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
        GROUP BY DATE(created_at)
        ORDER BY order_date DESC
    """)
    fulfillment_trends = cursor.fetchall()
    
    # Supply Chain Flow (Orders at each stage)
    cursor.execute("""
        SELECT 
            o.order_id,
            o.product_name,
            s.brand_name as supplier,
            s.warehouse_addr as warehouse,
            dp.name as delivery_partner,
            o.status,
            o.created_at,
            CASE 
                WHEN o.status = 'Placed' THEN 'Order Placed - Awaiting Packing'
                WHEN o.status = 'Packed' THEN 'At Warehouse - Ready to Ship'
                WHEN o.status = 'Shipped' THEN 'In Transit - Assigned to Delivery'
                WHEN o.status = 'Out for Delivery' THEN 'Out for Delivery - On the Way'
                WHEN o.status = 'Delivered' THEN 'Delivered - Completed'
                ELSE o.status
            END as supply_chain_stage
        FROM orders o
        LEFT JOIN sellers s ON o.seller_email = s.email
        LEFT JOIN delivery_partners dp ON o.delivery_email = dp.email
        ORDER BY o.created_at DESC
        LIMIT 50
    """)
    supply_chain_flow = cursor.fetchall()
    
    # Geographic Distribution
    cursor.execute("""
        SELECT 
            s.warehouse_addr as location,
            COUNT(DISTINCT s.email) as suppliers,
            COUNT(o.order_id) as orders,
            SUM(o.total_price) as revenue
        FROM sellers s
        LEFT JOIN orders o ON s.email = o.seller_email
        GROUP BY s.warehouse_addr
        ORDER BY orders DESC
    """)
    geographic_distribution = cursor.fetchall()
    
    # Bottleneck Analysis (Average time at each stage)
    cursor.execute("""
        SELECT 
            status,
            COUNT(*) as order_count,
            AVG(TIMESTAMPDIFF(HOUR, created_at, NOW())) as avg_hours_at_stage
        FROM orders
        WHERE status NOT IN ('Delivered', 'Cancelled')
        GROUP BY status
        ORDER BY avg_hours_at_stage DESC
    """)
    bottleneck_analysis = cursor.fetchall()
    
    conn.close()
    
    return {
        'total_suppliers': total_suppliers,
        'total_delivery_partners': total_delivery_partners,
        'orders_by_status': orders_by_status,
        'supplier_performance': supplier_performance,
        'delivery_performance': delivery_performance,
        'fulfillment_trends': fulfillment_trends,
        'supply_chain_flow': supply_chain_flow,
        'geographic_distribution': geographic_distribution,
        'bottleneck_analysis': bottleneck_analysis
    }


def get_system_config(config_key, default_value=None):
    """Get a system configuration value"""
    conn = get_connection()
    if not conn:
        return default_value
    
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT config_value, config_type FROM system_config WHERE config_key=%s", (config_key,))
        result = cursor.fetchone()
        conn.close()
        
        if not result:
            return default_value
        
        value = result['config_value']
        config_type = result['config_type']
        
        # Convert based on type
        if config_type == 'number':
            return float(value) if '.' in str(value) else int(value)
        elif config_type == 'boolean':
            return value.lower() in ('true', '1', 'yes', 'on')
        else:
            return value
    except Error:
        if conn:
            conn.close()
        return default_value

def set_system_config(config_key, config_value, updated_by='system'):
    """Set a system configuration value"""
    conn = get_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO system_config (config_key, config_value, updated_by)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE config_value=%s, updated_by=%s, updated_at=CURRENT_TIMESTAMP
        """, (config_key, str(config_value), updated_by, str(config_value), updated_by))
        conn.commit()
        conn.close()
        return True
    except Error as e:
        if conn:
            conn.close()
        return False

def get_all_system_configs(category=None):
    """Get all system configurations, optionally filtered by category."""
    conn = get_connection()
    if not conn:
        return []
    try:
        cursor = conn.cursor(dictionary=True)
        if category:
            cursor.execute(
                """
                SELECT config_key, config_value, config_type, category, description, updated_at, updated_by
                FROM system_config
                WHERE category=%s
                ORDER BY config_key
                """,
                (category,),
            )
        else:
            cursor.execute(
                """
                SELECT config_key, config_value, config_type, category, description, updated_at, updated_by
                FROM system_config
                ORDER BY category, config_key
                """
            )
        return cursor.fetchall() or []
    except Error:
        return []
    finally:
        try:
            conn.close()
        except Exception:
            pass


# ============ 4.10. ADMIN ANALYTICS HELPERS (SQL-BACKED) ============
def _to_dt_bounds(start_date, end_date):
    """Convert date inputs to inclusive datetime bounds."""
    start_dt = datetime.combine(start_date, datetime.min.time())
    end_dt = datetime.combine(end_date, datetime.max.time())
    return start_dt, end_dt


@st.cache_data(ttl=30, show_spinner=False)
def _admin_query(sql: str, params: tuple = (), as_df: bool = True):
    """Run a read-only admin analytics query and return DataFrame or list[dict]."""
    conn = get_connection()
    if not conn:
        return pd.DataFrame() if as_df else []
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, params)
        rows = cursor.fetchall() or []
        return pd.DataFrame(rows) if as_df else rows
    except Error:
        return pd.DataFrame() if as_df else []
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _sql_block(title: str, sql: str, params: tuple):
    """Show the exact SQL used for an analytics widget."""
    with st.expander(f"SQL: {title}", expanded=False):
        st.code(sql.strip())
        if params:
            st.caption(f"params = {params}")


def _admin_list_tables():
    conn = get_connection()
    if not conn:
        return []
    try:
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES")
        rows = cursor.fetchall() or []
        return [r[0] for r in rows]
    except Error:
        return []
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _admin_table_columns(table_name: str):
    conn = get_connection()
    if not conn:
        return []
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(f"DESCRIBE `{table_name}`")
        rows = cursor.fetchall() or []
        return rows
    except Error:
        return []
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _admin_safe_table_name(table_name: str, allowed: list) -> str:
    """Only allow selecting from tables that exist in DB (prevents injection)."""
    return table_name if table_name in set(allowed or []) else None


def _admin_fetch_table_page(table_name: str, page: int, page_size: int, search: str = "", show_sensitive: bool = False):
    """Generic table browser with basic search on text-like columns."""
    tables = _admin_list_tables()
    table_name = _admin_safe_table_name(table_name, tables)
    if not table_name:
        return pd.DataFrame(), 0, ""

    cols = _admin_table_columns(table_name)
    col_names = [c.get("Field") for c in cols if c.get("Field")]
    text_cols = [c.get("Field") for c in cols if str(c.get("Type", "")).lower().startswith(("varchar", "text", "char", "longtext", "mediumtext"))]

    where = ""
    params = []
    if search and text_cols:
        like = f"%{search.strip()}%"
        where_parts = [f"`{c}` LIKE %s" for c in text_cols]
        where = " WHERE " + " OR ".join(where_parts)
        params = [like] * len(text_cols)

    # Count total
    sql_count = f"SELECT COUNT(*) AS cnt FROM `{table_name}`{where}"
    df_count = _admin_query(sql_count, tuple(params))
    total = int(df_count["cnt"].iloc[0]) if not df_count.empty else 0

    offset = max(0, (int(page) - 1) * int(page_size))
    sql_rows = f"SELECT * FROM `{table_name}`{where} ORDER BY 1 DESC LIMIT %s OFFSET %s"
    df = _admin_query(sql_rows, tuple(params + [int(page_size), int(offset)]))

    # Mask sensitive column by default
    if table_name == "delivery_otps" and "otp_code" in df.columns and not show_sensitive:
        df["otp_code"] = df["otp_code"].apply(lambda x: "******" if pd.notna(x) else x)

    return df, total, sql_rows

def insert_sample_scenario_data():
    """Insert all products into database"""
    conn = get_connection()
    if not conn:
        return False
    db_name = os.getenv("DB_NAME", "vastra")
    try:
        cur = conn.cursor()
        cur.execute("USE `{}`".format(db_name.replace("`", "``")))
        cur.close()
    except Exception:
        pass
    cursor = conn.cursor()
    try:
        # Get existing products to avoid duplicates
        cursor.execute("SELECT seller_email, name, category FROM products")
        existing_products = {(row[0], row[1], row[2]) for row in cursor.fetchall()}
        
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
        
        # Insert products into database
        added_count = 0
        skipped_count = 0
        
        for product in products:
            seller_email, name, description, price, category, size_options, image_url = product
            
            # Check if product already exists
            if (seller_email, name, category) in existing_products:
                skipped_count += 1
                continue
            
            # Insert product
            cursor.execute("""
                INSERT INTO products (seller_email, name, description, price, category, size_options, image_url)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, product)
            added_count += 1
            existing_products.add((seller_email, name, category))
        
        conn.commit()
        conn.close()
        return (True, added_count, skipped_count)
    except Exception as e:
        if conn:
            conn.rollback()
            conn.close()
        return (False, 0, 0)

def generate_cia4_report(student_name="Student Name", student_id="STUDENT_ID"):
    """Generate CIA-4 Individual Report in Word format"""
    doc = Document()
    
    # Title
    title = doc.add_heading('CIA-4 Individual Report: Data Analytics & Dashboard', 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Student Info
    doc.add_paragraph(f'Student Name: {student_name}')
    doc.add_paragraph(f'Student ID: {student_id}')
    doc.add_paragraph(f'Date: {datetime.now().strftime("%B %d, %Y")}')
    doc.add_paragraph('')
    
    # 1. Introduction
    doc.add_heading('1. Introduction', 1)
    doc.add_paragraph(
        'This report documents the CIA-4 project focused on extending the existing Vastra e-commerce platform '
        'with comprehensive data analytics and dashboard capabilities. The project builds upon the CIA-3 '
        'implementation which included a working interface, live database connection, and dynamic data operations. '
        'CIA-4 extends this foundation by adding KPI calculations, analytical dashboards, and scenario-based '
        'data analysis to provide actionable insights for different user roles.'
    )
    doc.add_paragraph('')
    
    # 2. Data Analysis Approach
    doc.add_heading('2. Data Analysis Approach', 1)
    doc.add_paragraph(
        'The analytics module was designed to extract data directly from the live MySQL database without '
        'relying on static CSV files or cached data. All KPIs and metrics are calculated dynamically at runtime, '
        'ensuring that any changes in the database are immediately reflected in the dashboard.'
    )
    doc.add_paragraph('')
    doc.add_paragraph('Key aspects of the approach:')
    doc.add_paragraph('• Direct database queries for real-time data extraction', style='List Bullet')
    doc.add_paragraph('• Role-based KPI calculations (Seller, Customer, Admin)', style='List Bullet')
    doc.add_paragraph('• Aggregation functions for revenue, orders, and trends', style='List Bullet')
    doc.add_paragraph('• Time-series analysis for monthly trends', style='List Bullet')
    doc.add_paragraph('• Top-performing entity identification (products, sellers)', style='List Bullet')
    doc.add_paragraph('')
    
    # 3. KPI Definitions & Explanations
    doc.add_heading('3. KPI Definitions & Explanations', 1)
    
    doc.add_heading('3.1 Seller KPIs', 2)
    doc.add_paragraph('• Total Revenue: Sum of all order values from seller', style='List Bullet')
    doc.add_paragraph('• Total Orders: Count of all orders received', style='List Bullet')
    doc.add_paragraph('• Completed Orders: Orders with "Delivered" status', style='List Bullet')
    doc.add_paragraph('• Average Order Value: Mean revenue per order', style='List Bullet')
    doc.add_paragraph('• Conversion Rate: Percentage of completed orders', style='List Bullet')
    doc.add_paragraph('• Monthly Revenue Trend: Revenue breakdown by month (last 6 months)', style='List Bullet')
    doc.add_paragraph('• Top Products: Best-selling products by revenue', style='List Bullet')
    doc.add_paragraph('')
    
    doc.add_heading('3.2 Customer KPIs', 2)
    doc.add_paragraph('• Total Spent: Cumulative spending across all orders', style='List Bullet')
    doc.add_paragraph('• Total Orders: Number of orders placed', style='List Bullet')
    doc.add_paragraph('• Average Order Value: Mean spending per order', style='List Bullet')
    doc.add_paragraph('• Monthly Spending Trend: Spending pattern over time', style='List Bullet')
    doc.add_paragraph('• Favorite Categories: Most purchased product categories', style='List Bullet')
    doc.add_paragraph('')
    
    doc.add_heading('3.3 Admin KPIs', 2)
    doc.add_paragraph('• Total Platform Revenue: Sum of all order values', style='List Bullet')
    doc.add_paragraph('• Total Orders: Platform-wide order count', style='List Bullet')
    doc.add_paragraph('• Total Customers: Unique customer count', style='List Bullet')
    doc.add_paragraph('• Total Sellers: Active seller count', style='List Bullet')
    doc.add_paragraph('• Orders by Status: Distribution across order statuses', style='List Bullet')
    doc.add_paragraph('• Top Sellers: Best-performing sellers by revenue', style='List Bullet')
    doc.add_paragraph('• Top Products: Best-selling products platform-wide', style='List Bullet')
    doc.add_paragraph('• Payment Status Distribution: Payment success/failure rates', style='List Bullet')
    doc.add_paragraph('')
    
    # 4. Dashboard Explanation
    doc.add_heading('4. Dashboard Explanation', 1)
    doc.add_paragraph(
        'The dashboard is integrated into the existing Streamlit application and provides role-specific '
        'analytics views. Each role sees relevant KPIs and visualizations based on their permissions.'
    )
    doc.add_paragraph('')
    doc.add_paragraph('Dashboard Features:')
    doc.add_paragraph('• KPI Cards: Key metrics displayed as prominent cards', style='List Bullet')
    doc.add_paragraph('• Interactive Charts: Bar charts, line charts for trends', style='List Bullet')
    doc.add_paragraph('• Data Tables: Detailed breakdowns of metrics', style='List Bullet')
    doc.add_paragraph('• Real-time Updates: Dashboard refreshes when database changes', style='List Bullet')
    doc.add_paragraph('')
    doc.add_paragraph(
        'NOTE: Screenshots of the dashboard showing database data, KPIs, and updates after DB changes '
        'should be inserted here.'
    )
    doc.add_paragraph('')
    
    # 5. Scenario Analysis & Insights
    doc.add_heading('5. Scenario Analysis & Insights', 1)
    doc.add_paragraph(
        'Additional sample data was inserted into the database to simulate different scenarios:'
    )
    doc.add_paragraph('')
    doc.add_paragraph('• High-value orders: Large transactions to test revenue calculations', style='List Bullet')
    doc.add_paragraph('• Recent orders: Orders placed in the last 24 hours to test time-based filters', style='List Bullet')
    doc.add_paragraph('• Different categories: Orders across Men, Women, Kids categories', style='List Bullet')
    doc.add_paragraph('• Various order statuses: Placed, Packed, Shipped, Delivered', style='List Bullet')
    doc.add_paragraph('')
    doc.add_paragraph('Observable Trends:')
    doc.add_paragraph('• Revenue trends show monthly patterns', style='List Bullet')
    doc.add_paragraph('• Top products consistently drive majority of revenue', style='List Bullet')
    doc.add_paragraph('• Order status distribution reflects operational efficiency', style='List Bullet')
    doc.add_paragraph('• Customer spending patterns reveal preferences', style='List Bullet')
    doc.add_paragraph('')
    
    # 6. Individual Contribution
    doc.add_heading('6. Individual Contribution', 1)
    doc.add_paragraph(
        '[INDIVIDUAL NAME] was responsible for the following components:'
    )
    doc.add_paragraph('')
    doc.add_paragraph('• Seller Analytics Dashboard: Complete implementation of seller KPIs', style='List Bullet')
    doc.add_paragraph('• Revenue Trend Analysis: Monthly revenue visualization and calculations', style='List Bullet')
    doc.add_paragraph('• Top Products Analysis: Product performance metrics and rankings', style='List Bullet')
    doc.add_paragraph('• Order Status Distribution: Status-based order analytics', style='List Bullet')
    doc.add_paragraph('')
    doc.add_paragraph(
        'These components were chosen because they provide critical insights for sellers to understand '
        'their business performance, identify best-selling products, and track revenue trends over time.'
    )
    doc.add_paragraph('')
    
    # 7. Challenges & Learnings
    doc.add_heading('7. Challenges & Learnings', 1)
    doc.add_paragraph('Challenges Encountered:')
    doc.add_paragraph('• Ensuring real-time data accuracy from live database', style='List Bullet')
    doc.add_paragraph('• Optimizing SQL queries for performance with large datasets', style='List Bullet')
    doc.add_paragraph('• Creating meaningful visualizations that convey insights effectively', style='List Bullet')
    doc.add_paragraph('')
    doc.add_paragraph('Key Learnings:')
    doc.add_paragraph('• Direct database queries provide real-time accuracy', style='List Bullet')
    doc.add_paragraph('• Role-based analytics improves user experience', style='List Bullet')
    doc.add_paragraph('• Visual dashboards make data more actionable', style='List Bullet')
    doc.add_paragraph('• Scenario testing validates calculation accuracy', style='List Bullet')
    doc.add_paragraph('')
    
    # 8. Conclusion
    doc.add_heading('8. Conclusion', 1)
    doc.add_paragraph(
        'The CIA-4 project successfully extended the Vastra platform with comprehensive analytics capabilities. '
        'The dashboard provides real-time insights derived directly from the live database, ensuring accuracy '
        'and relevance. The implementation demonstrates effective use of SQL aggregations, data visualization, '
        'and role-based access control for analytics.'
    )
    doc.add_paragraph('')
    
    # 9. AI Usage Declaration
    doc.add_heading('9. AI Usage Declaration', 1)
    doc.add_paragraph(
        'AI tools were used in the following ways during this project:'
    )
    doc.add_paragraph('')
    doc.add_paragraph('Sample Prompts Used:')
    doc.add_paragraph('• "How to calculate KPIs from MySQL database using Python?"', style='List Bullet')
    doc.add_paragraph('• "Create SQL queries for monthly revenue trends"', style='List Bullet')
    doc.add_paragraph('• "Generate Streamlit dashboard with Plotly charts"', style='List Bullet')
    doc.add_paragraph('')
    doc.add_paragraph('AI Outputs:')
    doc.add_paragraph('• SQL query templates for aggregations', style='List Bullet')
    doc.add_paragraph('• Code structure for KPI functions', style='List Bullet')
    doc.add_paragraph('• Visualization examples', style='List Bullet')
    doc.add_paragraph('')
    doc.add_paragraph('Validation:')
    doc.add_paragraph('• All SQL queries were tested against the live database', style='List Bullet')
    doc.add_paragraph('• KPI calculations were verified manually with sample data', style='List Bullet')
    doc.add_paragraph('• Dashboard outputs were cross-checked with database values', style='List Bullet')
    doc.add_paragraph('')
    
    # Save document
    filename = f'CIA4_Report_{student_name.replace(" ", "_")}.docx'
    doc.save(filename)
    return filename


def change_customer_password(email, old_password, new_password):
    """Change customer password"""
    conn = get_connection()
    if not conn:
        return False
    
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT password FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()
        
        if not user:
            st.error("User not found")
            return False
        
        # Verify old password
        if user['password']:
            if not bcrypt.checkpw(old_password.encode('utf-8'), user['password'].encode('utf-8')):
                st.error("❌ Incorrect current password")
                conn.close()
                return False
        
        # Hash new password
        hashed_password = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        # Update password
        cursor.execute("UPDATE users SET password=%s WHERE email=%s", (hashed_password, email))
        conn.commit()
        conn.close()
        return True
    except Error as e:
        st.error(f"Error changing password: {e}")
        if conn:
            conn.close()
        return False


def set_default_test_passwords():
    """Set default password 'password123' for all test customer accounts"""
    conn = get_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        default_password = 'password123'
        hashed_password = bcrypt.hashpw(default_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        # Set password for all test customer accounts
        test_customers = ['satvik@example.com', 'rohit@example.com', 'premium@example.com', 'admin@vastra.com']
        for email in test_customers:
            # Only set if password is NULL
            cursor.execute("UPDATE users SET password=%s WHERE email=%s AND (password IS NULL OR password='')", (hashed_password, email))
        
        conn.commit()
        conn.close()
    except Error as e:
        if conn:
            conn.close()
        pass  # Silently fail if there's an error


def insert_50_users():
    """Insert 50 sample customer users into the database with default password 'password123'.
    Returns (success: bool, added: int, skipped: int) or False on connection failure."""
    conn = get_connection()
    if not conn:
        return False
    db_name = os.getenv("DB_NAME", "vastra")
    try:
        cur = conn.cursor()
        cur.execute("USE `{}`".format(db_name.replace("`", "``")))
        cur.close()
    except Exception:
        pass
    default_password = "password123"
    hashed = bcrypt.hashpw(default_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    # 50 users: full_name, email, phone, address (unique emails)
    users_50 = [
        ("Priya Sharma", "customer01@vastra.com", "9876501001", "MG Road, Bangalore"),
        ("Rahul Verma", "customer02@vastra.com", "9876501002", "Connaught Place, Delhi"),
        ("Anita Patel", "customer03@vastra.com", "9876501003", "Bandra West, Mumbai"),
        ("Vikram Singh", "customer04@vastra.com", "9876501004", "Salt Lake, Kolkata"),
        ("Kavitha Reddy", "customer05@vastra.com", "9876501005", "Jubilee Hills, Hyderabad"),
        ("Suresh Nair", "customer06@vastra.com", "9876501006", "Anna Nagar, Chennai"),
        ("Meera Iyer", "customer07@vastra.com", "9876501007", "Vastrapur, Ahmedabad"),
        ("Rajesh Kumar", "customer08@vastra.com", "9876501008", "Gomti Nagar, Lucknow"),
        ("Deepa Menon", "customer09@vastra.com", "9876501009", "Koramangala, Bangalore"),
        ("Arun Joshi", "customer10@vastra.com", "9876501010", "Andheri East, Mumbai"),
        ("Lakshmi Rao", "customer11@vastra.com", "9876501011", "Saket, Delhi"),
        ("Manoj Gupta", "customer12@vastra.com", "9876501012", "HSR Layout, Bangalore"),
        ("Pooja Desai", "customer13@vastra.com", "9876501013", "Satellite, Ahmedabad"),
        ("Karthik Pillai", "customer14@vastra.com", "9876501014", "T Nagar, Chennai"),
        ("Neha Agarwal", "customer15@vastra.com", "9876501015", "Indiranagar, Bangalore"),
        ("Sanjay Mehta", "customer16@vastra.com", "9876501016", "Powai, Mumbai"),
        ("Divya Krishnan", "customer17@vastra.com", "9876501017", "Karol Bagh, Delhi"),
        ("Amit Shah", "customer18@vastra.com", "9876501018", "Koregaon Park, Pune"),
        ("Shruti Bhat", "customer19@vastra.com", "9876501019", "BTM Layout, Bangalore"),
        ("Rohit Malhotra", "customer20@vastra.com", "9876501020", "Juhu, Mumbai"),
        ("Nidhi Chopra", "customer21@vastra.com", "9876501021", "Rajouri Garden, Delhi"),
        ("Aditya Kapoor", "customer22@vastra.com", "9876501022", "Whitefield, Bangalore"),
        ("Swati Dixit", "customer23@vastra.com", "9876501023", "Borivali West, Mumbai"),
        ("Varun Saxena", "customer24@vastra.com", "9876501024", "Lajpat Nagar, Delhi"),
        ("Riya Nambiar", "customer25@vastra.com", "9876501025", "Marathahalli, Bangalore"),
        ("Akash Trivedi", "customer26@vastra.com", "9876501026", "Thane West, Mumbai"),
        ("Tanvi Rastogi", "customer27@vastra.com", "9876501027", "Dwarka, Delhi"),
        ("Nikhil Banerjee", "customer28@vastra.com", "9876501028", "Park Street, Kolkata"),
        ("Isha Sengupta", "customer29@vastra.com", "9876501029", "Electronic City, Bangalore"),
        ("Karan Oberoi", "customer30@vastra.com", "9876501030", "Gurgaon Sector 29, Gurugram"),
        ("Aisha Khan", "customer31@vastra.com", "9876501031", "Hauz Khas, Delhi"),
        ("Ravi Subramanian", "customer32@vastra.com", "9876501032", "Adyar, Chennai"),
        ("Preeti Venkatesh", "customer33@vastra.com", "9876501033", "JP Nagar, Bangalore"),
        ("Harshad Dave", "customer34@vastra.com", "9876501034", "Navrangpura, Ahmedabad"),
        ("Anjali Gowda", "customer35@vastra.com", "9876501035", "Malleshwaram, Bangalore"),
        ("Vivek Sinha", "customer36@vastra.com", "9876501036", "Noida Sector 18, Noida"),
        ("Sneha Menon", "customer37@vastra.com", "9876501037", "Chembur, Mumbai"),
        ("Gaurav Tiwari", "customer38@vastra.com", "9876501038", "Vasant Kunj, Delhi"),
        ("Pallavi Kulkarni", "customer39@vastra.com", "9876501039", "Baner, Pune"),
        ("Rohan Bhatia", "customer40@vastra.com", "9876501040", "Indore Main, Indore"),
        ("Kritika Jain", "customer41@vastra.com", "9876501041", "C Scheme, Jaipur"),
        ("Abhishek Dutta", "customer42@vastra.com", "9876501042", "New Town, Kolkata"),
        ("Sonali Mukherjee", "customer43@vastra.com", "9876501043", "Ballygunge, Kolkata"),
        ("Rahul Bose", "customer44@vastra.com", "9876501044", "Salt Lake Sector V, Kolkata"),
        ("Tanya Roy", "customer45@vastra.com", "9876501045", "Chandigarh Sector 17, Chandigarh"),
        ("Vishal Chawla", "customer46@vastra.com", "9876501046", "Ludhiana Model Town, Ludhiana"),
        ("Nandini Prasad", "customer47@vastra.com", "9876501047", "Banjara Hills, Hyderabad"),
        ("Siddharth Reddy", "customer48@vastra.com", "9876501048", "Madhapur, Hyderabad"),
        ("Ishita Ghosh", "customer49@vastra.com", "9876501049", "Bhowanipore, Kolkata"),
        ("Ritwik Das", "customer50@vastra.com", "9876501050", "Lake Gardens, Kolkata"),
    ]
    added, skipped = 0, 0
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT email FROM users")
        existing_emails = {row[0] for row in cursor.fetchall()}
        for full_name, email, phone, address in users_50:
            if email in existing_emails:
                skipped += 1
                continue
            cursor.execute(
                "INSERT INTO users (full_name, email, phone, address, password) VALUES (%s, %s, %s, %s, %s)",
                (full_name, email, phone, address, hashed),
            )
            existing_emails.add(email)
            added += 1
            assign_role_to_user(email, "Customer", "Registered Customer", "system")
        conn.commit()
        conn.close()
        return (True, added, skipped)
    except Error as e:
        if conn:
            conn.rollback()
            conn.close()
        try:
            st.error(f"Insert 50 users failed: {e}")
        except Exception:
            pass
        return (False, added, skipped)


def insert_80_orders():
    """Insert 80 sample orders using existing users (customers) and products.
    Each order has a corresponding payment. Returns (success: bool, added: int, message: str) or False on connection failure."""
    conn = get_connection()
    if not conn:
        return False
    db_name = os.getenv("DB_NAME", "vastra")
    try:
        cur = conn.cursor()
        cur.execute("USE `{}`".format(db_name.replace("`", "``")))
        cur.close()
    except Exception:
        pass
    try:
        cursor = conn.cursor(dictionary=True)
        # Customers (email + address) - only users with Customer role
        cursor.execute("""
            SELECT u.email, COALESCE(u.address, 'Default Address') AS address
            FROM users u
            JOIN user_roles ur ON u.email = ur.user_email AND ur.is_active = 1
            JOIN roles r ON ur.role_id = r.id
            WHERE r.role_type = 'Customer'
        """)
        customers = cursor.fetchall()
        # Products (seller_email, name, price, size_options)
        cursor.execute("SELECT seller_email, name, price, size_options FROM products")
        products = cursor.fetchall()
        if not customers or not products:
            conn.close()
            return (False, 0, "Need at least one customer and one product. Insert 50 Users and run Insert Database first.")
        added = 0
        statuses = ["Placed", "Placed", "Placed", "Packed", "Packed", "Shipped", "Delivered", "Delivered"]
        payment_methods = ["Credit Card", "Cash on Delivery", "UPI", "Debit Card"]
        for _ in range(80):
            cust = random.choice(customers)
            prod = random.choice(products)
            customer_email = cust["email"]
            address = (cust["address"] or "Default Address")[:500]
            seller_email = prod["seller_email"]
            product_name = (prod["name"] or "Product")[:100]
            price = float(prod["price"] or 0)
            size_opts = (prod["size_options"] or "S,M,L").strip()
            sizes = [s.strip() for s in size_opts.split(",") if s.strip()]
            selected_size = sizes[random.randint(0, len(sizes) - 1)] if sizes else "M"
            quantity = random.randint(1, 2)
            total_price = round(price * quantity, 2)
            payment_method = random.choice(payment_methods)
            payment_status = "Pending" if payment_method == "Cash on Delivery" else "Completed"
            if payment_method == "Cash on Delivery" and random.random() > 0.5:
                payment_status = "Completed"
            status = random.choice(statuses)
            transaction_id = f"TXN{int(time.time())}{random.randint(10000, 99999)}"
            cursor.execute("""
                INSERT INTO payments (customer_email, amount, payment_method, payment_status, transaction_id)
                VALUES (%s, %s, %s, %s, %s)
            """, (customer_email, total_price, payment_method, payment_status, transaction_id))
            payment_id = cursor.lastrowid
            cursor.execute("""
                INSERT INTO orders (customer_email, seller_email, product_name, selected_size, quantity, total_price, address, payment_id, status, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, DATE_SUB(NOW(), INTERVAL FLOOR(RAND() * 30) DAY))
            """, (customer_email, seller_email, product_name, selected_size, quantity, total_price, address, payment_id, status))
            order_id = cursor.lastrowid
            cursor.execute("UPDATE payments SET order_id=%s WHERE payment_id=%s", (order_id, payment_id))
            cursor.execute("INSERT INTO order_logs (order_id, status) VALUES (%s, %s)", (order_id, "Placed"))
            if status != "Placed":
                cursor.execute("INSERT INTO order_logs (order_id, status) VALUES (%s, %s)", (order_id, status))
            added += 1
        conn.commit()
        conn.close()
        return (True, added, f"Inserted {added} orders with payments. Orders use existing customer addresses and products.")
    except Error as e:
        if conn:
            conn.rollback()
            conn.close()
        try:
            st.error(f"Insert 80 orders failed: {e}")
        except Exception:
            pass
        return (False, 0, str(e))


def ensure_products_seeded():
    """Ensure all products are added to the database. Always checks and adds missing products."""
    conn = get_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        
        # Check current product count
        cursor.execute("SELECT COUNT(*) as count FROM products")
        result = cursor.fetchone()
        current_count = result[0] if result else 0
        
        # Always check and add missing products (not just when count < 60)
        # This ensures all 63 products are present
        # Get list of all expected products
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
        
        # Insert products using INSERT IGNORE to skip duplicates
        # First, get all existing products to avoid duplicates
        cursor.execute("SELECT seller_email, name, category FROM products")
        existing_products = {(row[0], row[1], row[2]) for row in cursor.fetchall()}
        
        added_count = 0
        skipped_count = 0
        error_count = 0
        
        # Insert products one by one with proper error handling
        for product in products:
            seller_email, name, description, price, category, size_options, image_url = product
            
            # Check if product already exists
            if (seller_email, name, category) in existing_products:
                skipped_count += 1
                continue
            
            # Product doesn't exist, insert it
            try:
                cursor.execute("""
                    INSERT INTO products (seller_email, name, description, price, category, size_options, image_url)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, product)
                added_count += 1
                # Add to existing set to avoid duplicate inserts in same batch
                existing_products.add((seller_email, name, category))
            except Error as e:
                # Log error for debugging
                error_count += 1
                print(f"❌ Error inserting product '{name}' from {seller_email} (Category: {category}): {e}")
        
        conn.commit()
        
        # Always log the results
        total_expected = len(products)
        final_count = current_count + added_count
        print(f"📦 Product Seeding Results:")
        print(f"   - Expected products: {total_expected}")
        print(f"   - Previously in DB: {current_count}")
        print(f"   - Added: {added_count}")
        print(f"   - Skipped (duplicates): {skipped_count}")
        print(f"   - Errors: {error_count}")
        print(f"   - Final count: {final_count}")
        
        if added_count > 0:
            print(f"✅ Successfully added {added_count} new products!")
        if error_count > 0:
            print(f"⚠️  {error_count} products failed to insert. Check errors above.")
        
        conn.close()
    except Error as e:
        print(f"Error in ensure_products_seeded: {e}")
        if conn:
            conn.close()

# ============ 4.5. UI NAV HELPERS ============
def _nav_key_for_role(role_type: str) -> str:
    if role_type == "Customer":
        return "customer_menu"
    if role_type == "Seller":
        return "seller_menu"
    if role_type == "Delivery":
        return "delivery_menu"
    if role_type == "Admin":
        return "admin_menu"
    return "menu"

def set_active_menu(role_type: str, menu_label: str) -> None:
    """Set sidebar menu selection programmatically."""
    st.session_state[_nav_key_for_role(role_type)] = menu_label

def render_top_nav(role_type: str, role_name: str, user_email: str) -> None:
    """Top navigation bar (Myntra-inspired) mapped to existing sidebar menus."""
    with st.container():
        st.markdown(
            """
            <style>
            .vastra-topbar {
                background-color: white;
                padding: 0.75rem 1.5rem;
                border-bottom: 1px solid #eee;
            }
            .vastra-brand {
                font-size: 1.4rem;
                font-weight: 700;
                letter-spacing: 0.12em;
            }
            .vastra-top-actions button {
                border-radius: 999px !important;
                padding: 0.35rem 0.9rem !important;
                font-size: 0.85rem !important;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="vastra-topbar">', unsafe_allow_html=True)
        left, middle, right = st.columns([2, 5, 3])

        with left:
            st.markdown(f"<div class='vastra-brand'>VASTRA</div>", unsafe_allow_html=True)
            st.caption(role_name)

        with middle:
            # Customer gets Myntra-like search bar
            if role_type == "Customer":
                st.session_state.setdefault("shop_search", "")
                st.session_state["shop_search"] = st.text_input(
                    "",
                    value=st.session_state["shop_search"],
                    placeholder="Search for products, brands and more",
                    label_visibility="collapsed",
                )
            else:
                st.write("")

        with right:
            # Quick actions map to existing menus (no dead buttons)
            st.markdown('<div class="vastra-top-actions">', unsafe_allow_html=True)
            if role_type == "Customer":
                c1, c2, c3, c4 = st.columns(4)
                with c1:
                    if st.button("Shop", key="topnav_customer_shop"):
                        set_active_menu("Customer", "Shop")
                        st.rerun()
                with c2:
                    if st.button("Wishlist", key="topnav_customer_wishlist"):
                        set_active_menu("Customer", "Wishlist")
                        st.rerun()
                with c3:
                    if st.button("Cart", key="topnav_customer_cart"):
                        set_active_menu("Customer", "Cart")
                        st.rerun()
                with c4:
                    if st.button("Profile", key="topnav_customer_profile"):
                        set_active_menu("Customer", "Customer Details")
                        st.rerun()

            elif role_type == "Seller":
                c1, c2, c3 = st.columns(3)
                with c1:
                    if st.button("Dashboard", key="topnav_seller_dash"):
                        set_active_menu("Seller", "Dashboard")
                        st.rerun()
                with c2:
                    if st.button("Products", key="topnav_seller_products"):
                        set_active_menu("Seller", "Products")
                        st.rerun()
                with c3:
                    if st.button("Analytics", key="topnav_seller_analytics"):
                        set_active_menu("Seller", "Analytics")
                        st.rerun()

            elif role_type == "Delivery":
                c1, c2 = st.columns(2)
                with c1:
                    if st.button("Active", key="topnav_delivery_active"):
                        set_active_menu("Delivery", "Active Deliveries")
                        st.rerun()
                with c2:
                    if st.button("Profile", key="topnav_delivery_profile"):
                        set_active_menu("Delivery", "Profile")
                        st.rerun()

            elif role_type == "Admin":
                c1, c2, c3 = st.columns(3)
                with c1:
                    if st.button("Dashboard", key="topnav_admin_dash"):
                        set_active_menu("Admin", "Dashboard")
                        st.rerun()
                with c2:
                    if st.button("Orders", key="topnav_admin_orders"):
                        set_active_menu("Admin", "Orders")
                        st.rerun()
                with c3:
                    if st.button("System", key="topnav_admin_system"):
                        set_active_menu("Admin", "System")
                        st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("</div>", unsafe_allow_html=True)
        st.divider()

# ============ 4.6. WISHLIST (SESSION-STATE, DB PERSIST ADDED LATER) ============
def _wishlist_key(user_email: str) -> str:
    return f"wishlist_ids::{user_email}"

def get_wishlist_ids(user_email: str) -> set:
    """Load wishlist product IDs for a user from the database (cached in session_state)."""
    key = _wishlist_key(user_email)
    if key in st.session_state and isinstance(st.session_state[key], set):
        return st.session_state[key]

    ids = set()
    conn = get_connection()
    if conn:
        try:
            cursor = conn.cursor()
            cursor.execute(
                "CREATE TABLE IF NOT EXISTS wishlists ("
                "id INT AUTO_INCREMENT PRIMARY KEY,"
                "user_email VARCHAR(100) NOT NULL,"
                "product_id INT NOT NULL,"
                "created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,"
                "UNIQUE KEY unique_user_product (user_email, product_id)"
                ")"
            )
            cursor.execute(
                "SELECT product_id FROM wishlists WHERE user_email=%s",
                (user_email,),
            )
            rows = cursor.fetchall()
            ids = {int(r[0]) for r in rows}
        except Error:
            ids = set()
        finally:
            conn.close()

    st.session_state[key] = ids
    return ids

def is_in_wishlist(user_email: str, product_id: int) -> bool:
    return int(product_id) in get_wishlist_ids(user_email)

def toggle_wishlist(user_email: str, product_id: int) -> bool:
    """Toggle wishlist entry for a user/product in DB and cache."""
    ids = get_wishlist_ids(user_email)
    pid = int(product_id)
    conn = get_connection()
    if not conn:
        # Fallback to in-memory only
        if pid in ids:
            ids.remove(pid)
            return False
        ids.add(pid)
        return True

    try:
        cursor = conn.cursor()
        # Ensure table exists
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS wishlists ("
            "id INT AUTO_INCREMENT PRIMARY KEY,"
            "user_email VARCHAR(100) NOT NULL,"
            "product_id INT NOT NULL,"
            "created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,"
            "UNIQUE KEY unique_user_product (user_email, product_id)"
            ")"
        )

        if pid in ids:
            cursor.execute(
                "DELETE FROM wishlists WHERE user_email=%s AND product_id=%s",
                (user_email, pid),
            )
            conn.commit()
            ids.remove(pid)
            return False
        else:
            cursor.execute(
                "INSERT IGNORE INTO wishlists (user_email, product_id) VALUES (%s, %s)",
                (user_email, pid),
            )
            conn.commit()
            ids.add(pid)
            return True
    except Error:
        return pid in ids
    finally:
        conn.close()

# ============ 4.7. CART HELPERS (DB-BACKED) ============
def _ensure_cart_table(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS cart_items (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_email VARCHAR(100) NOT NULL,
            product_id INT NOT NULL,
            size VARCHAR(50),
            quantity INT NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY unique_user_product_size (user_email, product_id, size)
        )
        """
    )

def get_cart_items_db(user_email: str):
    """Return list of cart rows joined with products for a user."""
    conn = get_connection()
    if not conn:
        return []
    try:
        cursor = conn.cursor(dictionary=True)
        _ensure_cart_table(cursor)
        cursor.execute(
            """
            SELECT 
                ci.product_id,
                ci.size,
                ci.quantity,
                p.name,
                p.price,
                p.seller_email,
                p.image_url
            FROM cart_items ci
            JOIN products p ON ci.product_id = p.id
            WHERE ci.user_email=%s
            ORDER BY ci.created_at DESC
            """,
            (user_email,),
        )
        rows = cursor.fetchall()
        return rows
    except Error:
        return []
    finally:
        conn.close()

def sync_cart_from_db(user_email: str):
    """Load cart from DB into session_state['cart'] and return rows."""
    rows = get_cart_items_db(user_email)
    st.session_state.setdefault("cart", [])
    st.session_state["cart"] = [
        {
            "product_id": r["product_id"],
            "name": r["name"],
            "price": float(r["price"]),
            "seller": r["seller_email"],
            "size": r["size"],
            "quantity": int(r["quantity"]),
        }
        for r in rows
    ]
    return rows

def add_to_cart_db(user_email: str, product_id: int, size: str, qty: int = 1):
    """Increment quantity for a product/size in the user's cart."""
    if qty <= 0:
        return
    conn = get_connection()
    if not conn:
        return
    try:
        cursor = conn.cursor()
        _ensure_cart_table(cursor)
        cursor.execute(
            """
            INSERT INTO cart_items (user_email, product_id, size, quantity)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE quantity = quantity + VALUES(quantity)
            """,
            (user_email, int(product_id), size, int(qty)),
        )
        conn.commit()
    except Error:
        pass
    finally:
        conn.close()

def update_cart_item_db(user_email: str, product_id: int, size: str, qty: int):
    """Set a specific quantity (or delete if zero)."""
    conn = get_connection()
    if not conn:
        return
    try:
        cursor = conn.cursor()
        _ensure_cart_table(cursor)
        if qty <= 0:
            cursor.execute(
                "DELETE FROM cart_items WHERE user_email=%s AND product_id=%s AND size=%s",
                (user_email, int(product_id), size),
            )
        else:
            cursor.execute(
                "UPDATE cart_items SET quantity=%s WHERE user_email=%s AND product_id=%s AND size=%s",
                (int(qty), user_email, int(product_id), size),
            )
        conn.commit()
    except Error:
        pass
    finally:
        conn.close()

def clear_cart_db(user_email: str):
    conn = get_connection()
    if not conn:
        return
    try:
        cursor = conn.cursor()
        _ensure_cart_table(cursor)
        cursor.execute("DELETE FROM cart_items WHERE user_email=%s", (user_email,))
        conn.commit()
    except Error:
        pass
    finally:
        conn.close()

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
                # Set default passwords for test accounts
                set_default_test_passwords()
                # Ensure all products are seeded
                ensure_products_seeded()
                st.success("✅ Database initialized successfully!")
                time.sleep(1)  # Show success message briefly
            except Exception as e:
                st.error(f"❌ Database initialization failed: {e}")
                st.info("Please check your MySQL connection and try refreshing the page.")
                st.stop()

    # Set default passwords for test accounts (runs every app start)
    set_default_test_passwords()
    
    # Ensure products are seeded (runs every app start to add missing products)
    ensure_products_seeded()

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
                **Customer (Password: `password123`):**
                - `satvik@example.com` (Registered Customer) - Password: `password123`
                - `rohit@example.com` (Registered Customer) - Password: `password123`
                - `premium@example.com` (Premium Customer) - Password: `password123`
                
                **Seller (No password required):**
                - `urban@fashion.com` (Basic Seller)
                - `nike@brand.com` (Verified Seller)
                - `premium@seller.com` (Premium Seller)
                
                **Delivery (No password required):**
                - `rider@logistics.com` (Delivery Partner)
                - `super@delivery.com` (Delivery Supervisor)
                
                **Admin (Password: `password123`):**
                - `admin@vastra.com` (Super Admin) - Password: `password123`
                """)
            
            # Create tabs for Login and Registration
            tab1, tab2, tab3, tab4 = st.tabs(["🔐 Login", "📝 New Customer Registration", "🏪 New Seller Registration", "🚚 New Delivery Registration"])
            
            # === LOGIN TAB ===
            with tab1:
                st.subheader("Login to Your Account")
                with st.form("login"):
                    email = st.text_input("Email", "satvik@example.com")
                    role_type = st.selectbox("Role Type", ["Customer", "Seller", "Delivery", "Admin"], 
                                             help="Select the type of account you want to log in as")
                    
                    # Show password field only for customers
                    password = None
                    if role_type == "Customer":
                        password = st.text_input("Password", type="password", 
                                                 help="Enter your password")
                    
                    # Auto-detect role type hint
                    if email and "@" in email:
                        detected_type = find_user_type(email)
                        if detected_type and detected_type != role_type:
                            st.info(f"💡 Tip: '{email}' is registered as a **{detected_type}**. Consider selecting '{detected_type}' as the role type.")
                    
                    if st.form_submit_button("Login", type="primary", use_container_width=True):
                        # For customers, password is required
                        if role_type == "Customer" and not password:
                            st.error("❌ Please enter your password")
                        else:
                            user_role = check_login(email, role_type, password)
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
                    reg_password = st.text_input("Password *", type="password", 
                                                help="Create a secure password (min 6 characters)")
                    reg_confirm_password = st.text_input("Confirm Password *", type="password", 
                                                        help="Re-enter your password to confirm")
                    
                    st.markdown("---")
                    st.caption("By registering, you agree to our Terms & Conditions and Privacy Policy")
                    
                    if st.form_submit_button("🚀 Create Account", type="primary", use_container_width=True):
                        # Validation
                        if not all([reg_name, reg_email, reg_phone, reg_address, reg_password, reg_confirm_password]):
                            st.error("❌ Please fill in all required fields (*)")
                        elif "@" not in reg_email or "." not in reg_email.split("@")[1]:
                            st.error("❌ Please enter a valid email address")
                        elif len(reg_phone) < 10 or not reg_phone.isdigit():
                            st.error("❌ Please enter a valid 10-digit phone number")
                        elif len(reg_name.strip()) < 2:
                            st.error("❌ Please enter a valid name (at least 2 characters)")
                        elif len(reg_address.strip()) < 10:
                            st.error("❌ Please enter a complete delivery address (at least 10 characters)")
                        elif len(reg_password) < 6:
                            st.error("❌ Password must be at least 6 characters long")
                        elif reg_password != reg_confirm_password:
                            st.error("❌ Passwords do not match. Please try again.")
                        else:
                            # Register the customer
                            if register_customer(reg_name.strip(), reg_email.strip().lower(), reg_phone.strip(), reg_address.strip(), reg_password):
                                st.success("✅ Account created successfully! You can now login.")
                                st.balloons()
                                st.info("💡 Switch to the 'Login' tab to access your account.")
                                time.sleep(2)
                                # Auto-switch to login tab (this will be handled by rerun)
                                st.rerun()
            
            # === SELLER REGISTRATION TAB ===
            with tab3:
                st.subheader("Become a Seller")
                st.info("🏪 Start selling on Vastra! Fill in your business details to create your seller account.")
                
                with st.form("register_seller", clear_on_submit=True):
                    seller_brand = st.text_input("Brand/Store Name *", placeholder="e.g., Fashion Hub, Style Store", 
                                                help="Your business or brand name")
                    seller_email = st.text_input("Business Email *", placeholder="business@example.com", 
                                                 help="This will be your login email")
                    seller_phone = st.text_input("Business Phone Number *", placeholder="10-digit mobile number", 
                                                 help="Contact number for business inquiries")
                    seller_warehouse = st.text_area("Warehouse Address *", placeholder="Enter your warehouse/fulfillment center address", 
                                                    height=100, help="Where orders will be shipped from")
                    
                    st.markdown("---")
                    st.caption("By registering as a seller, you agree to our Seller Terms & Conditions and Privacy Policy")
                    
                    if st.form_submit_button("🚀 Register as Seller", type="primary", use_container_width=True):
                        # Validation
                        if not all([seller_brand, seller_email, seller_phone, seller_warehouse]):
                            st.error("❌ Please fill in all required fields (*)")
                        elif "@" not in seller_email or "." not in seller_email.split("@")[1]:
                            st.error("❌ Please enter a valid email address")
                        elif len(seller_phone) < 10 or not seller_phone.isdigit():
                            st.error("❌ Please enter a valid 10-digit phone number")
                        elif len(seller_brand.strip()) < 2:
                            st.error("❌ Please enter a valid brand name (at least 2 characters)")
                        elif len(seller_warehouse.strip()) < 10:
                            st.error("❌ Please enter a complete warehouse address (at least 10 characters)")
                        else:
                            # Register the seller
                            if register_seller(seller_brand.strip(), seller_email.strip().lower(), seller_phone.strip(), seller_warehouse.strip()):
                                st.success("✅ Seller account created successfully! You can now login as a Seller.")
                                st.balloons()
                                st.info("💡 Switch to the 'Login' tab and select 'Seller' as Role Type to access your seller dashboard.")
                                time.sleep(2)
                                st.rerun()
            
            # === DELIVERY REGISTRATION TAB ===
            with tab4:
                st.subheader("Join as Delivery Partner")
                st.info("🚚 Become a delivery partner with Vastra! Fill in your details to start delivering orders.")
                
                with st.form("register_delivery", clear_on_submit=True):
                    delivery_name = st.text_input("Full Name *", placeholder="Enter your full name", 
                                                  help="Your complete name")
                    delivery_email = st.text_input("Email Address *", placeholder="your.email@example.com", 
                                                   help="This will be your login email")
                    delivery_phone = st.text_input("Phone Number *", placeholder="10-digit mobile number", 
                                                   help="Contact number for delivery coordination")
                    delivery_vehicle = st.text_input("Vehicle Number *", placeholder="e.g., MH-01-AB-1234", 
                                                     help="Your vehicle registration number")
                    
                    st.markdown("---")
                    st.caption("By registering as a delivery partner, you agree to our Delivery Partner Terms & Conditions and Privacy Policy")
                    
                    if st.form_submit_button("🚀 Register as Delivery Partner", type="primary", use_container_width=True):
                        # Validation
                        if not all([delivery_name, delivery_email, delivery_phone, delivery_vehicle]):
                            st.error("❌ Please fill in all required fields (*)")
                        elif "@" not in delivery_email or "." not in delivery_email.split("@")[1]:
                            st.error("❌ Please enter a valid email address")
                        elif len(delivery_phone) < 10 or not delivery_phone.isdigit():
                            st.error("❌ Please enter a valid 10-digit phone number")
                        elif len(delivery_name.strip()) < 2:
                            st.error("❌ Please enter a valid name (at least 2 characters)")
                        elif len(delivery_vehicle.strip()) < 5:
                            st.error("❌ Please enter a valid vehicle number (at least 5 characters)")
                        else:
                            # Register the delivery partner
                            if register_delivery(delivery_name.strip(), delivery_email.strip().lower(), delivery_phone.strip(), delivery_vehicle.strip()):
                                st.success("✅ Delivery partner account created successfully! You can now login as a Delivery Partner.")
                                st.balloons()
                                st.info("💡 Switch to the 'Login' tab and select 'Delivery' as Role Type to access your logistics dashboard.")
                                time.sleep(2)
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

        # Global top navigation (mapped to sidebar menus)
        render_top_nav(role_type, role_name, user)

        # === CUSTOMER ===
        if role_type == "Customer":
            # Always sync cart from DB for customers
            sync_cart_from_db(user)
            # Include Wishlist in customer menu so top-nav selections are always valid
            menu_options = ["Shop", "Wishlist", "Cart", "My Orders", "Customer Details", "Analytics"]
            menu = st.sidebar.radio("Menu", menu_options, key="customer_menu")
            # Map "Customer Details" to "Profile" for internal processing
            if menu == "Customer Details":
                menu = "Profile"
            
            if menu == "Shop":
                if has_permission(user, role_type, 'product.view'):
                    st.subheader("New Arrivals")

                    # Persist shop UI state
                    st.session_state.setdefault("shop_page", 1)
                    st.session_state.setdefault("shop_sort", "Newest")
                    st.session_state.setdefault("shop_brands", [])
                    st.session_state.setdefault("shop_price", None)

                    # Filter controls (sidebar)
                    cat = st.selectbox("Category", ["All", "Men", "Women", "Kids"], key="shop_category")

                    # Load filter metadata
                    conn_meta = get_connection()
                    brand_options = []
                    min_price, max_price = 0.0, 0.0
                    if conn_meta:
                        try:
                            cur = conn_meta.cursor()
                            cur.execute("SELECT DISTINCT seller_email FROM products ORDER BY seller_email")
                            brand_options = [r[0] for r in cur.fetchall() if r and r[0]]
                            cur.execute("SELECT COALESCE(MIN(price),0), COALESCE(MAX(price),0) FROM products")
                            min_price, max_price = cur.fetchone()
                        finally:
                            conn_meta.close()

                    with st.sidebar.expander("Filters", expanded=True):
                        selected_brands = st.multiselect(
                            "Brand (Seller)",
                            options=brand_options,
                            default=st.session_state.get("shop_brands", []),
                        )
                        st.session_state["shop_brands"] = selected_brands

                        if max_price and max_price > 0:
                            default_range = st.session_state.get("shop_price")
                            if not default_range:
                                default_range = (float(min_price), float(max_price))
                            price_range = st.slider(
                                "Price range (₹)",
                                min_value=float(min_price),
                                max_value=float(max_price),
                                value=(float(default_range[0]), float(default_range[1])),
                            )
                            st.session_state["shop_price"] = price_range
                        else:
                            price_range = None

                        sort = st.selectbox(
                            "Sort",
                            ["Newest", "Price: Low to High", "Price: High to Low", "Name: A to Z"],
                            index=["Newest", "Price: Low to High", "Price: High to Low", "Name: A to Z"].index(
                                st.session_state.get("shop_sort", "Newest")
                            ),
                        )
                        st.session_state["shop_sort"] = sort

                    search = st.session_state.get("shop_search", "").strip() or None
                    page_size = 20
                    page = int(st.session_state.get("shop_page", 1))
                    if page < 1:
                        page = 1
                        st.session_state["shop_page"] = 1

                    # Query products (paged)
                    pmin, pmax = (None, None)
                    if price_range:
                        pmin, pmax = float(price_range[0]), float(price_range[1])

                    products, total = fetch_products_with_total(
                        category=cat,
                        user_email=user,
                        user_type=role_type,
                        search=search,
                        seller_emails=selected_brands or None,
                        price_min=pmin,
                        price_max=pmax,
                        sort=sort,
                        limit=page_size,
                        offset=(page - 1) * page_size,
                    )

                    total_pages = max(1, (int(total) + page_size - 1) // page_size)
                    if page > total_pages:
                        page = total_pages
                        st.session_state["shop_page"] = page

                    st.caption(f"Showing {len(products)} of {total} products")

                    # Pagination controls
                    pcol1, pcol2, pcol3 = st.columns([1, 2, 1])
                    with pcol1:
                        if st.button("← Prev", disabled=(page <= 1), key="shop_prev"):
                            st.session_state["shop_page"] = max(1, page - 1)
                            st.rerun()
                    with pcol2:
                        st.write(f"Page {page} of {total_pages}")
                    with pcol3:
                        if st.button("Next →", disabled=(page >= total_pages), key="shop_next"):
                            st.session_state["shop_page"] = min(total_pages, page + 1)
                            st.rerun()

                    if not products:
                        st.info("No products match your filters.")
                    else:
                        products_per_row = 4
                        for row_start in range(0, len(products), products_per_row):
                            row_products = products[row_start:row_start + products_per_row]
                            cols = st.columns(products_per_row)

                            for col_idx, p in enumerate(row_products):
                                with cols[col_idx]:
                                    with st.container(border=True):
                                        image_url = p.get('image_url', '') or ''
                                        if not image_url or image_url.strip() == "":
                                            image_url = "https://via.placeholder.com/400x500/cccccc/666666?text=No+Image"

                                        try:
                                            st.image(image_url, use_container_width=True, caption="")
                                        except Exception:
                                            st.image(
                                                "https://via.placeholder.com/400x500/cccccc/666666?text=Image+Error",
                                                use_container_width=True,
                                                caption="",
                                            )

                                        st.write(f"**{p['name']}**")
                                        st.caption(f"{p['category']} • {p.get('seller_email','')}")
                                        st.write(f"**₹{p['price']}**")

                                        sizes = (p.get('size_options') or "").split(',')
                                        sizes = [s.strip() for s in sizes if s.strip()]
                                        if not sizes:
                                            sizes = ["One Size"]
                                        size = st.selectbox("Size", sizes, key=f"s_{p['id']}")

                                        b1, b2, b3 = st.columns(3)
                                        with b1:
                                            if st.button("View", key=f"view_{p['id']}"):
                                                st.session_state["selected_product_id"] = p["id"]
                                                st.session_state["selected_size"] = size
                                                st.rerun()
                                        with b2:
                                            heart = "♥" if is_in_wishlist(user, p["id"]) else "♡"
                                            if st.button(heart, key=f"wish_{p['id']}"):
                                                toggle_wishlist(user, p["id"])
                                                st.toast("Wishlist updated")
                                                st.rerun()
                                        with b3:
                                            if st.button("Bag", key=f"add_{p['id']}"):
                                                add_to_cart_db(user, p["id"], size, 1)
                                                sync_cart_from_db(user)
                                                st.toast("Added to Bag!")

                    # Product Detail View (inline panel)
                    selected_id = st.session_state.get("selected_product_id")
                    if selected_id:
                        product = get_product_by_id(selected_id, user, role_type)
                        if not product:
                            st.warning("Product not found or unavailable.")
                            st.session_state["selected_product_id"] = None
                        else:
                            st.divider()
                            st.subheader("Product Details")
                            with st.container(border=True):
                                left, right = st.columns([1, 2])
                                with left:
                                    img = product.get("image_url") or ""
                                    if not img.strip():
                                        img = "https://via.placeholder.com/400x500/cccccc/666666?text=No+Image"
                                    st.image(img, use_container_width=True)
                                with right:
                                    st.markdown(f"### {product['name']}")
                                    st.caption(f"Category: {product.get('category','')} • Seller: {product.get('seller_email','')}")
                                    st.markdown(f"**₹{product['price']}**")
                                    st.write(product.get("description", ""))

                                    sizes = (product.get('size_options') or "").split(',')
                                    sizes = [s.strip() for s in sizes if s.strip()]
                                    if not sizes:
                                        sizes = ["One Size"]

                                    default_size = st.session_state.get("selected_size")
                                    if default_size not in sizes:
                                        default_size = sizes[0]
                                    pdp_size = st.selectbox(
                                        "Select size",
                                        sizes,
                                        index=sizes.index(default_size),
                                        key=f"pdp_size_{product['id']}",
                                    )
                                    qty = st.number_input(
                                        "Quantity",
                                        min_value=1,
                                        max_value=10,
                                        value=1,
                                        step=1,
                                        key=f"pdp_qty_{product['id']}",
                                    )

                                    w1, w2, w3 = st.columns(3)
                                    with w1:
                                        wish_label = "Remove Wishlist" if is_in_wishlist(user, product["id"]) else "Add Wishlist"
                                        if st.button(wish_label, key=f"pdp_wish_{product['id']}"):
                                            toggle_wishlist(user, product["id"])
                                            st.toast("Wishlist updated")
                                            st.rerun()
                                    with w2:
                                        if st.button("Add to Bag", type="primary", key=f"pdp_add_{product['id']}"):
                                            add_to_cart_db(user, product["id"], pdp_size, int(qty))
                                            sync_cart_from_db(user)
                                            st.success("Added to bag.")
                                            st.session_state["selected_product_id"] = None
                                            st.rerun()
                                    with w3:
                                        if st.button("Close", key=f"pdp_close_{product['id']}"):
                                            st.session_state["selected_product_id"] = None
                                            st.rerun()
                elif menu == "Wishlist":
                    st.subheader("My Wishlist")
                    ids = list(get_wishlist_ids(user))
                    if not ids:
                        st.info("Your wishlist is empty. Browse the shop and tap the heart icon to add products.")
                    else:
                        conn_w = get_connection()
                        if not conn_w:
                            st.error("Unable to load wishlist products (database connection failed).")
                        else:
                            try:
                                cursor_w = conn_w.cursor(dictionary=True)
                                placeholders = ",".join(["%s"] * len(ids))
                                cursor_w.execute(
                                    f"SELECT * FROM products WHERE id IN ({placeholders}) ORDER BY id DESC",
                                    tuple(ids),
                                )
                                rows = cursor_w.fetchall()
                            finally:
                                conn_w.close()

                            if not rows:
                                st.info("Wishlist items are no longer available.")
                            else:
                                for p in rows:
                                    with st.container(border=True):
                                        col1, col2, col3 = st.columns([1, 3, 1])
                                        with col1:
                                            img = p.get("image_url") or ""
                                            if not img.strip():
                                                img = "https://via.placeholder.com/400x500/cccccc/666666?text=No+Image"
                                            st.image(img, width=140)
                                        with col2:
                                            st.write(f"**{p['name']}**")
                                            st.caption(f"{p.get('category','')} • {p.get('seller_email','')}")
                                            st.write(f"**₹{p['price']}**")
                                            st.write(p.get("description", ""))
                                        with col3:
                                            sizes = (p.get('size_options') or "").split(',')
                                            sizes = [s.strip() for s in sizes if s.strip()]
                                            if not sizes:
                                                sizes = ["One Size"]
                                            size = st.selectbox(
                                                "Size",
                                                sizes,
                                                key=f"wish_size_{p['id']}",
                                            )
                                            if st.button("Add to Bag", key=f"wish_add_{p['id']}"):
                                                add_to_cart_db(user, p["id"], size, 1)
                                                sync_cart_from_db(user)
                                                st.toast("Added to Bag!")
                                            if st.button("Remove", key=f"wish_rm_{p['id']}"):
                                                toggle_wishlist(user, p["id"])
                                                st.toast("Removed from wishlist")
                                                st.rerun()
                else:
                    st.error("You don't have permission to view products")

            elif menu == "Cart":
                st.subheader("Shopping Bag 🛍️")
                # Reload cart from DB to ensure latest quantities
                cart_rows = sync_cart_from_db(user)
                if not cart_rows:
                    st.info("Your bag is empty.")
                else:
                    # Allow quantity updates and item removal
                    for item in cart_rows:
                        c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
                        with c1:
                            st.write(f"**{item['name']}**")
                            st.caption(f"Size: {item['size']} • Seller: {item['seller_email']}")
                        with c2:
                            st.write(f"₹{float(item['price']):.2f}")
                        with c3:
                            new_qty = st.number_input(
                                "Qty",
                                min_value=1,
                                max_value=10,
                                value=int(item['quantity']),
                                key=f"cart_qty_{item['product_id']}_{item['size']}",
                            )
                        with c4:
                            if st.button("Update", key=f"cart_upd_{item['product_id']}_{item['size']}"):
                                update_cart_item_db(user, item["product_id"], item["size"], int(new_qty))
                                sync_cart_from_db(user)
                                st.rerun()
                            if st.button("Remove", key=f"cart_rm_{item['product_id']}_{item['size']}"):
                                update_cart_item_db(user, item["product_id"], item["size"], 0)
                                sync_cart_from_db(user)
                                st.rerun()

                    # Summary table
                    cart_df = pd.DataFrame(
                        [
                            {
                                "name": r["name"],
                                "size": r["size"],
                                "price": float(r["price"]),
                                "quantity": int(r["quantity"]),
                                "line_total": float(r["price"]) * int(r["quantity"]),
                            }
                            for r in cart_rows
                        ]
                    )
                    st.dataframe(cart_df[["name", "size", "price", "quantity", "line_total"]], use_container_width=True)
                    
                    total_amount = cart_df['line_total'].sum()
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
                            set_active_menu("Customer", "Customer Details")
                            st.rerun()
                    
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
                                # Idempotency key prevents duplicate orders on reruns/double clicks
                                checkout_key = f"chk_{int(time.time())}_{random.randint(100000, 999999)}"
                                st.session_state["checkout_last_key"] = checkout_key

                                with st.spinner("Processing checkout..."):
                                    time.sleep(0.7)  # Simulate payment/checkout latency
                                    transaction_id = f"TXN{int(time.time())}{random.randint(1000, 9999)}"

                                    result = place_order(
                                        user,
                                        st.session_state["cart"],
                                        addr,
                                        payment_method,
                                        transaction_id,
                                        idempotency_key=checkout_key,
                                    )

                                    if result and result.get("ok"):
                                        pay_status = result.get("payment_status") or ("Pending" if payment_method == "Cash on Delivery" else "Completed")
                                        order_ids = result.get("order_ids") or []
                                        txn = result.get("transaction_id") or transaction_id

                                        # Persist confirmation across reruns (so success isn't lost after st.rerun)
                                        st.session_state["last_checkout_confirmation"] = {
                                            "order_ids": order_ids,
                                            "transaction_id": txn,
                                            "payment_method": payment_method,
                                            "payment_status": pay_status,
                                            "amount": float(total_amount),
                                            "address": addr,
                                            "created_at": time.time(),
                                        }

                                        if payment_method == "Cash on Delivery":
                                            st.success(f"✅ Order placed! Pay on delivery. Reference: {txn}")
                                        else:
                                            st.success(f"✅ Payment Successful! Transaction ID: {txn}")
                                            st.balloons()

                                        # Show summary
                                        st.info(f"""
                                        **Checkout Summary:**
                                        - Amount: ₹{total_amount:.2f}
                                        - Method: {payment_method}
                                        - Transaction ID: {txn}
                                        - Payment Status: {pay_status}
                                        - Orders: {', '.join([str(x) for x in order_ids]) if order_ids else 'Created'}
                                        """)

                                        # Clear cart in DB and session
                                        clear_cart_db(user)
                                        st.session_state["cart"] = []
                                        time.sleep(1.2)
                                        st.rerun()
                                    else:
                                        msg = (result or {}).get("message") if isinstance(result, dict) else None
                                        if msg == "checkout_in_progress":
                                            st.warning("Checkout is already in progress. Please wait a moment and refresh the cart.")
                                        else:
                                            st.error("Checkout failed. Please try again.")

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

                                if o['status'] == 'Placed':
                                    if st.button("Cancel order", key=f"cancel_order_{o['order_id']}"):
                                        update_status(o['order_id'], 'Cancelled', user_email=user, user_type=role_type)

                                with st.expander("📍 Track order"):
                                    timeline = get_order_timeline(o["order_id"])
                                    if not timeline:
                                        st.info("No tracking updates yet.")
                                    else:
                                        pretty = {
                                            "Placed": "Order placed",
                                            "Packed": "Packed by seller",
                                            "Shipped": "Handed to delivery partner",
                                            "Out for Delivery": "Out for delivery",
                                            "Delivered": "Delivered",
                                            "Cancelled": "Cancelled",
                                        }
                                        for t in timeline:
                                            ts = t.get("updated_at")
                                            ts_str = ts.strftime("%Y-%m-%d %H:%M") if hasattr(ts, "strftime") else str(ts)
                                            st.write(f"- **{pretty.get(t.get('status'), t.get('status'))}** — {ts_str}")

                                    # OTP for Proof of Delivery (demo): customer shares this with delivery partner
                                    if o.get("status") == "Out for Delivery":
                                        otp = get_customer_delivery_otp(o["order_id"], user)
                                        if otp:
                                            st.info(f"🔐 **Delivery OTP (share with rider): `{otp}`**")
                                            st.caption("This OTP is required to mark the order as Delivered.")
                                            if st.button("🔄 Regenerate OTP", key=f"regen_otp_{o['order_id']}"):
                                                ttl = int(get_system_config("pod_otp_ttl_minutes", 1440) or 1440)
                                                new_otp = regenerate_delivery_otp(o["order_id"], ttl_minutes=ttl)
                                                if new_otp:
                                                    log_audit(user, 'pod_otp_regenerated', 'Order', o['order_id'], None, 'OTP Regenerated')
                                                    st.success(f"New OTP generated: `{new_otp}`")
                                                    st.rerun()
                                                else:
                                                    st.error("Unable to regenerate OTP (DB error).")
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
                                    set_active_menu("Customer", "My Orders")
                                    st.rerun()
                                
                                st.markdown("### Change Password")
                                with st.expander("🔒 Change Password"):
                                    with st.form("change_password_form"):
                                        old_password = st.text_input("Current Password *", type="password")
                                        new_password = st.text_input("New Password *", type="password", 
                                                                    help="Minimum 6 characters")
                                        confirm_new_password = st.text_input("Confirm New Password *", type="password")
                                        
                                        if st.form_submit_button("💾 Update Password", type="primary"):
                                            if not all([old_password, new_password, confirm_new_password]):
                                                st.error("Please fill in all password fields")
                                            elif len(new_password) < 6:
                                                st.error("New password must be at least 6 characters long")
                                            elif new_password != confirm_new_password:
                                                st.error("New passwords do not match")
                                            else:
                                                if change_customer_password(user, old_password, new_password):
                                                    st.success("✅ Password updated successfully!")
                                                    time.sleep(1)
                                                    st.rerun()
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
            
            elif menu == "Analytics":
                if has_permission(user, role_type, 'analytics.view.own'):
                    st.title("📊 My Shopping Analytics")
                    
                    kpis = get_customer_kpis(user)
                    if kpis:
                        # KPI Cards
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.metric("Total Spent", f"₹{kpis['total_spent']:.2f}")
                        with col2:
                            st.metric("Total Orders", kpis['total_orders'])
                        with col3:
                            st.metric("Avg Order Value", f"₹{kpis['avg_order_value']:.2f}")
                        
                        st.divider()
                        
                        # Charts
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            st.subheader("Orders by Status")
                            if kpis['orders_by_status']:
                                status_df = pd.DataFrame(kpis['orders_by_status'])
                                fig = px.pie(status_df, values='count', names='status',
                                            title="My Order Status")
                                st.plotly_chart(fig, use_container_width=True)
                            else:
                                st.info("No order data available")
                        
                        with col2:
                            st.subheader("Monthly Spending Trend")
                            if kpis['monthly_spending']:
                                monthly_df = pd.DataFrame(kpis['monthly_spending'])
                                fig = px.line(monthly_df, x='month', y='spent',
                                            title="Spending Over Time",
                                            labels={'spent': 'Amount Spent (₹)', 'month': 'Month'})
                                st.plotly_chart(fig, use_container_width=True)
                            else:
                                st.info("No spending data available")
                        
                        st.divider()
                        
                        # Favorite Categories
                        st.subheader("Favorite Categories")
                        if kpis['favorite_categories']:
                            cat_df = pd.DataFrame(kpis['favorite_categories'])
                            st.dataframe(cat_df, use_container_width=True)
                        else:
                            st.info("No category data available")
                    else:
                        st.error("Unable to fetch analytics data")
                else:
                    st.error("You don't have permission to view analytics")

        # === SELLER ===
        elif role_type == "Seller":
            menu = st.sidebar.radio("Menu", ["Dashboard", "Add Product", "Products", "Orders", "Analytics"], key="seller_menu")
            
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
                                    if update_status(o['order_id'], "Packed", None, user, role_type):
                                        st.success("✅ Order packed successfully!")
                                        time.sleep(1)
                                        st.rerun()
                            elif o['status'] == 'Packed':
                                # Get available delivery partners
                                delivery_partners = get_available_delivery_partners()
                                
                                if not delivery_partners:
                                    st.warning("⚠️ No delivery partners available. Please contact administrator.")
                                else:
                                    # Create a form for delivery partner selection
                                    with st.form(f"ship_form_{o['order_id']}", clear_on_submit=False):
                                        # Create options for selectbox
                                        partner_options = ["Select Delivery Partner"] + [
                                            f"{p['name']} ({p['email']}) - {p['vehicle_no']}" 
                                            for p in delivery_partners
                                        ]
                                        
                                        selected_partner = st.selectbox(
                                            "Assign to Delivery Partner *",
                                            partner_options,
                                            key=f"partner_select_{o['order_id']}",
                                            help="Select a delivery partner to assign this order"
                                        )
                                        
                                        col_btn1, col_btn2 = st.columns(2)
                                        
                                        with col_btn1:
                                            ship_btn = st.form_submit_button("🚚 Ship Order", type="primary", use_container_width=True)
                                        with col_btn2:
                                            cancel_btn = st.form_submit_button("Cancel", use_container_width=True)
                                        
                                        if ship_btn:
                                            if selected_partner == "Select Delivery Partner":
                                                st.error("❌ Please select a delivery partner before shipping the order.")
                                            else:
                                                # Extract email from selected option
                                                selected_email = selected_partner.split("(")[1].split(")")[0]
                                                
                                                # Update order status and assign delivery partner
                                                if update_status(o['order_id'], "Shipped", selected_email, user, role_type):
                                                    # Get delivery partner name for confirmation
                                                    partner_name = next((p['name'] for p in delivery_partners if p['email'] == selected_email), "Unknown")
                                                    st.success(f"✅ Order shipped and assigned to {partner_name}!")
                                                    st.balloons()
                                                    time.sleep(1)
                                                    st.rerun()
                            else:
                                c3.success("In Transit")
                                # Show assigned delivery partner if exists
                                if o.get('delivery_email'):
                                    conn = get_connection()
                                    if conn:
                                        cursor = conn.cursor(dictionary=True)
                                        cursor.execute("SELECT name FROM delivery_partners WHERE email=%s", (o['delivery_email'],))
                                        partner = cursor.fetchone()
                                        conn.close()
                                        if partner:
                                            c3.caption(f"Assigned to: {partner['name']}")
            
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
                    st.title("📊 Seller Analytics Dashboard")
                    
                    kpis = get_seller_kpis(user)
                    if kpis:
                        # KPI Cards
                        col1, col2, col3, col4 = st.columns(4)
                        with col1:
                            st.metric("Total Revenue", f"₹{kpis['total_revenue']:.2f}")
                        with col2:
                            st.metric("Total Orders", kpis['total_orders'])
                        with col3:
                            st.metric("Completed Orders", kpis['completed_orders'])
                        with col4:
                            st.metric("Avg Order Value", f"₹{kpis['avg_order_value']:.2f}")
                        
                        st.divider()
                        
                        # Charts Row 1
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            st.subheader("Orders by Status")
                            if kpis['orders_by_status']:
                                status_df = pd.DataFrame(kpis['orders_by_status'])
                                fig = px.pie(status_df, values='count', names='status', 
                                            title="Order Status Distribution")
                                st.plotly_chart(fig, use_container_width=True)
                            else:
                                st.info("No order status data available")
                        
                        with col2:
                            st.subheader("Monthly Revenue Trend")
                            if kpis['monthly_revenue']:
                                monthly_df = pd.DataFrame(kpis['monthly_revenue'])
                                fig = px.bar(monthly_df, x='month', y='revenue', 
                                           title="Revenue by Month",
                                           labels={'revenue': 'Revenue (₹)', 'month': 'Month'})
                                st.plotly_chart(fig, use_container_width=True)
                            else:
                                st.info("No monthly revenue data available")
                        
                        st.divider()
                        
                        # Top Products
                        st.subheader("Top Products by Revenue")
                        if kpis['top_products']:
                            top_products_df = pd.DataFrame(kpis['top_products'])
                            st.dataframe(top_products_df, use_container_width=True)
                            
                            # Bar chart for top products
                            fig = px.bar(top_products_df, x='product_name', y='revenue',
                                       title="Top Products Revenue",
                                       labels={'revenue': 'Revenue (₹)', 'product_name': 'Product'})
                            st.plotly_chart(fig, use_container_width=True)
                        else:
                            st.info("No product data available")
                        
                        st.divider()
                        
                        # Additional Metrics
                        col1, col2 = st.columns(2)
                        with col1:
                            st.metric("Conversion Rate", f"{kpis['conversion_rate']:.1f}%")
                        with col2:
                            st.info(f"💡 This dashboard updates in real-time as orders are placed and completed.")
                    else:
                        st.error("Unable to fetch analytics data")
                else:
                    st.error("You don't have permission to view analytics")

        # === DELIVERY ===
        elif role_type == "Delivery":
            menu = st.sidebar.radio("Menu", ["Active Deliveries", "Delivery History", "Statistics", "Profile"], key="delivery_menu")
            
            if menu == "Active Deliveries":
                st.subheader("🚚 Active Deliveries")
                orders = get_orders(user, role_type, user, role_type)
                active_orders = [o for o in orders if o['status'] in ['Shipped', 'Out for Delivery', 'RTO Initiated']]
                
                if not active_orders:
                    st.info("📦 No active deliveries at the moment.")
                else:
                    for o in active_orders:
                        with st.container(border=True):
                            col1, col2, col3 = st.columns([2, 1, 1])
                            
                            with col1:
                                st.write(f"**Order #{o['order_id']}**")
                                st.write(f"**Product:** {o['product_name']} (Size: {o['selected_size']})")
                                st.write(f"**Quantity:** {o['quantity']}")
                                st.write(f"**Amount:** ₹{o['total_price']}")
                                
                                # Get customer contact info
                                conn = get_connection()
                                if conn:
                                    cursor = conn.cursor(dictionary=True)
                                    cursor.execute("SELECT full_name, phone FROM users WHERE email=%s", (o['customer_email'],))
                                    customer = cursor.fetchone()
                                    conn.close()
                                    
                                    if customer:
                                        st.write(f"**Customer:** {customer['full_name']}")
                                        st.write(f"**📞 Contact:** {customer['phone']}")
                                
                                st.write(f"**📍 Delivery Address:** {o['address']}")
                                
                                # Payment info
                                if o.get('payment_method'):
                                    payment_icon = "💳" if o.get('payment_status') == 'Completed' else "⏳"
                                    st.caption(f"{payment_icon} Payment: {o['payment_method']} ({o.get('payment_status', 'Pending')})")
                            
                            with col2:
                                status_color = "orange" if o['status'] == 'Shipped' else "blue"
                                st.markdown(f"<span style='color:{status_color}; font-size: 1.2em;'><b>{o['status']}</b></span>", unsafe_allow_html=True)
                                st.caption(f"Created: {o['created_at'].strftime('%Y-%m-%d %H:%M') if hasattr(o['created_at'], 'strftime') else str(o['created_at'])}")
                            
                            with col3:
                                if o['status'] == 'Shipped':
                                    st.info("📦 Ready for Pickup")
                                    if st.button("✅ Pickup Order", key=f"pick_{o['order_id']}", type="primary", use_container_width=True):
                                        if update_status(o['order_id'], "Out for Delivery", user, user, role_type):
                                            st.success("✅ Order picked up! Status updated to 'Out for Delivery'")
                                            time.sleep(1)
                                            st.rerun()

                                    with st.expander("⚠️ Pickup issue / reschedule"):
                                        pickup_reason = st.selectbox(
                                            "Reason",
                                            [
                                                "Seller not ready",
                                                "Shop closed / not reachable",
                                                "Parcel damaged at pickup",
                                                "Wrong item / mismatch",
                                                "Other",
                                            ],
                                            key=f"pick_reason_{o['order_id']}",
                                        )
                                        pickup_notes = st.text_area(
                                            "Notes (optional)",
                                            placeholder="Add details for operations/audit...",
                                            key=f"pick_notes_{o['order_id']}",
                                        )
                                        rcol1, rcol2 = st.columns(2)
                                        with rcol1:
                                            reschedule_date = st.date_input(
                                                "Reschedule date",
                                                value=datetime.now().date(),
                                                key=f"pick_resched_date_{o['order_id']}",
                                            )
                                        with rcol2:
                                            reschedule_time = st.time_input(
                                                "Reschedule time",
                                                value=datetime.now().time().replace(second=0, microsecond=0),
                                                key=f"pick_resched_time_{o['order_id']}",
                                            )
                                        scheduled_dt = datetime.combine(reschedule_date, reschedule_time)

                                        b1, b2 = st.columns(2)
                                        with b1:
                                            if st.button("📝 Log pickup issue", key=f"log_pick_{o['order_id']}", use_container_width=True):
                                                ok = record_delivery_event(
                                                    o["order_id"],
                                                    stage="Pickup",
                                                    outcome="Failed",
                                                    reason_code=pickup_reason,
                                                    notes=pickup_notes,
                                                    scheduled_for=scheduled_dt,
                                                    actor_email=user,
                                                )
                                                if ok:
                                                    st.toast("Pickup issue logged")
                                                    st.rerun()
                                                else:
                                                    st.error("Could not log pickup issue (DB error).")
                                        with b2:
                                            if st.button("↩️ Initiate RTO", key=f"rto_pick_{o['order_id']}", use_container_width=True):
                                                # Use RTO for serious issues like damage/mismatch/refusal at pickup
                                                record_delivery_event(
                                                    o["order_id"],
                                                    stage="Pickup",
                                                    outcome="RTO",
                                                    reason_code=pickup_reason,
                                                    notes=pickup_notes,
                                                    scheduled_for=None,
                                                    actor_email=user,
                                                )
                                                update_status(o["order_id"], "RTO Initiated", None, user, role_type)
                                
                                elif o['status'] == 'Out for Delivery':
                                    st.warning("🚚 In Transit")
                                    
                                    # Delivery proof section
                                    with st.expander("📸 Mark as Delivered"):
                                        delivery_notes = st.text_area("Delivery Notes (Optional)", 
                                                                    placeholder="e.g., Delivered to customer, left at door, etc.",
                                                                    key=f"notes_{o['order_id']}")

                                        otp_input = st.text_input(
                                            "Delivery OTP *",
                                            placeholder="Enter 6-digit OTP from customer",
                                            key=f"otp_{o['order_id']}",
                                        )
                                        
                                        if st.button("✅ Mark Delivered", key=f"del_{o['order_id']}", type="primary", use_container_width=True):
                                            ok, reason, attempts, max_attempts = verify_and_consume_delivery_otp(o["order_id"], otp_input)
                                            if not ok:
                                                auto_rto = bool(get_system_config("pod_auto_rto_on_max_attempts", True))
                                                if reason == "otp_invalid" and auto_rto and attempts >= max_attempts:
                                                    # Admin-safe auto escalation: move to RTO via normal status update permission checks
                                                    record_delivery_event(
                                                        o["order_id"],
                                                        stage="Delivery",
                                                        outcome="RTO",
                                                        reason_code="OTP Max Attempts",
                                                        notes=f"Auto-RTO after {attempts} failed OTP attempts",
                                                        scheduled_for=None,
                                                        actor_email=user,
                                                    )
                                                    log_audit(user, 'pod_otp_max_attempts', 'Order', o['order_id'], None, f"Auto-RTO after {attempts} failed OTP attempts")
                                                    update_status(o["order_id"], "RTO Initiated", None, user, role_type)
                                                    st.stop()

                                                msg_map = {
                                                    "missing_otp": "Please enter the OTP.",
                                                    "otp_not_found": "OTP not generated yet for this order.",
                                                    "otp_expired": "OTP expired. Ask customer to refresh / regenerate.",
                                                    "otp_already_used": "OTP already used for this order.",
                                                    "otp_invalid": f"Invalid OTP. Failed attempts: {attempts}/{max_attempts}",
                                                    "db_connection_failed": "Database connection failed.",
                                                    "db_error": "Unable to verify OTP (DB error).",
                                                }
                                                st.error(msg_map.get(reason, "Unable to verify OTP."))
                                                st.stop()

                                            if update_status(o['order_id'], "Delivered", None, user, role_type):
                                                # Log delivery notes if provided
                                                if delivery_notes:
                                                    log_audit(user, 'delivery_completed', 'Order', o['order_id'], 
                                                             o['status'], f"Delivered - Notes: {delivery_notes}")
                                                log_audit(user, 'pod_otp_verified', 'Order', o['order_id'], None, 'OTP Verified')
                                                st.success("✅ Order marked as delivered!")
                                                st.balloons()
                                                time.sleep(1)
                                                st.rerun()

                                    with st.expander("⚠️ Delivery issue / reschedule / RTO"):
                                        issue = st.selectbox(
                                            "Issue type",
                                            [
                                                "Customer unreachable",
                                                "Address issue",
                                                "Customer requested reschedule",
                                                "Customer refused delivery",
                                                "Damaged in transit",
                                                "Other",
                                            ],
                                            key=f"del_issue_{o['order_id']}",
                                        )
                                        issue_notes = st.text_area(
                                            "Notes (optional)",
                                            placeholder="Add details (call attempts, landmark, etc.)",
                                            key=f"del_issue_notes_{o['order_id']}",
                                        )
                                        dcol1, dcol2 = st.columns(2)
                                        with dcol1:
                                            resched_date = st.date_input(
                                                "Next attempt date",
                                                value=datetime.now().date(),
                                                key=f"del_resched_date_{o['order_id']}",
                                            )
                                        with dcol2:
                                            resched_time = st.time_input(
                                                "Next attempt time",
                                                value=datetime.now().time().replace(second=0, microsecond=0),
                                                key=f"del_resched_time_{o['order_id']}",
                                            )
                                        next_dt = datetime.combine(resched_date, resched_time)

                                        max_attempts = int(get_system_config("max_delivery_attempts", 3) or 3)
                                        failed_attempts = count_failed_delivery_attempts(o["order_id"], stage="Delivery")
                                        st.caption(f"Failed delivery attempts: {failed_attempts} / {max_attempts}")

                                        cbtn1, cbtn2 = st.columns(2)
                                        with cbtn1:
                                            if st.button("📝 Log failed attempt", key=f"log_del_fail_{o['order_id']}", use_container_width=True):
                                                ok = record_delivery_event(
                                                    o["order_id"],
                                                    stage="Delivery",
                                                    outcome="Failed",
                                                    reason_code=issue,
                                                    notes=issue_notes,
                                                    scheduled_for=next_dt,
                                                    actor_email=user,
                                                )
                                                if ok:
                                                    st.toast("Delivery attempt logged")
                                                    st.rerun()
                                                else:
                                                    st.error("Could not log delivery attempt (DB error).")
                                        with cbtn2:
                                            if st.button("↩️ Initiate RTO", key=f"rto_del_{o['order_id']}", use_container_width=True):
                                                record_delivery_event(
                                                    o["order_id"],
                                                    stage="Delivery",
                                                    outcome="RTO",
                                                    reason_code=issue,
                                                    notes=issue_notes,
                                                    scheduled_for=None,
                                                    actor_email=user,
                                                )
                                                update_status(o["order_id"], "RTO Initiated", None, user, role_type)

                                elif o["status"] == "RTO Initiated":
                                    st.error("↩️ RTO Initiated")
                                    st.caption("This order is marked for return-to-origin. Contact Admin/Seller for next steps.")

                            # Latest operational note (if any)
                            latest_event = get_latest_delivery_event(o["order_id"])
                            if latest_event:
                                ts = latest_event.get("created_at")
                                ts_str = ts.strftime("%Y-%m-%d %H:%M") if hasattr(ts, "strftime") else str(ts)
                                sched = latest_event.get("scheduled_for")
                                sched_str = (
                                    sched.strftime("%Y-%m-%d %H:%M") if hasattr(sched, "strftime") else (str(sched) if sched else "")
                                )
                                extra = f" • Next: {sched_str}" if sched_str else ""
                                st.caption(
                                    f"Last update: {latest_event.get('stage')} • {latest_event.get('outcome')} • {latest_event.get('reason_code') or ''} ({ts_str}){extra}"
                                )
                            
                            st.divider()
            
            elif menu == "Delivery History":
                st.subheader("📋 Delivery History")
                conn = get_connection()
                if conn:
                    cursor = conn.cursor(dictionary=True)
                    cursor.execute("""SELECT o.*, p.payment_method, p.transaction_id, p.payment_status 
                                    FROM orders o 
                                    LEFT JOIN payments p ON o.payment_id = p.payment_id 
                                    WHERE o.delivery_email=%s AND o.status='Delivered'
                                    ORDER BY o.created_at DESC""", (user,))
                    history = cursor.fetchall()
                    conn.close()
                    
                    if not history:
                        st.info("📭 No delivery history yet.")
                    else:
                        st.metric("Total Deliveries", len(history))
                        
                        for o in history:
                            with st.container(border=True):
                                col1, col2 = st.columns([3, 1])
                                
                                with col1:
                                    st.write(f"**Order #{o['order_id']}** - {o['product_name']}")
                                    st.caption(f"Delivered to: {o['address']}")
                                    st.caption(f"Customer: {o['customer_email']}")
                                    
                                    # Get customer name
                                    conn = get_connection()
                                    if conn:
                                        cursor = conn.cursor(dictionary=True)
                                        cursor.execute("SELECT full_name FROM users WHERE email=%s", (o['customer_email'],))
                                        customer = cursor.fetchone()
                                        conn.close()
                                        if customer:
                                            st.caption(f"Customer Name: {customer['full_name']}")
                                
                                with col2:
                                    st.success("✅ Delivered")
                                    st.write(f"**₹{o['total_price']}**")
                                    delivery_date = o['created_at'].strftime('%Y-%m-%d') if hasattr(o['created_at'], 'strftime') else str(o['created_at'])[:10]
                                    st.caption(f"Date: {delivery_date}")
            
            elif menu == "Statistics":
                st.subheader("📊 Delivery Statistics")
                conn = get_connection()
                if conn:
                    cursor = conn.cursor(dictionary=True)
                    
                    # Total deliveries
                    cursor.execute("SELECT COUNT(*) as total FROM orders WHERE delivery_email=%s AND status='Delivered'", (user,))
                    total_delivered = cursor.fetchone()['total']
                    
                    # Active deliveries
                    cursor.execute("SELECT COUNT(*) as total FROM orders WHERE delivery_email=%s AND status IN ('Shipped', 'Out for Delivery', 'RTO Initiated')", (user,))
                    active = cursor.fetchone()['total']
                    
                    # Total revenue delivered
                    cursor.execute("SELECT SUM(total_price) as total FROM orders WHERE delivery_email=%s AND status='Delivered'", (user,))
                    revenue = cursor.fetchone()['total'] or 0
                    
                    # Deliveries this week
                    cursor.execute("""SELECT COUNT(*) as total FROM orders 
                                    WHERE delivery_email=%s AND status='Delivered' 
                                    AND created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)""", (user,))
                    this_week = cursor.fetchone()['total']
                    
                    # Deliveries this month
                    cursor.execute("""SELECT COUNT(*) as total FROM orders 
                                    WHERE delivery_email=%s AND status='Delivered' 
                                    AND created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)""", (user,))
                    this_month = cursor.fetchone()['total']
                    
                    # Average delivery value
                    cursor.execute("SELECT AVG(total_price) as avg FROM orders WHERE delivery_email=%s AND status='Delivered'", (user,))
                    avg_value = cursor.fetchone()['avg'] or 0
                    
                    conn.close()
                    
                    # Display metrics
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("Total Deliveries", total_delivered)
                        st.metric("Active Deliveries", active)
                    with col2:
                        st.metric("Total Revenue Delivered", f"₹{revenue:.2f}")
                        st.metric("Avg Order Value", f"₹{avg_value:.2f}")
                    with col3:
                        st.metric("This Week", this_week)
                        st.metric("This Month", this_month)
                    
                    # Performance chart data
                    st.divider()
                    st.write("**📈 Recent Performance**")
                    
                    conn = get_connection()
                    if conn:
                        cursor = conn.cursor(dictionary=True)
                        cursor.execute("""SELECT DATE(created_at) as date, COUNT(*) as count 
                                        FROM orders 
                                        WHERE delivery_email=%s AND status='Delivered' 
                                        AND created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
                                        GROUP BY DATE(created_at)
                                        ORDER BY date DESC""", (user,))
                        performance = cursor.fetchall()
                        conn.close()
                        
                        if performance:
                            df = pd.DataFrame(performance)
                            st.bar_chart(df.set_index('date')['count'])
                        else:
                            st.info("No delivery data for the last 30 days.")
            
            elif menu == "Profile":
                st.subheader("👤 Delivery Partner Profile")
                conn = get_connection()
                if conn:
                    cursor = conn.cursor(dictionary=True)
                    cursor.execute("SELECT * FROM delivery_partners WHERE email=%s", (user,))
                    profile = cursor.fetchone()
                    
                    if profile:
                        col1, col2 = st.columns([2, 1])
                        
                        with col1:
                            st.write(f"**Name:** {profile['name']}")
                            st.write(f"**Email:** {profile['email']}")
                            st.write(f"**Phone:** {profile['phone']}")
                            st.write(f"**Vehicle Number:** {profile['vehicle_no']}")
                            st.write(f"**Status:** {profile['status']}")
                        
                        with col2:
                            # Quick stats
                            cursor.execute("SELECT COUNT(*) as total FROM orders WHERE delivery_email=%s AND status='Delivered'", (user,))
                            total = cursor.fetchone()['total']
                            st.metric("Total Deliveries", total)
                            
                            cursor.execute("SELECT COUNT(*) as active FROM orders WHERE delivery_email=%s AND status IN ('Shipped', 'Out for Delivery', 'RTO Initiated')", (user,))
                            active = cursor.fetchone()['active']
                            st.metric("Active Deliveries", active)
                        
                        conn.close()
                    else:
                        st.error("Profile not found")
                        conn.close()

        # === ADMIN ===
        elif role_type == "Admin":
            menu = st.sidebar.radio(
                "Menu",
                ["Dashboard", "Database Explorer", "Sellers", "Analytics", "Supply Chain", "System", "Audit Logs"],
                key="admin_menu",
            )
            
            if menu == "Dashboard":
                st.title("🔐 Admin Dashboard")
                st.write(f"**Role:** {role_name}")
                
                # Database insertion: one button for products + users + orders
                st.subheader("📊 Database Management")
                st.caption("**Insert Database** populates: Products + 50 Users + 80 Orders (with payments). User login password: **password123**.")
                if st.button("Insert Database", type="primary", key="admin_insert_db"):
                    progress = st.progress(0)
                    status_placeholder = st.empty()
                    products_ok, users_added, users_skipped, orders_added, orders_msg = False, 0, 0, 0, ""
                    # 1. Products
                    status_placeholder.info("Inserting products...")
                    progress.progress(20)
                    result_prod = insert_sample_scenario_data()
                    if isinstance(result_prod, tuple) and result_prod[0]:
                        products_ok = True
                    elif result_prod:
                        products_ok = True
                    # 2. Users
                    status_placeholder.info("Inserting 50 users...")
                    progress.progress(50)
                    result_usr = insert_50_users()
                    if isinstance(result_usr, tuple) and result_usr[0]:
                        users_added, users_skipped = result_usr[1], result_usr[2]
                    # 3. Orders (needs products + users)
                    status_placeholder.info("Inserting 80 orders (with payments)...")
                    progress.progress(80)
                    result_ord = insert_80_orders()
                    if isinstance(result_ord, tuple) and result_ord[0]:
                        orders_added = result_ord[1]
                        orders_msg = result_ord[2]
                    progress.progress(100)
                    status_placeholder.empty()
                    # One clear summary
                    parts = []
                    if products_ok:
                        parts.append("products")
                    if result_usr is not False and isinstance(result_usr, tuple):
                        parts.append(f"**{users_added}** users (skipped {users_skipped} existing)")
                    if result_ord is not False and isinstance(result_ord, tuple) and result_ord[0]:
                        parts.append(f"**{orders_added}** orders with payments")
                    if products_ok and parts:
                        st.success("✅ **Database populated:** " + " · ".join(parts) + ". User password: **password123**. View in **Existing Dataset** below or **Database Explorer**.")
                        if result_ord is not False and isinstance(result_ord, tuple) and not result_ord[0]:
                            st.warning(f"Orders: {orders_msg}")
                    elif not products_ok:
                        st.error("❌ Failed to insert products. Check database connection.")
                    else:
                        st.warning(f"⚠️ Products inserted. Users: {users_added} added, {users_skipped} skipped. Orders: {orders_msg}")
                    time.sleep(2)
                    st.rerun()
                
                st.divider()
                
                # Show metrics based on permissions
                if has_permission(user, role_type, 'order.view.all'):
                    conn = get_connection()
                    if conn:
                        cursor = conn.cursor()
                        cursor.execute("SELECT COUNT(*) FROM orders")
                        total_orders = cursor.fetchone()[0]
                        st.metric("Total Orders", total_orders)
                        conn.close()
                
                # Existing dataset on Dashboard (users, products, orders, payments)
                st.subheader("📋 Existing Dataset (Live from DB)")
                conn_dash = get_connection()
                if conn_dash:
                    try:
                        cursor_dash = conn_dash.cursor(dictionary=True)
                        limit = 500
                        
                        with st.expander("👥 Users", expanded=False):
                            cursor_dash.execute(
                                "SELECT id, full_name, email, phone, address FROM users ORDER BY id DESC LIMIT %s",
                                (limit,),
                            )
                            users_rows = cursor_dash.fetchall()
                            if users_rows:
                                st.caption(f"Showing {len(users_rows)} users (latest first)")
                                st.dataframe(users_rows, use_container_width=True, hide_index=True)
                            else:
                                st.info("No users in the database yet. Use **Insert Database** above to seed.")
                        
                        with st.expander("🛍️ Products", expanded=True):
                            cursor_dash.execute(
                                "SELECT id, seller_email, name, category, price, size_options, image_url FROM products ORDER BY id DESC LIMIT %s",
                                (limit,),
                            )
                            products_rows = cursor_dash.fetchall()
                            if products_rows:
                                st.caption(f"Showing {len(products_rows)} products (latest first)")
                                st.dataframe(products_rows, use_container_width=True, hide_index=True)
                            else:
                                st.info("No products in the database yet. Use **Insert Database** to seed.")
                        
                        with st.expander("📦 Orders", expanded=False):
                            cursor_dash.execute(
                                """
                                SELECT o.order_id, o.created_at, o.status, o.customer_email, o.seller_email,
                                       o.product_name, o.selected_size, o.quantity, o.total_price, o.address
                                FROM orders o
                                ORDER BY o.created_at DESC
                                LIMIT %s
                                """,
                                (limit,),
                            )
                            orders_rows = cursor_dash.fetchall()
                            if orders_rows:
                                st.caption(f"Showing {len(orders_rows)} orders (latest first)")
                                st.dataframe(orders_rows, use_container_width=True, hide_index=True)
                            else:
                                st.info("No orders yet.")
                        
                        with st.expander("💳 Payments", expanded=False):
                            cursor_dash.execute(
                                """
                                SELECT payment_id, order_id, customer_email, amount, payment_method,
                                       payment_status, transaction_id, payment_date
                                FROM payments
                                ORDER BY payment_date DESC
                                LIMIT %s
                                """,
                                (limit,),
                            )
                            payments_rows = cursor_dash.fetchall()
                            if payments_rows:
                                st.caption(f"Showing {len(payments_rows)} payments (latest first)")
                                st.dataframe(payments_rows, use_container_width=True, hide_index=True)
                            else:
                                st.info("No payments yet.")
                    except Error as e:
                        st.error(f"Could not load dataset: {e}")
                    finally:
                        try:
                            conn_dash.close()
                        except Exception:
                            pass
                else:
                    st.warning("Database connection failed. Cannot show existing dataset.")

            elif menu == "Database Explorer":
                if has_permission(user, role_type, "system.audit") or has_permission(user, role_type, "analytics.view.platform") or has_permission(user, role_type, "order.view.all"):
                    st.title("🗄️ Admin Database Explorer")
                    st.caption("Browse live MySQL tables (existing + newly inserted).")

                    tables = _admin_list_tables()
                    if not tables:
                        st.error("Database connection failed or no tables found.")
                    else:
                        # Quick totals
                        st.subheader("Quick totals")
                        key_tables = ["products", "orders", "payments", "users", "sellers", "delivery_partners"]
                        cols = st.columns(len(key_tables))
                        for idx, t in enumerate(key_tables):
                            with cols[idx]:
                                if t in tables:
                                    dfc = _admin_query(f"SELECT COUNT(*) AS cnt FROM `{t}`", ())
                                    cols[idx].metric(t, int(dfc["cnt"].iloc[0]) if not dfc.empty else 0)
                                else:
                                    cols[idx].metric(t, "—")

                        st.divider()

                        view_tab1, view_tab2, view_tab3 = st.tabs(["🔎 Browse Table", "🧩 Joined Views", "📤 Export"])

                        with view_tab1:
                            st.subheader("Browse any table")
                            tcol1, tcol2, tcol3, tcol4 = st.columns([2, 2, 1, 1])
                            with tcol1:
                                selected_table = st.selectbox("Table", options=sorted(tables), key="dbx_table")
                            with tcol2:
                                search = st.text_input("Search (text columns)", value="", key="dbx_search")
                            with tcol3:
                                page_size = st.selectbox("Page size", [25, 50, 100, 200], index=1, key="dbx_ps")
                            with tcol4:
                                show_sensitive = st.checkbox("Show sensitive", value=False, help="Unmask sensitive columns like OTPs", key="dbx_sensitive")

                            st.session_state.setdefault("dbx_page", 1)
                            total_df, total_count, sql_rows = None, 0, ""
                            df, total_count, sql_rows = _admin_fetch_table_page(
                                selected_table,
                                int(st.session_state["dbx_page"]),
                                int(page_size),
                                search=search,
                                show_sensitive=show_sensitive,
                            )

                            max_pages = max(1, (int(total_count) + int(page_size) - 1) // int(page_size))
                            if st.session_state["dbx_page"] > max_pages:
                                st.session_state["dbx_page"] = max_pages

                            p1, p2, p3 = st.columns([1, 2, 1])
                            with p1:
                                if st.button("← Prev", disabled=(st.session_state["dbx_page"] <= 1), key="dbx_prev"):
                                    st.session_state["dbx_page"] = max(1, int(st.session_state["dbx_page"]) - 1)
                                    st.rerun()
                            with p2:
                                st.write(f"Page {st.session_state['dbx_page']} of {max_pages} • Rows: {total_count}")
                            with p3:
                                if st.button("Next →", disabled=(st.session_state["dbx_page"] >= max_pages), key="dbx_next"):
                                    st.session_state["dbx_page"] = min(max_pages, int(st.session_state["dbx_page"]) + 1)
                                    st.rerun()

                            st.dataframe(df, use_container_width=True, hide_index=True)

                            # SQL transparency
                            where_hint = "Search filters apply to text columns via LIKE."
                            with st.expander("SQL used for this table page"):
                                st.caption(where_hint)
                                st.code(sql_rows.strip() if sql_rows else f"SELECT * FROM `{selected_table}` ...")

                            with st.expander("Table schema (DESCRIBE)"):
                                schema_rows = _admin_table_columns(selected_table)
                                if schema_rows:
                                    st.dataframe(pd.DataFrame(schema_rows), use_container_width=True, hide_index=True)
                                else:
                                    st.info("Unable to load schema.")

                        with view_tab2:
                            st.subheader("Joined views (business-friendly)")

                            st.markdown("**Orders + Payments (latest 500)**")
                            sql_join_orders = """
                            SELECT o.order_id, o.created_at, o.status,
                                   o.customer_email, o.seller_email, o.delivery_email,
                                   o.product_name, o.selected_size, o.quantity, o.total_price,
                                   p.payment_method, p.payment_status, p.transaction_id, p.amount
                            FROM orders o
                            LEFT JOIN payments p ON p.payment_id = o.payment_id
                            ORDER BY o.created_at DESC
                            LIMIT 500
                            """
                            join_df = _admin_query(sql_join_orders, ())
                            st.dataframe(join_df, use_container_width=True, hide_index=True)
                            _sql_block("Orders + Payments", sql_join_orders, ())

                            st.divider()
                            st.markdown("**Latest delivery exceptions (delivery_attempts)**")
                            if "delivery_attempts" in tables:
                                sql_da = """
                                SELECT *
                                FROM delivery_attempts
                                ORDER BY created_at DESC, id DESC
                                LIMIT 500
                                """
                                da_df = _admin_query(sql_da, ())
                                st.dataframe(da_df, use_container_width=True, hide_index=True)
                                _sql_block("Delivery attempts", sql_da, ())
                            else:
                                st.info("No delivery_attempts table found yet.")

                        with view_tab3:
                            st.subheader("Export")
                            st.caption("Download current table page as CSV.")
                            if selected_table:
                                if df is None or df.empty:
                                    st.info("No rows on this page to export.")
                                else:
                                    st.download_button(
                                        f"⬇️ Download {selected_table}_page.csv",
                                        data=df.to_csv(index=False).encode("utf-8"),
                                        file_name=f"{selected_table}_page.csv",
                                        mime="text/csv",
                                    )
                else:
                    st.error("You don't have permission to access Database Explorer")
            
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
            
            elif menu == "Sellers":
                if has_permission(user, role_type, 'seller.manage') or has_permission(user, role_type, 'user.view.other'):
                    st.subheader("🏪 Seller Management")
                    
                    conn = get_connection()
                    if conn:
                        cursor = conn.cursor(dictionary=True)
                        
                        # Seller Statistics
                        col1, col2, col3 = st.columns(3)
                        cursor.execute("SELECT COUNT(*) as count FROM sellers")
                        total_sellers = cursor.fetchone()['count']
                        col1.metric("Total Sellers", total_sellers)
                        
                        cursor.execute("""
                            SELECT COUNT(DISTINCT s.email) as count 
                            FROM sellers s
                            JOIN user_roles ur ON s.email = ur.user_email
                            JOIN roles r ON ur.role_id = r.id
                            WHERE ur.is_active = TRUE AND r.role_type = 'Seller'
                        """)
                        active_sellers = cursor.fetchone()['count']
                        col2.metric("Active Sellers", active_sellers)
                        
                        cursor.execute("""
                            SELECT COUNT(DISTINCT p.seller_email) as count 
                            FROM products p
                        """)
                        sellers_with_products = cursor.fetchone()['count']
                        col3.metric("Sellers with Products", sellers_with_products)
                        
                        st.divider()
                        
                        # Seller List with Details
                        cursor.execute("""
                            SELECT 
                                s.id,
                                s.brand_name,
                                s.email,
                                s.phone,
                                s.warehouse_addr,
                                r.role_name,
                                COUNT(DISTINCT p.id) as product_count,
                                COUNT(DISTINCT o.order_id) as total_orders,
                                COALESCE(SUM(o.total_price), 0) as total_revenue
                            FROM sellers s
                            LEFT JOIN user_roles ur ON s.email = ur.user_email AND ur.is_active = TRUE
                            LEFT JOIN roles r ON ur.role_id = r.id
                            LEFT JOIN products p ON s.email = p.seller_email
                            LEFT JOIN orders o ON s.email = o.seller_email
                            GROUP BY s.id, s.brand_name, s.email, s.phone, s.warehouse_addr, r.role_name
                            ORDER BY s.id DESC
                        """)
                        sellers = cursor.fetchall()
                        
                        if sellers:
                            st.subheader("All Sellers")
                            
                            # Display sellers in cards
                            for seller in sellers:
                                with st.container(border=True):
                                    col1, col2, col3 = st.columns([2, 1, 1])
                                    
                                    with col1:
                                        st.write(f"**{seller['brand_name']}**")
                                        st.caption(f"Email: {seller['email']}")
                                        st.caption(f"Phone: {seller['phone']}")
                                        st.caption(f"Warehouse: {seller['warehouse_addr']}")
                                        if seller['role_name']:
                                            st.caption(f"Role: {seller['role_name']}")
                                    
                                    with col2:
                                        st.metric("Products", seller['product_count'] or 0)
                                        st.metric("Orders", seller['total_orders'] or 0)
                                    
                                    with col3:
                                        st.metric("Revenue", f"₹{seller['total_revenue']:.2f}")
                                    
                                    st.divider()
                            
                            # Also show as dataframe
                            st.subheader("Seller Data Table")
                            # Prepare simplified dataframe
                            seller_df = pd.DataFrame([{
                                'ID': s['id'],
                                'Brand Name': s['brand_name'],
                                'Email': s['email'],
                                'Phone': s['phone'],
                                'Role': s['role_name'] or 'No Role',
                                'Products': s['product_count'] or 0,
                                'Orders': s['total_orders'] or 0,
                                'Revenue': f"₹{s['total_revenue']:.2f}"
                            } for s in sellers])
                            st.dataframe(seller_df, use_container_width=True, hide_index=True)
                        else:
                            st.info("No sellers found in the database.")
                        
                        conn.close()
                    else:
                        st.error("Database connection failed")
                else:
                    st.error("You don't have permission to view sellers")
            
            elif menu == "Analytics":
                if has_permission(user, role_type, 'analytics.view.platform'):
                    st.title("📊 Admin Control Tower (Analytics)")

                    # Ensure optional operational tables exist for analytics queries
                    try:
                        conn_e = get_connection()
                        if conn_e:
                            cur_e = conn_e.cursor()
                            _ensure_delivery_attempts_table(cur_e)
                            _ensure_delivery_otps_table(cur_e)
                            _ensure_checkout_attempts_table(cur_e)
                            conn_e.commit()
                            conn_e.close()
                    except Exception:
                        pass

                    st.caption("All widgets below are generated from live MySQL queries.")

                    # Global filters
                    f1, f2, f3 = st.columns([1, 1, 2])
                    with f1:
                        start_date = st.date_input("From", value=(datetime.now().date() - timedelta(days=30)), key="admin_ana_from")
                    with f2:
                        end_date = st.date_input("To", value=datetime.now().date(), key="admin_ana_to")
                    with f3:
                        refresh = st.button("🔄 Refresh cache", help="Force refresh cached analytics queries")
                    if refresh:
                        try:
                            st.cache_data.clear()
                        except Exception:
                            pass

                    start_dt, end_dt = _to_dt_bounds(start_date, end_date)
                    params_window = (start_dt, end_dt)
                    # Previous period (same length) for MoM comparison
                    days_diff = (end_date - start_date).days or 30
                    end_prev = start_date - timedelta(days=1)
                    start_prev = end_prev - timedelta(days=days_diff)
                    start_dt_prev, end_dt_prev = _to_dt_bounds(start_prev, end_prev)
                    params_prev = (start_dt_prev, end_dt_prev)

                    # ---------- EXECUTIVE SUMMARY (Top of dashboard) ----------
                    st.markdown("---")
                    st.subheader("📌 Executive Summary")
                    st.caption("High-level snapshot for CXOs. All metrics respect the date filter above.")
                    sql_gmv = """
                    SELECT COALESCE(SUM(total_price), 0) AS gmv FROM orders
                    WHERE status='Delivered' AND created_at BETWEEN %s AND %s
                    """
                    sql_orders = """
                    SELECT COUNT(*) AS orders FROM orders WHERE created_at BETWEEN %s AND %s
                    """
                    sql_aov = """
                    SELECT COALESCE(AVG(total_price), 0) AS aov FROM orders WHERE created_at BETWEEN %s AND %s
                    """
                    sql_customers = "SELECT COUNT(DISTINCT email) AS customers FROM users"
                    sql_sellers = "SELECT COUNT(DISTINCT email) AS sellers FROM sellers"
                    sql_fulfilment = """
                    SELECT COUNT(CASE WHEN status='Delivered' THEN 1 END) AS delivered,
                           COUNT(CASE WHEN status NOT IN ('Cancelled','RTO Initiated') THEN 1 END) AS eligible
                    FROM orders WHERE created_at BETWEEN %s AND %s
                    """
                    sql_pay_success = """
                    SELECT COUNT(CASE WHEN payment_status='Completed' THEN 1 END) AS completed, COUNT(*) AS total
                    FROM payments WHERE payment_date BETWEEN %s AND %s
                    """
                    gmv_df = _admin_query(sql_gmv, params_window)
                    orders_df = _admin_query(sql_orders, params_window)
                    aov_df = _admin_query(sql_aov, params_window)
                    customers_df = _admin_query(sql_customers, ())
                    sellers_df = _admin_query(sql_sellers, ())
                    fulfil_df = _admin_query(sql_fulfilment, params_window)
                    pay_ok_df = _admin_query(sql_pay_success, params_window)
                    gmv_prev = _admin_query(sql_gmv, params_prev)
                    orders_prev = _admin_query(sql_orders, params_prev)
                    gmv_val = float(gmv_df['gmv'].iloc[0]) if not gmv_df.empty else 0
                    orders_val = int(orders_df['orders'].iloc[0]) if not orders_df.empty else 0
                    gmv_prev_val = float(gmv_prev['gmv'].iloc[0]) if not gmv_prev.empty else 0
                    orders_prev_val = int(orders_prev['orders'].iloc[0]) if not orders_prev.empty else 0
                    delta_gmv = ((gmv_val - gmv_prev_val) / gmv_prev_val * 100) if gmv_prev_val else None
                    delta_orders = ((orders_val - orders_prev_val) / orders_prev_val * 100) if orders_prev_val else None
                    delivered = int(fulfil_df['delivered'].iloc[0]) if not fulfil_df.empty and 'delivered' in fulfil_df.columns else 0
                    eligible = int(fulfil_df['eligible'].iloc[0]) if not fulfil_df.empty and 'eligible' in fulfil_df.columns else 0
                    fulfilment_pct = (delivered / eligible * 100) if eligible else 0
                    pay_ok = int(pay_ok_df['completed'].iloc[0]) if not pay_ok_df.empty and 'completed' in pay_ok_df.columns else 0
                    pay_tot = int(pay_ok_df['total'].iloc[0]) if not pay_ok_df.empty and 'total' in pay_ok_df.columns else 0
                    payment_success_pct = (pay_ok / pay_tot * 100) if pay_tot else 0
                    k1, k2, k3, k4, k5, k6 = st.columns(6)
                    k1.metric("GMV (Delivered)", f"₹{gmv_val:,.2f}", f"{delta_gmv:+.1f}% vs prev" if delta_gmv is not None else None)
                    k2.metric("Orders", f"{orders_val:,}", f"{delta_orders:+.1f}% vs prev" if delta_orders is not None else None)
                    k3.metric("AOV", f"₹{float(aov_df['aov'].iloc[0]) if not aov_df.empty else 0:,.2f}", None)
                    k4.metric("Customers", int(customers_df['customers'].iloc[0]) if not customers_df.empty else 0, None)
                    k5.metric("Fulfilment %", f"{fulfilment_pct:.1f}%", None)
                    k6.metric("Payment success %", f"{payment_success_pct:.1f}%", None)
                    # Key insights (2–3 bullets)
                    insight_bullets = []
                    if delta_gmv is not None and delta_gmv != 0:
                        insight_bullets.append(f"**GMV** is {delta_gmv:+.1f}% vs previous period.")
                    if delta_orders is not None and delta_orders != 0:
                        insight_bullets.append(f"**Orders** are {delta_orders:+.1f}% vs previous period.")
                    sql_top_cat_insight = """
                    SELECT COALESCE(p.category,'Unknown') AS category, COALESCE(SUM(o.total_price),0) AS revenue
                    FROM orders o LEFT JOIN products p ON p.name=o.product_name AND p.seller_email=o.seller_email
                    WHERE o.created_at BETWEEN %s AND %s GROUP BY COALESCE(p.category,'Unknown') ORDER BY revenue DESC LIMIT 1
                    """
                    top_cat_df = _admin_query(sql_top_cat_insight, params_window)
                    if not top_cat_df.empty and top_cat_df['revenue'].iloc[0] > 0:
                        top_cat = top_cat_df['category'].iloc[0]
                        insight_bullets.append(f"**Top category by revenue:** {top_cat}.")
                    if fulfilment_pct < 80 and eligible > 0:
                        insight_bullets.append(f"**Fulfilment rate** is below 80%; review Operations tab.")
                    if payment_success_pct < 90 and pay_tot > 0:
                        insight_bullets.append(f"**Payment success** below 90%; check Finance tab.")
                    if insight_bullets:
                        with st.expander("💡 Key insights (decision-support)"):
                            for b in insight_bullets[:5]:
                                st.markdown(f"- {b}")
                    st.markdown("---")

                    tab_overview, tab_ops, tab_finance, tab_sellers, tab_products, tab_quality = st.tabs(
                        ["📌 Overview", "🛠️ Operations", "💳 Finance", "🏪 Sellers", "🛍️ Products", "🧪 Data Quality"]
                    )

                    # -------------------- OVERVIEW (Trend → Drivers → Pipeline → Detail) --------------------
                    with tab_overview:
                        st.subheader("Platform snapshot & trend")

                        c1, c2, c3, c4, c5 = st.columns(5)
                        c1.metric("GMV (Delivered)", f"₹{gmv_val:,.2f}")
                        c2.metric("Orders", orders_val)
                        c3.metric("AOV", f"₹{float(aov_df['aov'].iloc[0]) if not aov_df.empty else 0:,.2f}")
                        c4.metric("Customers", int(customers_df['customers'].iloc[0]) if not customers_df.empty else 0)
                        c5.metric("Sellers", int(sellers_df['sellers'].iloc[0]) if not sellers_df.empty else 0)

                        with st.expander("Show SQL for KPI cards"):
                            _sql_block("GMV (Delivered)", sql_gmv, params_window)
                            _sql_block("Orders count", sql_orders, params_window)
                            _sql_block("AOV", sql_aov, params_window)
                            _sql_block("Customers count", sql_customers, ())
                            _sql_block("Sellers count", sql_sellers, ())
                            st.caption("**For MySQL Workbench / SQuirreL:** Use literal dates (no `%s`). Example for GMV with current dashboard date range:")
                            workbench_gmv = f"""USE vastra;

SELECT COALESCE(SUM(total_price), 0) AS gmv
FROM orders
WHERE status = 'Delivered'
  AND created_at BETWEEN '{start_dt:%Y-%m-%d %H:%M:%S}' AND '{end_dt:%Y-%m-%d %H:%M:%S}';"""
                            st.code(workbench_gmv, language="sql")

                        st.divider()
                        st.subheader("Trend analysis (revenue & orders over time)")
                        sql_rev_trend = """
                        SELECT DATE_FORMAT(created_at, '%Y-%m') AS month, COALESCE(SUM(total_price),0) AS revenue, COUNT(*) AS orders
                        FROM orders WHERE created_at BETWEEN %s AND %s
                        GROUP BY DATE_FORMAT(created_at, '%Y-%m') ORDER BY month
                        """
                        rev_df = _admin_query(sql_rev_trend, params_window)
                        if rev_df.empty:
                            st.info("No revenue trend data in the selected window.")
                        else:
                            fig = go.Figure()
                            fig.add_trace(go.Scatter(x=rev_df["month"], y=rev_df["revenue"], name="Revenue (₹)", line=dict(width=2), mode="lines+markers"))
                            fig.add_trace(go.Scatter(x=rev_df["month"], y=rev_df["orders"], name="Orders", yaxis="y2", line=dict(width=2), mode="lines+markers"))
                            fig.update_layout(title="Revenue & order trend (line chart)", xaxis_title="Month", yaxis_title="Revenue (₹)", yaxis2=dict(title="Orders", overlaying="y", side="right"), hovermode="x unified")
                            st.plotly_chart(fig, use_container_width=True)
                        _sql_block("Monthly revenue trend", sql_rev_trend, params_window)

                        st.divider()
                        st.subheader("Performance & incentive view (by region)")
                        st.caption("Select a city/region to update all visuals below. Use for team performance and regional impact.")
                        # Distinct regions from orders (last part of address after comma, or full address)
                        sql_regions = """
                        SELECT DISTINCT TRIM(SUBSTRING_INDEX(TRIM(address), ',', -1)) AS region
                        FROM orders
                        WHERE address IS NOT NULL AND TRIM(address) != '' AND created_at BETWEEN %s AND %s
                        ORDER BY region
                        """
                        regions_df = _admin_query(sql_regions, params_window)
                        region_options = ["All"] + (regions_df["region"].astype(str).tolist() if not regions_df.empty else [])
                        selected_region = st.selectbox("City / Region", options=region_options, key="overview_region_filter")
                        params_region = params_window if selected_region == "All" else params_window + (selected_region.strip(),)
                        region_suffix = "" if selected_region == "All" else " AND TRIM(SUBSTRING_INDEX(TRIM(o.address), ',', -1)) = %s"

                        # Row 1: Line chart (left) + Pie chart (right)
                        sql_line_region = """
                        SELECT DATE_FORMAT(o.created_at, '%Y-%m') AS month, COALESCE(SUM(o.total_price),0) AS revenue, COUNT(*) AS orders
                        FROM orders o
                        WHERE o.created_at BETWEEN %s AND %s
                        """ + region_suffix + """
                        GROUP BY DATE_FORMAT(o.created_at, '%Y-%m') ORDER BY month
                        """
                        sql_pie_region = """
                        SELECT o.status AS name, COUNT(*) AS count
                        FROM orders o
                        WHERE o.created_at BETWEEN %s AND %s
                        """ + region_suffix + """
                        GROUP BY o.status ORDER BY count DESC
                        """
                        line_reg_df = _admin_query(sql_line_region, params_region)
                        pie_reg_df = _admin_query(sql_pie_region, params_region)
                        viz_col1, viz_col2 = st.columns(2)
                        with viz_col1:
                            st.markdown("**Revenue & orders over time**")
                            if line_reg_df.empty:
                                st.info("No data for this region/period.")
                            else:
                                fig_line = go.Figure()
                                fig_line.add_trace(go.Scatter(x=line_reg_df["month"], y=line_reg_df["revenue"], name="Revenue (₹)", line=dict(width=2), mode="lines+markers"))
                                fig_line.add_trace(go.Scatter(x=line_reg_df["month"], y=line_reg_df["orders"], name="Orders", yaxis="y2", line=dict(width=2), mode="lines+markers"))
                                fig_line.update_layout(title="Trend (region filter applied)", xaxis_title="Month", yaxis_title="Revenue (₹)", yaxis2=dict(title="Orders", overlaying="y", side="right"), hovermode="x unified", height=350)
                                st.plotly_chart(fig_line, use_container_width=True)
                        with viz_col2:
                            st.markdown("**Order status mix**")
                            if pie_reg_df.empty:
                                st.info("No data for this region/period.")
                            else:
                                fig_pie = px.pie(pie_reg_df, values="count", names="name", title="Status mix (region filter applied)")
                                fig_pie.update_layout(height=350)
                                st.plotly_chart(fig_pie, use_container_width=True)

                        # Row 2: Bar chart (top products or sellers by revenue in region)
                        sql_bar_region = """
                        SELECT o.product_name AS name, COALESCE(SUM(o.total_price),0) AS revenue
                        FROM orders o
                        WHERE o.created_at BETWEEN %s AND %s
                        """ + region_suffix + """
                        GROUP BY o.product_name ORDER BY revenue DESC LIMIT 15
                        """
                        bar_reg_df = _admin_query(sql_bar_region, params_region)
                        st.markdown("**Top products by revenue (region)**")
                        if bar_reg_df.empty:
                            st.info("No data for this region/period.")
                        else:
                            fig_bar = px.bar(bar_reg_df, x="name", y="revenue", title="Top 15 products by revenue", labels={"name": "Product", "revenue": "Revenue (₹)"}, color="revenue", color_continuous_scale="Blues")
                            fig_bar.update_layout(xaxis_tickangle=-45, height=380)
                            st.plotly_chart(fig_bar, use_container_width=True)

                        # Row 3: Supporting viz (payment method mix for region)
                        sql_sup_region = """
                        SELECT COALESCE(p.payment_method,'Unknown') AS method, COUNT(*) AS orders
                        FROM orders o
                        LEFT JOIN payments p ON p.payment_id = o.payment_id
                        WHERE o.created_at BETWEEN %s AND %s
                        """ + region_suffix + """
                        GROUP BY COALESCE(p.payment_method,'Unknown') ORDER BY orders DESC
                        """
                        sup_reg_df = _admin_query(sql_sup_region, params_region)
                        st.markdown("**Payment method mix (region)**")
                        if sup_reg_df.empty:
                            st.info("No data for this region/period.")
                        else:
                            fig_sup = px.bar(sup_reg_df, x="method", y="orders", title="Orders by payment method", labels={"method": "Payment method", "orders": "Orders"}, color="orders", color_continuous_scale="Greens")
                            fig_sup.update_layout(height=320)
                            st.plotly_chart(fig_sup, use_container_width=True)

                        # Row 3b: Top sellers in this region + Category mix (side by side)
                        sql_sellers_region = """
                        SELECT o.seller_email AS name, COALESCE(SUM(o.total_price),0) AS revenue, COUNT(*) AS orders
                        FROM orders o
                        WHERE o.created_at BETWEEN %s AND %s
                        """ + region_suffix + """
                        GROUP BY o.seller_email ORDER BY revenue DESC LIMIT 10
                        """
                        sql_cat_region = """
                        SELECT COALESCE(p.category,'Unknown') AS category, COALESCE(SUM(o.total_price),0) AS revenue, COUNT(*) AS orders
                        FROM orders o
                        LEFT JOIN products p ON p.name = o.product_name AND p.seller_email = o.seller_email
                        WHERE o.created_at BETWEEN %s AND %s
                        """ + region_suffix + """
                        GROUP BY COALESCE(p.category,'Unknown') ORDER BY revenue DESC
                        """
                        sellers_reg_df = _admin_query(sql_sellers_region, params_region)
                        cat_reg_df = _admin_query(sql_cat_region, params_region)
                        reg_col1, reg_col2 = st.columns(2)
                        with reg_col1:
                            st.markdown("**Top sellers in this region**")
                            if sellers_reg_df.empty:
                                st.info("No data for this region/period.")
                            else:
                                fig_sellers = px.bar(sellers_reg_df, x="name", y="revenue", title="Revenue by seller (region)", labels={"name": "Seller", "revenue": "Revenue (₹)"}, color="revenue", color_continuous_scale="Teal")
                                fig_sellers.update_layout(xaxis_tickangle=-45, height=320)
                                st.plotly_chart(fig_sellers, use_container_width=True)
                        with reg_col2:
                            st.markdown("**Category mix (region)**")
                            if cat_reg_df.empty:
                                st.info("No data for this region/period.")
                            else:
                                fig_cat = px.pie(cat_reg_df, values="revenue", names="category", title="Revenue by category (region)")
                                fig_cat.update_layout(height=320)
                                st.plotly_chart(fig_cat, use_container_width=True)

                        # Row 3c: Orders by day of week (region)
                        sql_dow_region = """
                        SELECT DAYNAME(o.created_at) AS day_name, DAYOFWEEK(o.created_at) AS dow, COUNT(*) AS orders
                        FROM orders o
                        WHERE o.created_at BETWEEN %s AND %s
                        """ + region_suffix + """
                        GROUP BY day_name, dow ORDER BY dow
                        """
                        dow_reg_df = _admin_query(sql_dow_region, params_region)
                        st.markdown("**Orders by day of week (region)**")
                        if dow_reg_df.empty:
                            st.info("No data for this region/period.")
                        else:
                            dow_reg_df = dow_reg_df.sort_values("dow")
                            fig_dow = px.bar(dow_reg_df, x="day_name", y="orders", title="Order pattern by day (region)", labels={"day_name": "Day", "orders": "Orders"}, color="orders", color_continuous_scale="Purples")
                            fig_dow.update_layout(height=300)
                            st.plotly_chart(fig_dow, use_container_width=True)

                        # Row 3d: Bubble map – orders/revenue by region (all regions in date range)
                        sql_map_region = """
                        SELECT TRIM(SUBSTRING_INDEX(TRIM(o.address), ',', -1)) AS region,
                               COUNT(*) AS orders, COALESCE(SUM(o.total_price),0) AS revenue
                        FROM orders o
                        WHERE o.address IS NOT NULL AND TRIM(o.address) != '' AND o.created_at BETWEEN %s AND %s
                        GROUP BY TRIM(SUBSTRING_INDEX(TRIM(o.address), ',', -1))
                        ORDER BY orders DESC
                        """
                        map_reg_df = _admin_query(sql_map_region, params_window)
                        REGION_LATLON = {
                            "Mumbai": (19.0760, 72.8777), "Delhi": (28.7041, 77.1025), "Bangalore": (12.9716, 77.5946),
                            "Kolkata": (22.5726, 88.3639), "Chennai": (13.0827, 80.2707), "Hyderabad": (17.3850, 78.4867),
                            "Pune": (18.5204, 73.8567), "Ahmedabad": (23.0225, 72.5714), "Lucknow": (26.8467, 80.9462),
                            "Indore": (22.7196, 75.8577), "Jaipur": (26.9124, 75.7873), "Chandigarh": (30.7333, 76.7794),
                            "Noida": (28.5355, 77.3910), "Gurugram": (28.4595, 77.0266), "Gurgaon": (28.4595, 77.0266),
                            "Thane": (19.2183, 72.9781), "Nav Mumbai": (19.0330, 73.0297), "Ludhiana": (30.9010, 75.8573),
                            "Bhopal": (23.2599, 77.4126), "Patna": (25.5941, 85.1376), "Kochi": (9.9312, 76.2673),
                            "Coimbatore": (11.0168, 76.9558), "Nagpur": (21.1458, 79.0882), "Vadodara": (22.3072, 73.1812),
                            "Surat": (21.1702, 72.8311), "Faridabad": (28.4089, 77.3178), "Ghaziabad": (28.6692, 77.4538),
                            "Default Address": (20.5937, 78.9629),
                        }
                        if not map_reg_df.empty:
                            map_reg_df = map_reg_df.copy()
                            _center = (20.5937, 78.9629)
                            map_reg_df["lat"] = map_reg_df["region"].astype(str).str.strip().map(lambda r: REGION_LATLON.get(r, _center)[0])
                            map_reg_df["lon"] = map_reg_df["region"].astype(str).str.strip().map(lambda r: REGION_LATLON.get(r, _center)[1])
                            map_reg_df["size"] = (map_reg_df["orders"].clip(lower=1) * 3).astype(int)
                            fig_map = px.scatter_geo(map_reg_df, lat="lat", lon="lon", size="size", hover_name="region",
                                                    hover_data={"orders": True, "revenue": True, "lat": False, "lon": False, "size": False},
                                                    title="Orders by region (bubble map)")
                            fig_map.update_geos(scope="asia", center=dict(lat=20, lon=78), lataxis_range=[8, 35], lonaxis_range=[68, 97], showcountries=True)
                            fig_map.update_layout(height=420, margin=dict(l=0, r=0, t=40, b=0))
                            st.markdown("**Orders by region (bubble map)**")
                            st.caption("Bubble size = order count. Hover for region, orders, revenue. Based on order address (last segment).")
                            st.plotly_chart(fig_map, use_container_width=True)
                        else:
                            st.markdown("**Orders by region (bubble map)**")
                            st.info("No order addresses in this date range for the map.")

                        # Row 4: Detailed order view table (filtered by region)
                        sql_table_region = """
                        SELECT o.order_id, o.created_at, o.status, o.address, o.customer_email, o.seller_email, o.product_name, o.quantity, o.total_price
                        FROM orders o
                        WHERE o.created_at BETWEEN %s AND %s
                        """ + region_suffix + """
                        ORDER BY o.created_at DESC LIMIT 500
                        """
                        table_reg_df = _admin_query(sql_table_region, params_region)
                        st.markdown("**Detailed order view (region filter applied)**")
                        if table_reg_df.empty:
                            st.info("No orders for this region/period.")
                        else:
                            st.caption(f"Showing up to 500 orders. Region: **{selected_region}**. All visuals above update with this selection.")
                            st.dataframe(table_reg_df, use_container_width=True, hide_index=True)

                        st.divider()
                        sql_status = """
                        SELECT status, COUNT(*) AS count FROM orders WHERE created_at BETWEEN %s AND %s
                        GROUP BY status ORDER BY count DESC
                        """
                        status_df = _admin_query(sql_status, params_window)
                        st.subheader("Order pipeline (by status)")
                        if status_df.empty:
                            st.info("No orders in the selected window.")
                        else:
                            colA, colB = st.columns(2)
                            with colA:
                                st.dataframe(status_df, use_container_width=True, hide_index=True)
                            with colB:
                                fig = px.pie(status_df, values="count", names="status", title="Orders by Status")
                                st.plotly_chart(fig, use_container_width=True)
                        _sql_block("Orders by status", sql_status, params_window)

                        st.divider()
                        sql_pay = """
                        SELECT payment_status, COUNT(*) AS count, COALESCE(SUM(amount),0) AS amount
                        FROM payments WHERE payment_date BETWEEN %s AND %s GROUP BY payment_status ORDER BY count DESC
                        """
                        pay_df = _admin_query(sql_pay, params_window)
                        st.subheader("Payments funnel")
                        if pay_df.empty:
                            st.info("No payments in the selected window.")
                        else:
                            colP1, colP2 = st.columns(2)
                            with colP1:
                                st.dataframe(pay_df, use_container_width=True, hide_index=True)
                            with colP2:
                                fig = px.pie(pay_df, values="count", names="payment_status", title="Payments by Status")
                                st.plotly_chart(fig, use_container_width=True)
                        _sql_block("Payments by status", sql_pay, params_window)

                        st.divider()
                        st.subheader("Orders by day of week (pattern)")
                        sql_heatmap = """
                        SELECT DAYNAME(created_at) AS day_name, DAYOFWEEK(created_at) AS dow, COUNT(*) AS orders
                        FROM orders WHERE created_at BETWEEN %s AND %s
                        GROUP BY day_name, dow ORDER BY dow
                        """
                        heat_df = _admin_query(sql_heatmap, params_window)
                        if heat_df.empty:
                            st.info("No orders in the selected window.")
                        else:
                            heat_df = heat_df.sort_values("dow")
                            fig = px.bar(heat_df, x="day_name", y="orders", title="Orders by day of week (pattern)", labels={"day_name": "Day", "orders": "Orders"}, color="orders", color_continuous_scale="Blues")
                            st.plotly_chart(fig, use_container_width=True)
                        _sql_block("Orders by day", sql_heatmap, params_window)

                        st.divider()
                        st.subheader("Detailed order view (drill-down)")
                        sql_detail = """
                        SELECT o.order_id, o.created_at, o.status, o.customer_email, o.seller_email, o.product_name, o.quantity, o.total_price
                        FROM orders o WHERE o.created_at BETWEEN %s AND %s ORDER BY o.created_at DESC LIMIT 500
                        """
                        detail_df = _admin_query(sql_detail, params_window)
                        if detail_df.empty:
                            st.info("No orders in the selected window.")
                        else:
                            st.caption("Last 500 orders in range. Status indicates stage; use filters above for drill-down. Export via Data Quality tab.")
                            st.dataframe(detail_df, use_container_width=True, hide_index=True)
                        _sql_block("Detail orders", sql_detail, params_window)

                    # -------------------- OPERATIONS --------------------
                    with tab_ops:
                        st.subheader("Ops health & bottlenecks")

                        sql_age = """
                        SELECT status,
                               COUNT(*) AS count,
                               COALESCE(AVG(TIMESTAMPDIFF(HOUR, created_at, NOW())),0) AS avg_age_hours
                        FROM orders
                        WHERE status NOT IN ('Delivered','Cancelled') AND created_at BETWEEN %s AND %s
                        GROUP BY status
                        ORDER BY avg_age_hours DESC
                        """
                        age_df = _admin_query(sql_age, params_window)
                        st.markdown("**Where are orders stuck? (average age by status)**")
                        if age_df.empty:
                            st.info("No active pipeline orders in the selected window.")
                        else:
                            fig = px.bar(age_df, x="status", y="avg_age_hours", color="count", title="Avg Age (Hours) by Status")
                            st.plotly_chart(fig, use_container_width=True)
                            st.dataframe(age_df, use_container_width=True, hide_index=True)
                        _sql_block("Avg age by status", sql_age, params_window)

                        st.divider()

                        # Delivery failure reasons (delivery_attempts)
                        sql_fail_reasons = """
                        SELECT COALESCE(reason_code, 'Unknown') AS reason_code, COUNT(*) AS count
                        FROM delivery_attempts
                        WHERE stage='Delivery' AND outcome='Failed' AND created_at BETWEEN %s AND %s
                        GROUP BY COALESCE(reason_code, 'Unknown')
                        ORDER BY count DESC
                        LIMIT 20
                        """
                        fail_df = _admin_query(sql_fail_reasons, params_window)
                        st.markdown("**Delivery failure reasons (top 20)**")
                        if fail_df.empty:
                            st.info("No delivery failures recorded in this window.")
                        else:
                            fig = px.bar(fail_df, x="reason_code", y="count", title="Delivery Failure Reasons")
                            st.plotly_chart(fig, use_container_width=True)
                            st.dataframe(fail_df, use_container_width=True, hide_index=True)
                        _sql_block("Delivery failure reasons", sql_fail_reasons, params_window)

                        # RTO volume
                        sql_rto = """
                        SELECT COUNT(*) AS rto_initiated
                        FROM orders
                        WHERE status='RTO Initiated' AND created_at BETWEEN %s AND %s
                        """
                        rto_df = _admin_query(sql_rto, params_window)
                        st.metric("RTO Initiated (count)", int(rto_df["rto_initiated"].iloc[0] if not rto_df.empty else 0))
                        _sql_block("RTO count", sql_rto, params_window)

                    # -------------------- FINANCE --------------------
                    with tab_finance:
                        st.subheader("Payments & COD aging")

                        sql_cod_aging = """
                        SELECT
                          CASE
                            WHEN TIMESTAMPDIFF(HOUR, o.created_at, NOW()) < 24 THEN '<24h'
                            WHEN TIMESTAMPDIFF(HOUR, o.created_at, NOW()) < 72 THEN '1-3d'
                            WHEN TIMESTAMPDIFF(HOUR, o.created_at, NOW()) < 168 THEN '3-7d'
                            ELSE '7d+'
                          END AS age_bucket,
                          COUNT(*) AS orders,
                          COALESCE(SUM(o.total_price),0) AS amount
                        FROM orders o
                        JOIN payments p ON p.payment_id = o.payment_id
                        WHERE p.payment_method='Cash on Delivery' AND p.payment_status='Pending'
                          AND o.created_at BETWEEN %s AND %s
                        GROUP BY age_bucket
                        ORDER BY orders DESC
                        """
                        cod_df = _admin_query(sql_cod_aging, params_window)
                        st.markdown("**COD pending aging (orders)**")
                        if cod_df.empty:
                            st.info("No COD pending orders in this window.")
                        else:
                            fig = px.bar(cod_df, x="age_bucket", y="orders", color="amount", title="COD Pending Aging")
                            st.plotly_chart(fig, use_container_width=True)
                            st.dataframe(cod_df, use_container_width=True, hide_index=True)
                        _sql_block("COD pending aging", sql_cod_aging, params_window)

                        st.divider()

                        sql_method_mix = """
                        SELECT COALESCE(p.payment_method,'Unknown') AS payment_method,
                               COUNT(*) AS orders,
                               COALESCE(SUM(o.total_price),0) AS revenue
                        FROM orders o
                        LEFT JOIN payments p ON p.payment_id = o.payment_id
                        WHERE o.created_at BETWEEN %s AND %s
                        GROUP BY COALESCE(p.payment_method,'Unknown')
                        ORDER BY revenue DESC
                        """
                        mix_df = _admin_query(sql_method_mix, params_window)
                        st.markdown("**Payment method mix (orders)**")
                        if not mix_df.empty:
                            fig = px.pie(mix_df, values="orders", names="payment_method", title="Payment Method Share")
                            st.plotly_chart(fig, use_container_width=True)
                            st.dataframe(mix_df, use_container_width=True, hide_index=True)
                        else:
                            st.info("No payment method data in this window.")
                        _sql_block("Payment method mix", sql_method_mix, params_window)

                    # -------------------- SELLERS --------------------
                    with tab_sellers:
                        st.subheader("Seller leaderboard & risk")

                        sql_seller_lb = """
                        SELECT seller_email,
                               COUNT(*) AS orders,
                               COALESCE(SUM(total_price),0) AS revenue,
                               SUM(CASE WHEN status='Cancelled' THEN 1 ELSE 0 END) AS cancelled,
                               SUM(CASE WHEN status='RTO Initiated' THEN 1 ELSE 0 END) AS rto
                        FROM orders
                        WHERE created_at BETWEEN %s AND %s
                        GROUP BY seller_email
                        ORDER BY revenue DESC
                        LIMIT 20
                        """
                        seller_lb = _admin_query(sql_seller_lb, params_window)
                        if seller_lb.empty:
                            st.info("No seller order data in this window.")
                        else:
                            st.dataframe(seller_lb, use_container_width=True, hide_index=True)
                            fig = px.bar(seller_lb, x="seller_email", y="revenue", title="Top Sellers by Revenue (Orders)")
                            st.plotly_chart(fig, use_container_width=True)
                        _sql_block("Top sellers", sql_seller_lb, params_window)

                    # -------------------- PRODUCTS --------------------
                    with tab_products:
                        st.subheader("What sells & category mix")

                        sql_top_products = """
                        SELECT o.product_name,
                               o.seller_email,
                               COALESCE(SUM(o.quantity),0) AS units,
                               COALESCE(SUM(o.total_price),0) AS revenue
                        FROM orders o
                        WHERE o.created_at BETWEEN %s AND %s
                        GROUP BY o.product_name, o.seller_email
                        ORDER BY revenue DESC
                        LIMIT 20
                        """
                        prod_df = _admin_query(sql_top_products, params_window)
                        if prod_df.empty:
                            st.info("No product sales in this window.")
                        else:
                            st.dataframe(prod_df, use_container_width=True, hide_index=True)
                            fig = px.bar(prod_df, x="product_name", y="revenue", title="Top Products by Revenue")
                            st.plotly_chart(fig, use_container_width=True)
                        _sql_block("Top products", sql_top_products, params_window)

                        st.divider()

                        sql_category = """
                        SELECT COALESCE(p.category,'Unknown') AS category,
                               COUNT(*) AS orders,
                               COALESCE(SUM(o.total_price),0) AS revenue
                        FROM orders o
                        LEFT JOIN products p
                          ON p.name = o.product_name AND p.seller_email = o.seller_email
                        WHERE o.created_at BETWEEN %s AND %s
                        GROUP BY COALESCE(p.category,'Unknown')
                        ORDER BY revenue DESC
                        """
                        cat_df = _admin_query(sql_category, params_window)
                        st.markdown("**Category mix**")
                        if not cat_df.empty:
                            fig = px.pie(cat_df, values="revenue", names="category", title="Revenue by Category")
                            st.plotly_chart(fig, use_container_width=True)
                            st.dataframe(cat_df, use_container_width=True, hide_index=True)
                        else:
                            st.info("No category data in this window.")
                        _sql_block("Revenue by category", sql_category, params_window)

                    # -------------------- DATA QUALITY --------------------
                    with tab_quality:
                        st.subheader("Data integrity & operational risks")

                        sql_missing_pay = "SELECT COUNT(*) AS cnt FROM orders WHERE payment_id IS NULL"
                        sql_pay_missing_order = "SELECT COUNT(*) AS cnt FROM payments WHERE order_id IS NULL"
                        sql_ship_missing_rider = """
                        SELECT COUNT(*) AS cnt
                        FROM orders
                        WHERE status IN ('Shipped','Out for Delivery') AND (delivery_email IS NULL OR delivery_email = '')
                        """
                        sql_oot_missing_otp = """
                        SELECT COUNT(*) AS cnt
                        FROM orders o
                        LEFT JOIN delivery_otps d ON d.order_id = o.order_id
                        WHERE o.status='Out for Delivery' AND (d.otp_code IS NULL OR d.used_at IS NOT NULL)
                        """

                        m1 = _admin_query(sql_missing_pay, ())
                        m2 = _admin_query(sql_pay_missing_order, ())
                        m3 = _admin_query(sql_ship_missing_rider, ())
                        m4 = _admin_query(sql_oot_missing_otp, ())

                        q1, q2, q3, q4 = st.columns(4)
                        q1.metric("Orders missing payment_id", int(m1["cnt"].iloc[0] if not m1.empty else 0))
                        q2.metric("Payments missing order_id", int(m2["cnt"].iloc[0] if not m2.empty else 0))
                        q3.metric("Shipped/OFD missing rider", int(m3["cnt"].iloc[0] if not m3.empty else 0))
                        q4.metric("OFD missing active OTP", int(m4["cnt"].iloc[0] if not m4.empty else 0))

                        with st.expander("Show SQL for data quality checks"):
                            _sql_block("Orders missing payment_id", sql_missing_pay, ())
                            _sql_block("Payments missing order_id", sql_pay_missing_order, ())
                            _sql_block("Shipped/OFD missing rider", sql_ship_missing_rider, ())
                            _sql_block("OFD missing active OTP", sql_oot_missing_otp, ())

                        st.divider()

                        st.markdown("**Export (CSV)**")
                        sql_export = """
                        SELECT o.order_id, o.customer_email, o.seller_email, o.delivery_email, o.product_name,
                               o.quantity, o.total_price, o.status, o.created_at,
                               p.payment_method, p.payment_status, p.transaction_id
                        FROM orders o
                        LEFT JOIN payments p ON p.payment_id = o.payment_id
                        WHERE o.created_at BETWEEN %s AND %s
                        ORDER BY o.created_at DESC
                        LIMIT 5000
                        """
                        export_df = _admin_query(sql_export, params_window)
                        _sql_block("Export orders CSV", sql_export, params_window)
                        if export_df.empty:
                            st.info("No rows to export for this date range.")
                        else:
                            st.download_button(
                                "⬇️ Download orders_export.csv",
                                data=export_df.to_csv(index=False).encode("utf-8"),
                                file_name="orders_export.csv",
                                mime="text/csv",
                            )
                else:
                    st.error("You don't have permission to view platform analytics")
            

            elif menu == "Supply Chain":
                if has_permission(user, role_type, 'analytics.view.platform'):
                    st.title("🔗 Supply Chain Analytics Dashboard")
                    st.markdown("### End-to-End Supply Chain Overview: Supplier → Warehouse → Delivery → Customer")
                    
                    sc_kpis = get_supply_chain_kpis()
                    if sc_kpis:
                        # Overview KPIs
                        col1, col2, col3, col4 = st.columns(4)
                        with col1:
                            st.metric("Total Suppliers", sc_kpis['total_suppliers'])
                        with col2:
                            st.metric("Delivery Partners", sc_kpis['total_delivery_partners'])
                        with col3:
                            total_orders = sum([s['count'] for s in sc_kpis['orders_by_status']])
                            st.metric("Total Orders in System", total_orders)
                        with col4:
                            delivered = next((s['count'] for s in sc_kpis['orders_by_status'] if s['status'] == 'Delivered'), 0)
                            st.metric("Delivered Orders", delivered)
                        
                        st.divider()
                        
                        # Supply Chain Flow Visualization
                        st.subheader("📊 Supply Chain Status Distribution")
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            if sc_kpis['orders_by_status']:
                                status_df = pd.DataFrame(sc_kpis['orders_by_status'])
                                fig = px.pie(status_df, values='count', names='status',
                                            title="Orders by Supply Chain Stage",
                                            color_discrete_sequence=px.colors.qualitative.Set3)
                                st.plotly_chart(fig, use_container_width=True)
                        
                        with col2:
                            if sc_kpis['orders_by_status']:
                                status_df = pd.DataFrame(sc_kpis['orders_by_status'])
                                # Map status to supply chain stage
                                stage_mapping = {
                                    'Placed': 'Order Placed',
                                    'Packed': 'At Warehouse',
                                    'Shipped': 'In Transit',
                                    'Out for Delivery': 'Out for Delivery',
                                    'Delivered': 'Delivered'
                                }
                                status_df['stage'] = status_df['status'].map(stage_mapping).fillna(status_df['status'])
                                fig = px.bar(status_df, x='stage', y='count',
                                           title="Orders at Each Supply Chain Stage",
                                           labels={'count': 'Number of Orders', 'stage': 'Supply Chain Stage'},
                                           color='count',
                                           color_continuous_scale='Blues')
                                st.plotly_chart(fig, use_container_width=True)
                        
                        st.divider()
                        
                        # Supplier Performance
                        st.subheader("🏭 Supplier Performance Analysis")
                        if sc_kpis['supplier_performance']:
                            supplier_df = pd.DataFrame(sc_kpis['supplier_performance'])
                            
                            # Supplier metrics
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                avg_fulfillment = supplier_df['fulfillment_rate'].mean() if len(supplier_df) > 0 else 0
                                st.metric("Avg Fulfillment Rate", f"{avg_fulfillment:.1f}%")
                            with col2:
                                top_supplier = supplier_df.loc[supplier_df['total_orders'].idxmax()] if len(supplier_df) > 0 else None
                                if top_supplier is not None:
                                    st.metric("Top Supplier", top_supplier['supplier_name'])
                            with col3:
                                total_supplier_revenue = supplier_df['total_revenue'].sum() if len(supplier_df) > 0 else 0
                                st.metric("Total Supplier Revenue", f"₹{total_supplier_revenue:.2f}")
                            
                            # Supplier performance table
                            st.dataframe(
                                supplier_df[['supplier_name', 'warehouse_location', 'total_orders', 
                                           'delivered_orders', 'fulfillment_rate', 'total_revenue']],
                                use_container_width=True
                            )
                            
                            # Supplier performance chart
                            if len(supplier_df) > 0:
                                fig = px.bar(supplier_df.head(10), x='supplier_name', y='fulfillment_rate',
                                           title="Supplier Fulfillment Rate (%)",
                                           labels={'fulfillment_rate': 'Fulfillment Rate %', 'supplier_name': 'Supplier'},
                                           color='fulfillment_rate',
                                           color_continuous_scale='Greens')
                                st.plotly_chart(fig, use_container_width=True)
                        
                        st.divider()
                        
                        # Delivery Partner Performance
                        st.subheader("🚚 Delivery Partner Performance")
                        if sc_kpis['delivery_performance']:
                            delivery_df = pd.DataFrame(sc_kpis['delivery_performance'])
                            
                            # Delivery metrics
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                avg_success_rate = delivery_df['success_rate'].mean() if len(delivery_df) > 0 else 0
                                st.metric("Avg Delivery Success Rate", f"{avg_success_rate:.1f}%")
                            with col2:
                                total_active = delivery_df['active_deliveries'].sum() if len(delivery_df) > 0 else 0
                                st.metric("Active Deliveries", total_active)
                            with col3:
                                total_deliveries = delivery_df['total_deliveries'].sum() if len(delivery_df) > 0 else 0
                                st.metric("Total Deliveries", total_deliveries)
                            
                            # Delivery performance table
                            st.dataframe(
                                delivery_df[['delivery_partner_name', 'vehicle_no', 'availability_status',
                                           'total_deliveries', 'successful_deliveries', 'success_rate']],
                                use_container_width=True
                            )
                            
                            # Delivery performance chart
                            if len(delivery_df) > 0 and delivery_df['total_deliveries'].sum() > 0:
                                fig = px.bar(delivery_df[delivery_df['total_deliveries'] > 0], 
                                           x='delivery_partner_name', y='success_rate',
                                           title="Delivery Partner Success Rate (%)",
                                           labels={'success_rate': 'Success Rate %', 'delivery_partner_name': 'Delivery Partner'},
                                           color='success_rate',
                                           color_continuous_scale='Blues')
                                st.plotly_chart(fig, use_container_width=True)
                        
                        st.divider()
                        
                        # Supply Chain Flow (Recent Orders)
                        st.subheader("🔄 Real-Time Supply Chain Flow")
                        if sc_kpis['supply_chain_flow']:
                            flow_df = pd.DataFrame(sc_kpis['supply_chain_flow'])
                            st.dataframe(
                                flow_df[['order_id', 'product_name', 'supplier', 'warehouse', 
                                       'delivery_partner', 'supply_chain_stage', 'status']],
                                use_container_width=True
                            )
                        
                        st.divider()
                        
                        # Geographic Distribution
                        st.subheader("📍 Geographic Distribution")
                        if sc_kpis['geographic_distribution']:
                            geo_df = pd.DataFrame(sc_kpis['geographic_distribution'])
                            st.dataframe(geo_df, use_container_width=True)
                            
                            if len(geo_df) > 0:
                                fig = px.bar(geo_df, x='location', y='orders',
                                           title="Orders by Warehouse Location",
                                           labels={'orders': 'Number of Orders', 'location': 'Warehouse Location'},
                                           color='revenue',
                                           color_continuous_scale='Viridis')
                                st.plotly_chart(fig, use_container_width=True)
                        
                        st.divider()
                        
                        # Bottleneck Analysis
                        st.subheader("⚠️ Bottleneck Analysis")
                        if sc_kpis['bottleneck_analysis']:
                            bottleneck_df = pd.DataFrame(sc_kpis['bottleneck_analysis'])
                            if len(bottleneck_df) > 0:
                                st.info("💡 Stages with longest average time may indicate bottlenecks")
                                st.dataframe(bottleneck_df, use_container_width=True)
                                
                                fig = px.bar(bottleneck_df, x='status', y='avg_hours_at_stage',
                                           title="Average Time at Each Stage (Hours)",
                                           labels={'avg_hours_at_stage': 'Average Hours', 'status': 'Order Status'},
                                           color='avg_hours_at_stage',
                                           color_continuous_scale='Reds')
                                st.plotly_chart(fig, use_container_width=True)
                            else:
                                st.info("No bottleneck data available")
                        
                        st.divider()
                        
                        # Supply Chain Summary
                        st.subheader("📋 Supply Chain Summary")
                        col1, col2 = st.columns(2)
                        with col1:
                            st.markdown("""
                            **Supply Chain Structure:**
                            - **Suppliers**: Source products and manage inventory
                            - **Warehouses**: Store and pack products (seller warehouse locations)
                            - **Delivery Partners**: Handle last-mile delivery
                            - **Customers**: End consumers
                            """)
                        with col2:
                            st.markdown("""
                            **Key Metrics:**
                            - Supplier fulfillment rate
                            - Delivery success rate
                            - Order flow through stages
                            - Geographic distribution
                            - Bottleneck identification
                            """)
                    else:
                        st.error("Unable to fetch supply chain data")
                else:
                    st.error("You don't have permission to view supply chain analytics")


            elif menu == "System":
                if has_permission(user, role_type, 'system.config'):
                    st.title("⚙️ System Configuration")
                    st.markdown("Manage platform settings, order rules, payment configurations, and system preferences.")
                    
                    # Create tabs for different configuration categories
                    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
                        "🏢 Platform Settings", 
                        "📦 Order Settings", 
                        "💳 Payment Settings", 
                        "🔔 Notifications", 
                        "🛠️ System Maintenance",
                        "📊 Database"
                    ])
                    
                    # Tab 1: Platform Settings
                    with tab1:
                        st.subheader("Platform Information")
                        configs = get_all_system_configs('platform')
                        
                        platform_name = st.text_input(
                            "Platform Name",
                            value=get_system_config('platform_name', 'Vastra Fashion'),
                            help="Name of your e-commerce platform"
                        )
                        platform_email = st.text_input(
                            "Contact Email",
                            value=get_system_config('platform_email', 'admin@vastra.com'),
                            help="Primary contact email for the platform"
                        )
                        platform_phone = st.text_input(
                            "Contact Phone",
                            value=get_system_config('platform_phone', '1111111111'),
                            help="Primary contact phone number"
                        )
                        
                        if st.button("💾 Save Platform Settings", type="primary"):
                            set_system_config('platform_name', platform_name, user['email'])
                            set_system_config('platform_email', platform_email, user['email'])
                            set_system_config('platform_phone', platform_phone, user['email'])
                            st.success("✅ Platform settings saved successfully!")
                            st.rerun()
                    
                    # Tab 2: Order Settings
                    with tab2:
                        st.subheader("Order Management Rules")
                        
                        min_order = st.number_input(
                            "Minimum Order Amount (₹)",
                            min_value=0.0,
                            value=float(get_system_config('min_order_amount', 500)),
                            step=100.0,
                            help="Minimum amount required to place an order"
                        )
                        max_order = st.number_input(
                            "Maximum Order Amount (₹)",
                            min_value=0.0,
                            value=float(get_system_config('max_order_amount', 100000)),
                            step=1000.0,
                            help="Maximum amount allowed per order"
                        )
                        auto_cancel_hours = st.number_input(
                            "Auto-Cancel Unpaid Orders (Hours)",
                            min_value=1,
                            value=int(get_system_config('order_auto_cancel_hours', 48)),
                            step=1,
                            help="Orders with pending payment will be auto-cancelled after this time"
                        )
                        default_delivery_days = st.number_input(
                            "Default Delivery Timeframe (Days)",
                            min_value=1,
                            value=int(get_system_config('default_delivery_days', 5)),
                            step=1,
                            help="Standard delivery timeframe in days"
                        )
                        
                        if st.button("💾 Save Order Settings", type="primary"):
                            set_system_config('min_order_amount', min_order, user['email'])
                            set_system_config('max_order_amount', max_order, user['email'])
                            set_system_config('order_auto_cancel_hours', auto_cancel_hours, user['email'])
                            set_system_config('default_delivery_days', default_delivery_days, user['email'])
                            st.success("✅ Order settings saved successfully!")
                            st.rerun()
                    
                    # Tab 3: Payment Settings
                    with tab3:
                        st.subheader("Payment & Commission Configuration")
                        
                        seller_commission = st.number_input(
                            "Seller Commission Rate (%)",
                            min_value=0.0,
                            max_value=100.0,
                            value=float(get_system_config('seller_commission_rate', 10)),
                            step=0.5,
                            help="Default commission percentage charged to sellers"
                        )
                        tax_rate = st.number_input(
                            "Tax Rate (%)",
                            min_value=0.0,
                            max_value=100.0,
                            value=float(get_system_config('tax_rate', 18)),
                            step=0.5,
                            help="Default tax rate applied to orders"
                        )
                        
                        st.info(f"💡 Example: For a ₹1000 order, seller receives ₹{1000 * (1 - seller_commission/100):.2f} and platform commission is ₹{1000 * (seller_commission/100):.2f}")
                        
                        if st.button("💾 Save Payment Settings", type="primary"):
                            set_system_config('seller_commission_rate', seller_commission, user['email'])
                            set_system_config('tax_rate', tax_rate, user['email'])
                            st.success("✅ Payment settings saved successfully!")
                            st.rerun()
                    
                    # Tab 4: Notifications
                    with tab4:
                        st.subheader("Notification Preferences")
                        
                        email_enabled = st.checkbox(
                            "Enable Email Notifications",
                            value=get_system_config('email_notifications_enabled', True),
                            help="Send email notifications for orders, payments, and updates"
                        )
                        sms_enabled = st.checkbox(
                            "Enable SMS Notifications",
                            value=get_system_config('sms_notifications_enabled', False),
                            help="Send SMS notifications (requires SMS gateway configuration)"
                        )
                        
                        if st.button("💾 Save Notification Settings", type="primary"):
                            set_system_config('email_notifications_enabled', email_enabled, user['email'])
                            set_system_config('sms_notifications_enabled', sms_enabled, user['email'])
                            st.success("✅ Notification settings saved successfully!")
                            st.rerun()
                    
                    # Tab 5: System Maintenance
                    with tab5:
                        st.subheader("System Maintenance Mode")
                        
                        maintenance_mode = st.checkbox(
                            "Enable Maintenance Mode",
                            value=get_system_config('maintenance_mode', False),
                            help="When enabled, the platform will be unavailable to regular users"
                        )
                        
                        if maintenance_mode:
                            st.warning("⚠️ Maintenance mode is enabled. Regular users cannot access the platform.")
                        
                        st.divider()
                        
                        st.subheader("System Information")
                        conn = get_connection()
                        if conn:
                            cursor = conn.cursor()
                            cursor.execute("SELECT COUNT(*) FROM users")
                            total_users = cursor.fetchone()[0]
                            cursor.execute("SELECT COUNT(*) FROM orders")
                            total_orders = cursor.fetchone()[0]
                            cursor.execute("SELECT COUNT(*) FROM products")
                            total_products = cursor.fetchone()[0]
                            conn.close()
                            
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("Total Users", total_users)
                            with col2:
                                st.metric("Total Orders", total_orders)
                            with col3:
                                st.metric("Total Products", total_products)
                        
                        if st.button("💾 Save Maintenance Settings", type="primary"):
                            set_system_config('maintenance_mode', maintenance_mode, user['email'])
                            st.success("✅ Maintenance settings saved successfully!")
                            st.rerun()
                    
                    # Tab 6: Database
                    with tab6:
                        st.subheader("Database Management")
                        
                        st.info("💡 Database operations and backups")
                        
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            st.markdown("**Database Statistics**")
                            conn = get_connection()
                            if conn:
                                cursor = conn.cursor(dictionary=True)
                                
                                # Get table sizes
                                cursor.execute("""
                                    SELECT 
                                        table_name,
                                        ROUND(((data_length + index_length) / 1024 / 1024), 2) AS size_mb
                                    FROM information_schema.TABLES
                                    WHERE table_schema = DATABASE()
                                    ORDER BY (data_length + index_length) DESC
                                """)
                                table_sizes = cursor.fetchall()
                                
                                if table_sizes:
                                    size_df = pd.DataFrame(table_sizes)
                                    st.dataframe(size_df, use_container_width=True)
                                
                                conn.close()
                        
                        with col2:
                            st.markdown("**Quick Actions**")
                            
                            if st.button("🔄 Refresh Database Stats", type="secondary"):
                                st.rerun()
                            
                            st.markdown("**All Configuration Values**")
                            all_configs = get_all_system_configs()
                            if all_configs:
                                config_df = pd.DataFrame(all_configs)
                                st.dataframe(config_df[['config_key', 'config_value', 'category', 'updated_at']], use_container_width=True)
                            else:
                                st.info("No configuration values found")
                        
                        st.divider()
                        st.markdown("**⚠️ Advanced Operations**")
                        st.warning("These operations are irreversible. Use with caution.")
                        
                        if st.button("🗑️ Clear All Configuration", type="secondary"):
                            st.error("This feature is disabled for safety. Contact system administrator.")
                else:
                    st.error("You don't have permission to access system configuration")
            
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
