# Vastra E-Commerce Platform

A complete e-commerce platform built with Streamlit and MySQL, featuring Role-Based Access Control (RBAC) for Customers, Sellers, Delivery Partners, and Admins.

## 🚀 Quick Start

### Prerequisites
- Python 3.7+
- MySQL Server
- Required packages: `streamlit`, `mysql-connector-python`, `pandas`

### Installation

1. **Install dependencies:**
   ```bash
   pip install streamlit mysql-connector-python pandas
   ```

2. **Start MySQL server:**
   ```bash
   # macOS
   brew services start mysql
   # or
   mysql.server start
   
   # Linux
   sudo systemctl start mysql
   ```

3. **Run the application:**
   ```bash
   streamlit run dicia3.py
   ```

The app will automatically:
- Create the `vastra` database if it doesn't exist
- Initialize all tables (users, sellers, products, orders, roles, permissions)
- Seed sample data
- Set up the complete RBAC system

## 📁 Project Files

### Essential Files

- **`dicia3.py`** - Main application file (the only file needed to run the project)
  - Contains all database connection logic
  - Initializes database and tables automatically
  - Implements complete RBAC system
  - Handles all user interfaces (Customer, Seller, Delivery, Admin)

### Documentation Files

- **`RBAC_DESIGN.md`** - Complete RBAC system documentation
  - Role hierarchies for all user types
  - Permission matrices
  - Security considerations

- **`RBAC_QUICK_REFERENCE.md`** - Quick reference guide
  - Test accounts
  - Permission codes
  - Database schema overview

- **`TROUBLESHOOTING.md`** - Troubleshooting guide
  - Common issues and solutions
  - Diagnostic commands

## 👥 Test Accounts

### Customer
- `satvik@example.com` (Registered Customer)
- `rohit@example.com` (Registered Customer)
- `premium@example.com` (Premium Customer)

### Seller
- `urban@fashion.com` (Basic Seller)
- `nike@brand.com` (Verified Seller)
- `premium@seller.com` (Premium Seller)

### Delivery
- `rider@logistics.com` (Delivery Partner)
- `super@delivery.com` (Delivery Supervisor)

### Admin
- `admin@vastra.com` (Super Admin)

## 🗄️ Database

- **Database Name:** `vastra`
- **Auto-created:** Yes (on first run)
- **Auto-initialized:** Yes (tables and seed data)

### View Data in MySQL

```sql
USE vastra;

-- View all customers
SELECT * FROM users;

-- View all sellers
SELECT * FROM sellers;

-- View all products
SELECT * FROM products;

-- View all orders
SELECT * FROM orders;
```

## ✨ Features

- **Customer Dashboard:** Browse products, add to cart, place orders, track order status
- **Seller Dashboard:** Add products, manage orders (Pack → Ship), view analytics
- **Delivery Dashboard:** Pick up and deliver orders
- **Admin Dashboard:** Full platform management
- **RBAC System:** Complete role-based access control with 18 roles
- **Product Management:** Sellers can add products that appear instantly on customer shop page
- **Order Management:** Complete order lifecycle tracking

## 🔧 Configuration

### MySQL Connection

The app automatically tries:
- Password: empty (default)
- Password: "123456"

To change, edit `get_connection()` function in `dicia3.py` (line 9-40).

## 📝 Notes

- All database operations are handled automatically
- No separate initialization scripts needed
- Products added by sellers are immediately saved to MySQL
- All actions are logged in audit_logs table

## 🆘 Support

See `TROUBLESHOOTING.md` for common issues and solutions.
