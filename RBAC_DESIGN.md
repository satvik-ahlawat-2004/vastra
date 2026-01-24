# Vastra E-Commerce Platform - Role-Based Access Control (RBAC) Design

## Overview
This document defines the complete role hierarchy, privileges, and access control structure for the Vastra e-commerce platform.

---

## 1. CUSTOMER PROFILE HIERARCHY

### 1.1 Guest Customer
**Description**: Unregistered visitors browsing the platform
- **Privileges**:
  - View product catalog (read-only)
  - Search products
  - View product details
  - Add items to cart (session-based)
- **Restrictions**:
  - Cannot place orders
  - Cannot access order history
  - Cannot write reviews
  - Cannot access wishlist
  - Cart expires on session end

### 1.2 Registered Customer
**Description**: Basic registered user
- **Privileges** (inherits Guest Customer +):
  - Place orders
  - View own order history
  - Manage own profile
  - Create wishlist
  - Write product reviews
  - Rate products (1-5 stars)
  - Request returns/refunds (own orders)
  - Track order status
  - Save multiple delivery addresses
- **Restrictions**:
  - Cannot access other users' data
  - Cannot modify order after placement
  - Limited to standard shipping options
  - No early access to sales

### 1.3 Premium Customer
**Description**: Subscribed premium members
- **Privileges** (inherits Registered Customer +):
  - Early access to sales (24-48 hours)
  - Free express shipping
  - Exclusive premium-only products
  - Priority customer support
  - Extended return window (30 → 60 days)
  - Birthday discounts
  - Access to loyalty points program
  - Product recommendations based on purchase history
- **Restrictions**:
  - Cannot access seller/admin features
  - Cannot modify other users' orders

### 1.4 VIP Customer
**Description**: High-value customers with special status
- **Privileges** (inherits Premium Customer +):
  - Personal shopping assistant
  - Custom product requests
  - Invitation-only events
  - Highest priority support
  - Special discount codes (up to 30% off)
  - Free alterations on select items
  - Access to limited edition collections
- **Restrictions**:
  - Same as Premium Customer

---

## 2. SELLER PROFILE HIERARCHY

### 2.1 Seller Applicant
**Description**: Pending seller registration
- **Privileges**:
  - Submit seller application
  - View application status
  - Upload business documents
- **Restrictions**:
  - Cannot list products
  - Cannot access seller dashboard
  - Cannot manage orders
  - Account pending admin approval

### 2.2 Basic Seller
**Description**: Newly approved seller with limited features
- **Privileges**:
  - Create product listings (max 50 products)
  - Edit own products
  - View own orders
  - Update order status (Pack → Ship)
  - View basic analytics (sales, revenue)
  - Manage own profile
- **Restrictions**:
  - Cannot delete products (request admin)
  - Limited product categories
  - Standard commission rates
  - No bulk operations
  - Cannot manage other sellers

### 2.3 Verified Seller
**Description**: Established seller with verified status
- **Privileges** (inherits Basic Seller +):
  - Unlimited product listings
  - Access to all product categories
  - Advanced analytics dashboard
  - Bulk product operations (import/export)
  - Create discount coupons
  - Manage inventory levels
  - Set product variants (size, color, etc.)
  - Access to seller support
  - Request featured placement
- **Restrictions**:
  - Cannot access other sellers' data
  - Cannot modify platform settings
  - Cannot manage delivery partners

### 2.4 Store Manager
**Description**: Manages multiple seller accounts or store locations
- **Privileges** (inherits Verified Seller +):
  - Manage multiple seller accounts (if authorized)
  - Assign roles to store staff
  - View consolidated reports across stores
  - Manage store inventory across locations
  - Create and manage store staff accounts
  - Set store-level policies
- **Restrictions**:
  - Limited to assigned stores/accounts
  - Cannot access admin features
  - Cannot modify platform-wide settings

### 2.5 Premium Seller
**Description**: Top-performing sellers with enhanced features
- **Privileges** (inherits Verified Seller +):
  - Featured placement in search results
  - Lower commission rates
  - Priority seller support
  - Access to beta features
  - Advanced marketing tools
  - Custom storefront design options
  - Analytics API access
  - Bulk discount management
- **Restrictions**:
  - Same as Verified Seller

---

## 3. ADMIN PROFILE HIERARCHY

### 3.1 Support Admin
**Description**: Customer service and support staff
- **Privileges**:
  - View customer orders (read-only)
  - View customer profiles (read-only)
  - Update order status (with restrictions)
  - Process refunds/returns
  - View support tickets
  - Respond to customer inquiries
  - Access order logs
- **Restrictions**:
  - Cannot modify product data
  - Cannot access seller management
  - Cannot modify user roles
  - Cannot access financial reports
  - Cannot delete data
  - Read-only access to most admin features

### 3.2 Content Moderator
**Description**: Manages platform content
- **Privileges**:
  - Review and approve product listings
  - Moderate product reviews
  - Remove inappropriate content
  - Flag suspicious products
  - Manage product categories
  - Edit product descriptions (with approval workflow)
- **Restrictions**:
  - Cannot modify orders
  - Cannot access financial data
  - Cannot manage users
  - Cannot change platform settings

### 3.3 Operations Admin
**Description**: Manages day-to-day operations
- **Privileges**:
  - View all orders
  - Update order status
  - Manage delivery partners
  - Assign delivery partners to orders
  - View operational analytics
  - Manage inventory alerts
  - Process bulk operations
  - Access order logs
- **Restrictions**:
  - Cannot modify user roles
  - Cannot access financial settings
  - Cannot modify platform configuration
  - Cannot delete critical data

### 3.4 Seller Manager
**Description**: Manages seller accounts and relationships
- **Privileges**:
  - Approve/reject seller applications
  - Manage seller accounts (create, edit, suspend)
  - Assign seller roles
  - View seller analytics
  - Manage seller commissions
  - Resolve seller disputes
  - Access seller support tickets
- **Restrictions**:
  - Cannot modify customer accounts
  - Cannot access financial reports
  - Cannot change platform settings
  - Limited to seller-related operations

### 3.5 Finance Admin
**Description**: Manages financial operations
- **Privileges**:
  - View financial reports
  - Process payments
  - Manage refunds
  - View transaction history
  - Generate financial reports
  - Manage commission payouts
  - Access payment gateway settings
  - View revenue analytics
- **Restrictions**:
  - Cannot modify user accounts
  - Cannot change product data
  - Cannot modify platform settings
  - Read-only access to non-financial data

### 3.6 System Admin
**Description**: Technical administration
- **Privileges**:
  - Manage system configuration
  - Access system logs
  - Manage API keys
  - Configure integrations
  - Manage database (read-only, backup)
  - Monitor system performance
  - Manage server settings
  - Access technical support tools
- **Restrictions**:
  - Cannot modify business data
  - Cannot change user roles (except technical roles)
  - Cannot access financial data
  - Limited to technical operations

### 3.7 Super Admin
**Description**: Full platform access
- **Privileges** (inherits all admin roles):
  - Full access to all features
  - Manage all user accounts
  - Assign/revoke any role
  - Modify platform settings
  - Access all analytics and reports
  - Manage all data (create, read, update, delete)
  - Configure RBAC system
  - Manage system integrations
  - Access audit logs
  - Override any restrictions
- **Restrictions**:
  - None (full access)

---

## 4. DELIVERY PARTNER HIERARCHY

### 4.1 Delivery Partner
**Description**: Standard delivery personnel
- **Privileges**:
  - View assigned orders
  - Update order status (Pickup → Out for Delivery → Delivered)
  - View delivery routes
  - Mark delivery attempts
  - Upload delivery proof (signature, photo)
  - View own delivery history
- **Restrictions**:
  - Cannot access customer personal data (except delivery address)
  - Cannot modify order details
  - Cannot access other delivery partners' orders
  - Cannot view financial information

### 4.2 Delivery Supervisor
**Description**: Manages delivery operations
- **Privileges** (inherits Delivery Partner +):
  - Assign orders to delivery partners
  - View all delivery orders
  - Manage delivery partner accounts
  - View delivery analytics
  - Optimize delivery routes
  - Handle delivery disputes
  - Access delivery reports
- **Restrictions**:
  - Cannot modify order details
  - Cannot access customer financial data
  - Limited to delivery operations

---

## 5. PERMISSION MATRIX

### 5.1 Product Permissions
| Permission | Guest | Customer | Premium | Seller | Verified Seller | Store Manager | Support Admin | Content Mod | Super Admin |
|------------|-------|----------|---------|--------|-----------------|--------------|---------------|-------------|-------------|
| View Products | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Search Products | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Create Product | ❌ | ❌ | ❌ | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ |
| Edit Own Product | ❌ | ❌ | ❌ | ✅ | ✅ | ✅ | ❌ | ⚠️ | ✅ |
| Edit Any Product | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ⚠️ | ✅ |
| Delete Product | ❌ | ❌ | ❌ | ⚠️ | ✅ | ✅ | ❌ | ⚠️ | ✅ |
| Approve Product | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | ✅ |

### 5.2 Order Permissions
| Permission | Customer | Premium | Seller | Verified Seller | Support Admin | Operations Admin | Super Admin |
|------------|----------|---------|--------|-----------------|---------------|------------------|-------------|
| Place Order | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ | ✅ |
| View Own Orders | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| View All Orders | ❌ | ❌ | ❌ | ❌ | ✅ | ✅ | ✅ |
| Update Order Status | ❌ | ❌ | ✅ | ✅ | ⚠️ | ✅ | ✅ |
| Cancel Order | ⚠️ | ⚠️ | ❌ | ❌ | ✅ | ✅ | ✅ |
| Process Refund | ❌ | ❌ | ❌ | ❌ | ✅ | ❌ | ✅ |

### 5.3 User Management Permissions
| Permission | Customer | Seller | Support Admin | Seller Manager | Super Admin |
|------------|----------|--------|---------------|----------------|-------------|
| View Own Profile | ✅ | ✅ | ✅ | ✅ | ✅ |
| Edit Own Profile | ✅ | ✅ | ❌ | ❌ | ✅ |
| View Other Users | ❌ | ❌ | ✅ | ✅ | ✅ |
| Create User | ❌ | ❌ | ❌ | ⚠️ | ✅ |
| Edit User | ❌ | ❌ | ⚠️ | ✅ | ✅ |
| Delete User | ❌ | ❌ | ❌ | ⚠️ | ✅ |
| Assign Roles | ❌ | ❌ | ❌ | ⚠️ | ✅ |

### 5.4 Analytics Permissions
| Permission | Customer | Seller | Verified Seller | Finance Admin | Super Admin |
|------------|----------|--------|----------------|---------------|-------------|
| View Own Analytics | ✅ | ✅ | ✅ | ❌ | ✅ |
| View Seller Analytics | ❌ | ✅ | ✅ | ✅ | ✅ |
| View Financial Reports | ❌ | ❌ | ❌ | ✅ | ✅ |
| View Platform Analytics | ❌ | ❌ | ❌ | ❌ | ✅ |

**Legend**: ✅ Full Access | ⚠️ Conditional/Restricted Access | ❌ No Access

---

## 6. DATA ACCESS RULES

### 6.1 Customer Data Access
- **Customers**: Can only access their own data
- **Sellers**: Can view customer data only for their own orders (name, address for delivery)
- **Support Admin**: Can view customer data for support purposes
- **Super Admin**: Full access to all customer data

### 6.2 Product Data Access
- **Customers**: Read-only access to published products
- **Sellers**: Full access to own products, read-only to others
- **Content Moderator**: Read-write access to all products for moderation
- **Super Admin**: Full access to all products

### 6.3 Order Data Access
- **Customers**: Own orders only
- **Sellers**: Orders for their products only
- **Support/Operations Admin**: All orders (with restrictions on modifications)
- **Super Admin**: Full access to all orders

### 6.4 Financial Data Access
- **Customers**: Own transaction history only
- **Sellers**: Own revenue and commission data
- **Finance Admin**: All financial data
- **Super Admin**: Full access

---

## 7. SECURITY CONSIDERATIONS

### 7.1 Authentication
- All users must authenticate before accessing the platform
- Multi-factor authentication (MFA) required for:
  - Super Admin
  - Finance Admin
  - System Admin
  - Store Managers

### 7.2 Authorization
- Role-based access control enforced at API and UI levels
- Permission checks on every data access operation
- Audit logging for all privileged operations

### 7.3 Data Privacy
- Customer PII (Personally Identifiable Information) protected
- Sellers cannot access customer payment information
- Delivery partners only see delivery addresses
- GDPR compliance for data access and deletion

### 7.4 Audit Trail
- All role assignments logged
- All permission changes tracked
- All data modifications recorded with user ID and timestamp
- Regular security audits

---

## 8. IMPLEMENTATION NOTES

### 8.1 Database Schema
- `roles` table: Defines all roles with hierarchy
- `permissions` table: Defines all permissions
- `role_permissions` table: Maps roles to permissions
- `user_roles` table: Maps users to roles
- `audit_logs` table: Tracks all access and changes

### 8.2 API Endpoints
- All endpoints must check permissions before execution
- Return appropriate error codes (403 Forbidden) for unauthorized access
- Rate limiting based on role

### 8.3 UI Components
- Show/hide features based on user role
- Disable actions user doesn't have permission for
- Display appropriate error messages

---

## 9. ROLE UPGRADE/DOWNGRADE RULES

### 9.1 Automatic Upgrades
- **Customer → Premium**: Based on subscription payment
- **Customer → VIP**: Based on lifetime purchase value (e.g., ₹1,00,000+)
- **Basic Seller → Verified Seller**: After 100 successful orders and 4.5+ rating
- **Seller → Premium Seller**: Top 10% sellers by revenue

### 9.2 Manual Assignments
- All admin roles require manual assignment by Super Admin
- Store Manager roles assigned by Super Admin or Premium Seller
- Role changes logged in audit trail

### 9.3 Downgrades
- Premium Customer → Customer: On subscription cancellation
- Verified Seller → Basic Seller: On policy violations
- Any role → Suspended: On security violations

---

## 10. FUTURE EXTENSIONS

### 10.1 Custom Roles
- Ability to create custom roles with specific permission sets
- Useful for enterprise sellers with unique requirements

### 10.2 Time-Based Permissions
- Temporary role assignments
- Scheduled permission changes

### 10.3 Geographic Restrictions
- Role-based access to specific regions
- Compliance with local regulations

---

**Document Version**: 1.0  
**Last Updated**: January 2026  
**Maintained By**: Vastra Development Team
