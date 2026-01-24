-- ============================================
-- VASTRA E-COMMERCE PLATFORM - DATABASE SQL
-- ============================================
-- This file contains the complete database schema and seed data
-- Import this file to set up the entire database
--
-- Usage:
--   mysql -u root -p < vastra_database.sql
--   OR
--   mysql -u root -p
--   source vastra_database.sql;
-- ============================================

-- Create database
CREATE DATABASE IF NOT EXISTS vastra CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE vastra;

-- Disable foreign key checks temporarily
SET FOREIGN_KEY_CHECKS = 0;

-- Drop existing tables (if any)
DROP TABLE IF EXISTS audit_logs;
DROP TABLE IF EXISTS user_roles;
DROP TABLE IF EXISTS role_permissions;
DROP TABLE IF EXISTS permissions;
DROP TABLE IF EXISTS roles;
DROP TABLE IF EXISTS order_logs;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS delivery_partners;
DROP TABLE IF EXISTS sellers;
DROP TABLE IF EXISTS users;

-- Re-enable foreign key checks
SET FOREIGN_KEY_CHECKS = 1;

-- ============================================
-- RBAC TABLES
-- ============================================

-- Create roles table
CREATE TABLE roles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    role_name VARCHAR(50) UNIQUE NOT NULL,
    role_type ENUM('Customer', 'Seller', 'Admin', 'Delivery') NOT NULL,
    parent_role_id INT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (parent_role_id) REFERENCES roles(id) ON DELETE SET NULL
);

-- Create permissions table
CREATE TABLE permissions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    permission_name VARCHAR(100) UNIQUE NOT NULL,
    permission_code VARCHAR(100) UNIQUE NOT NULL,
    description TEXT,
    resource_type VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create role_permissions mapping
CREATE TABLE role_permissions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    role_id INT NOT NULL,
    permission_id INT NOT NULL,
    granted BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE,
    FOREIGN KEY (permission_id) REFERENCES permissions(id) ON DELETE CASCADE,
    UNIQUE KEY unique_role_permission (role_id, permission_id)
);

-- Create user_roles mapping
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
);

-- Create audit_logs table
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
);

-- ============================================
-- BUSINESS TABLES
-- ============================================

-- Create users table
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100),
    email VARCHAR(100) UNIQUE,
    phone VARCHAR(20),
    address TEXT
);

-- Create sellers table
CREATE TABLE sellers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    brand_name VARCHAR(100),
    email VARCHAR(100) UNIQUE,
    phone VARCHAR(20),
    warehouse_addr TEXT
);

-- Create delivery_partners table
CREATE TABLE delivery_partners (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100),
    email VARCHAR(100) UNIQUE,
    phone VARCHAR(20),
    vehicle_no VARCHAR(20),
    status VARCHAR(20) DEFAULT 'Available'
);

-- Create products table
CREATE TABLE products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    seller_email VARCHAR(100),
    name VARCHAR(100),
    description TEXT,
    price DECIMAL(10, 2),
    category VARCHAR(50),
    size_options VARCHAR(50),
    image_url VARCHAR(255)
);

-- Create payments table
CREATE TABLE payments (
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
    INDEX idx_order_id (order_id),
    INDEX idx_transaction_id (transaction_id)
);

-- Create orders table
CREATE TABLE orders (
    order_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_email VARCHAR(100),
    seller_email VARCHAR(100),
    delivery_email VARCHAR(100) DEFAULT NULL,
    product_name VARCHAR(100),
    selected_size VARCHAR(10),
    quantity INT,
    total_price DECIMAL(10, 2),
    address TEXT,
    payment_id INT DEFAULT NULL,
    status VARCHAR(50) DEFAULT 'Placed',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_payment_id (payment_id)
);

-- Create order_logs table
CREATE TABLE order_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT,
    status VARCHAR(50),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- SEED DATA - ROLES
-- ============================================

INSERT INTO roles (role_name, role_type, parent_role_id, description) VALUES
-- Customer Roles
('Guest Customer', 'Customer', NULL, 'Unregistered visitors browsing the platform'),
('Registered Customer', 'Customer', NULL, 'Basic registered user'),
('Premium Customer', 'Customer', NULL, 'Subscribed premium members'),
('VIP Customer', 'Customer', NULL, 'High-value customers with special status'),

-- Seller Roles
('Seller Applicant', 'Seller', NULL, 'Pending seller registration'),
('Basic Seller', 'Seller', NULL, 'Newly approved seller with limited features'),
('Verified Seller', 'Seller', NULL, 'Established seller with verified status'),
('Store Manager', 'Seller', NULL, 'Manages multiple seller accounts or store locations'),
('Premium Seller', 'Seller', NULL, 'Top-performing sellers with enhanced features'),

-- Admin Roles
('Support Admin', 'Admin', NULL, 'Customer service and support staff'),
('Content Moderator', 'Admin', NULL, 'Manages platform content'),
('Operations Admin', 'Admin', NULL, 'Manages day-to-day operations'),
('Seller Manager', 'Admin', NULL, 'Manages seller accounts and relationships'),
('Finance Admin', 'Admin', NULL, 'Manages financial operations'),
('System Admin', 'Admin', NULL, 'Technical administration'),
('Super Admin', 'Admin', NULL, 'Full platform access'),

-- Delivery Roles
('Delivery Partner', 'Delivery', NULL, 'Standard delivery personnel'),
('Delivery Supervisor', 'Delivery', NULL, 'Manages delivery operations');

-- ============================================
-- SEED DATA - PERMISSIONS
-- ============================================

INSERT INTO permissions (permission_name, permission_code, description, resource_type) VALUES
-- Product Permissions
('view_products', 'product.view', 'View product catalog', 'Product'),
('search_products', 'product.search', 'Search products', 'Product'),
('create_product', 'product.create', 'Create product listings', 'Product'),
('edit_own_product', 'product.edit.own', 'Edit own products', 'Product'),
('edit_any_product', 'product.edit.any', 'Edit any product', 'Product'),
('delete_product', 'product.delete', 'Delete products', 'Product'),
('approve_product', 'product.approve', 'Approve product listings', 'Product'),

-- Order Permissions
('place_order', 'order.create', 'Place orders', 'Order'),
('view_own_orders', 'order.view.own', 'View own orders', 'Order'),
('view_all_orders', 'order.view.all', 'View all orders', 'Order'),
('update_order_status', 'order.update.status', 'Update order status', 'Order'),
('cancel_order', 'order.cancel', 'Cancel orders', 'Order'),
('process_refund', 'order.refund', 'Process refunds', 'Order'),

-- User Management Permissions
('view_own_profile', 'user.view.own', 'View own profile', 'User'),
('edit_own_profile', 'user.edit.own', 'Edit own profile', 'User'),
('view_other_users', 'user.view.other', 'View other users', 'User'),
('create_user', 'user.create', 'Create users', 'User'),
('edit_user', 'user.edit', 'Edit users', 'User'),
('delete_user', 'user.delete', 'Delete users', 'User'),
('assign_roles', 'user.role.assign', 'Assign roles to users', 'User'),

-- Analytics Permissions
('view_own_analytics', 'analytics.view.own', 'View own analytics', 'Analytics'),
('view_seller_analytics', 'analytics.view.seller', 'View seller analytics', 'Analytics'),
('view_financial_reports', 'analytics.view.financial', 'View financial reports', 'Analytics'),
('view_platform_analytics', 'analytics.view.platform', 'View platform analytics', 'Analytics'),

-- Seller Management Permissions
('approve_seller', 'seller.approve', 'Approve seller applications', 'Seller'),
('manage_seller', 'seller.manage', 'Manage seller accounts', 'Seller'),
('manage_seller_analytics', 'seller.analytics', 'View seller analytics (management)', 'Seller'),

-- Delivery Permissions
('view_assigned_orders', 'delivery.view.assigned', 'View assigned delivery orders', 'Delivery'),
('update_delivery_status', 'delivery.update.status', 'Update delivery status', 'Delivery'),
('assign_delivery', 'delivery.assign', 'Assign orders to delivery partners', 'Delivery'),
('manage_delivery_partners', 'delivery.manage', 'Manage delivery partners', 'Delivery'),

-- System Permissions
('manage_system_config', 'system.config', 'Manage system configuration', 'System'),
('view_audit_logs', 'system.audit', 'View audit logs', 'System'),
('manage_roles', 'system.roles', 'Manage roles and permissions', 'System');

-- ============================================
-- SEED DATA - ROLE-PERMISSION MAPPINGS
-- ============================================

-- Note: This uses subqueries to get role and permission IDs dynamically
-- Guest Customer
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Guest Customer' AND p.permission_code IN ('product.view', 'product.search');

-- Registered Customer
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Registered Customer' AND p.permission_code IN 
('product.view', 'product.search', 'order.create', 'order.view.own', 'user.view.own', 'user.edit.own', 'analytics.view.own');

-- Premium Customer
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Premium Customer' AND p.permission_code IN 
('product.view', 'product.search', 'order.create', 'order.view.own', 'user.view.own', 'user.edit.own', 'analytics.view.own');

-- VIP Customer
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'VIP Customer' AND p.permission_code IN 
('product.view', 'product.search', 'order.create', 'order.view.own', 'user.view.own', 'user.edit.own', 'analytics.view.own');

-- Basic Seller
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Basic Seller' AND p.permission_code IN 
('product.view', 'product.search', 'product.create', 'product.edit.own', 'order.view.own', 'order.update.status', 'user.view.own', 'user.edit.own', 'analytics.view.own');

-- Verified Seller
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Verified Seller' AND p.permission_code IN 
('product.view', 'product.search', 'product.create', 'product.edit.own', 'product.delete', 'order.view.own', 'order.update.status', 'user.view.own', 'user.edit.own', 'analytics.view.own', 'analytics.view.seller');

-- Store Manager
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Store Manager' AND p.permission_code IN 
('product.view', 'product.search', 'product.create', 'product.edit.own', 'product.delete', 'order.view.own', 'order.update.status', 'user.view.own', 'user.edit.own', 'analytics.view.own', 'analytics.view.seller', 'user.view.other');

-- Premium Seller
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Premium Seller' AND p.permission_code IN 
('product.view', 'product.search', 'product.create', 'product.edit.own', 'product.delete', 'order.view.own', 'order.update.status', 'user.view.own', 'user.edit.own', 'analytics.view.own', 'analytics.view.seller');

-- Support Admin
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Support Admin' AND p.permission_code IN 
('order.view.all', 'order.update.status', 'order.cancel', 'order.refund', 'user.view.other', 'system.audit');

-- Content Moderator
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Content Moderator' AND p.permission_code IN 
('product.view', 'product.edit.any', 'product.approve', 'product.delete');

-- Operations Admin
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Operations Admin' AND p.permission_code IN 
('order.view.all', 'order.update.status', 'delivery.view.assigned', 'delivery.assign', 'delivery.manage', 'analytics.view.platform');

-- Seller Manager
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Seller Manager' AND p.permission_code IN 
('seller.approve', 'seller.manage', 'user.view.other', 'user.edit', 'user.role.assign', 'analytics.view.seller');

-- Finance Admin
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Finance Admin' AND p.permission_code IN 
('order.view.all', 'order.refund', 'analytics.view.financial', 'analytics.view.platform');

-- System Admin
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'System Admin' AND p.permission_code IN 
('system.config', 'system.audit', 'system.roles');

-- Super Admin (All permissions)
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Super Admin';

-- Delivery Partner
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Delivery Partner' AND p.permission_code IN 
('delivery.view.assigned', 'delivery.update.status');

-- Delivery Supervisor
INSERT INTO role_permissions (role_id, permission_id) 
SELECT r.id, p.id FROM roles r, permissions p 
WHERE r.role_name = 'Delivery Supervisor' AND p.permission_code IN 
('delivery.view.assigned', 'delivery.update.status', 'delivery.assign', 'delivery.manage', 'order.view.all');

-- ============================================
-- SEED DATA - USERS
-- ============================================

INSERT INTO users (full_name, email, phone, address) VALUES
('Satvik', 'satvik@example.com', '9999999999', 'Flat 101, Bandra, Mumbai'),
('rohit', 'rohit@example.com', '8888888888', 'Villa 22, Koramangala, Bangalore'),
('premium_user', 'premium@example.com', '7777777777', 'Premium Address, Mumbai'),
('Super Admin', 'admin@vastra.com', '1111111111', 'Admin Office');

-- ============================================
-- SEED DATA - SELLERS
-- ============================================

INSERT INTO sellers (brand_name, email, phone, warehouse_addr) VALUES
('Urban Vogue', 'urban@fashion.com', '7777777777', 'Indiranagar Warehouse'),
('Nike Official', 'nike@brand.com', '6666666666', 'Delhi Hub'),
('Premium Store', 'premium@seller.com', '5555555555', 'Mumbai Hub');

-- ============================================
-- SEED DATA - DELIVERY PARTNERS
-- ============================================

INSERT INTO delivery_partners (name, email, phone, vehicle_no, status) VALUES
('FastKart Logistics', 'rider@logistics.com', '5555555555', 'MH-01-AB-1234', 'Available'),
('Super Delivery', 'super@delivery.com', '4444444444', 'DL-02-CD-5678', 'Available');

-- ============================================
-- SEED DATA - PRODUCTS
-- ============================================

INSERT INTO products (seller_email, name, description, price, category, size_options, image_url) VALUES
('urban@fashion.com', 'Floral Summer Dress', 'Breezy cotton dress for summer', 1299.00, 'Women', 'S,M,L', 'https://images.unsplash.com/photo-1572804013309-59a88b7e92f1?w=800&q=80'),
('urban@fashion.com', 'Classic Denim Jacket', 'Rugged blue denim', 2499.00, 'Men', 'M,L,XL', 'https://images.unsplash.com/photo-1576871337622-98d48d1cf531?w=800&q=80'),
('nike@brand.com', 'Air Max Sneakers', 'High performance running shoes', 8999.00, 'Men', '8,9,10', 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=800&q=80'),
('nike@brand.com', 'Yoga Leggings', 'Stretchable comfort wear', 1599.00, 'Women', 'S,M,L,XL', 'https://images.unsplash.com/photo-1506619216599-9d16d0903dfd?w=800&q=80'),
('urban@fashion.com', 'Kids Hoodie', 'Warm winter wear', 999.00, 'Kids', '2Y,4Y,6Y', 'https://images.unsplash.com/photo-1519238263496-63f82a0ef963?w=800&q=80');

-- ============================================
-- SEED DATA - USER ROLE ASSIGNMENTS
-- ============================================

INSERT INTO user_roles (user_email, user_type, role_id, assigned_by, is_active) 
SELECT 'satvik@example.com', 'Customer', r.id, 'system', TRUE 
FROM roles r WHERE r.role_name = 'Registered Customer';

INSERT INTO user_roles (user_email, user_type, role_id, assigned_by, is_active) 
SELECT 'rohit@example.com', 'Customer', r.id, 'system', TRUE 
FROM roles r WHERE r.role_name = 'Registered Customer';

INSERT INTO user_roles (user_email, user_type, role_id, assigned_by, is_active) 
SELECT 'premium@example.com', 'Customer', r.id, 'system', TRUE 
FROM roles r WHERE r.role_name = 'Premium Customer';

INSERT INTO user_roles (user_email, user_type, role_id, assigned_by, is_active) 
SELECT 'urban@fashion.com', 'Seller', r.id, 'system', TRUE 
FROM roles r WHERE r.role_name = 'Basic Seller';

INSERT INTO user_roles (user_email, user_type, role_id, assigned_by, is_active) 
SELECT 'nike@brand.com', 'Seller', r.id, 'system', TRUE 
FROM roles r WHERE r.role_name = 'Verified Seller';

INSERT INTO user_roles (user_email, user_type, role_id, assigned_by, is_active) 
SELECT 'premium@seller.com', 'Seller', r.id, 'system', TRUE 
FROM roles r WHERE r.role_name = 'Premium Seller';

INSERT INTO user_roles (user_email, user_type, role_id, assigned_by, is_active) 
SELECT 'rider@logistics.com', 'Delivery', r.id, 'system', TRUE 
FROM roles r WHERE r.role_name = 'Delivery Partner';

INSERT INTO user_roles (user_email, user_type, role_id, assigned_by, is_active) 
SELECT 'super@delivery.com', 'Delivery', r.id, 'system', TRUE 
FROM roles r WHERE r.role_name = 'Delivery Supervisor';

INSERT INTO user_roles (user_email, user_type, role_id, assigned_by, is_active) 
SELECT 'admin@vastra.com', 'Admin', r.id, 'system', TRUE 
FROM roles r WHERE r.role_name = 'Super Admin';

-- ============================================
-- COMPLETION MESSAGE
-- ============================================

SELECT 'Database setup completed successfully!' AS Status;
SELECT COUNT(*) AS 'Total Roles' FROM roles;
SELECT COUNT(*) AS 'Total Permissions' FROM permissions;
SELECT COUNT(*) AS 'Total Users' FROM users;
SELECT COUNT(*) AS 'Total Sellers' FROM sellers;
SELECT COUNT(*) AS 'Total Products' FROM products;
SELECT COUNT(*) AS 'Total Payments' FROM payments;
