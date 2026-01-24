# Vastra RBAC System - Quick Reference Guide

## Overview
The Vastra platform now implements a comprehensive Role-Based Access Control (RBAC) system with hierarchical roles and granular permissions.

## Quick Start

### Login Credentials

#### Customers
- **Registered Customer**: `satvik@example.com` or `rohit@example.com`
- **Premium Customer**: `premium@example.com`

#### Sellers
- **Basic Seller**: `urban@fashion.com`
- **Verified Seller**: `nike@brand.com`
- **Premium Seller**: `premium@seller.com`

#### Delivery Partners
- **Delivery Partner**: `rider@logistics.com`
- **Delivery Supervisor**: `super@delivery.com`

#### Admins
- **Super Admin**: `admin@vastra.com`

## Role Hierarchy Summary

### Customer Roles (4 levels)
1. **Guest Customer** - Browse only
2. **Registered Customer** - Full shopping features
3. **Premium Customer** - Enhanced features + early access
4. **VIP Customer** - Exclusive benefits

### Seller Roles (5 levels)
1. **Seller Applicant** - Pending approval
2. **Basic Seller** - Limited features (50 products max)
3. **Verified Seller** - Full seller features
4. **Store Manager** - Multi-store management
5. **Premium Seller** - Top-tier sellers

### Admin Roles (7 levels)
1. **Support Admin** - Customer support
2. **Content Moderator** - Content management
3. **Operations Admin** - Day-to-day operations
4. **Seller Manager** - Seller account management
5. **Finance Admin** - Financial operations
6. **System Admin** - Technical administration
7. **Super Admin** - Full platform access

### Delivery Roles (2 levels)
1. **Delivery Partner** - Standard delivery
2. **Delivery Supervisor** - Delivery management

## Key Permissions

### Product Permissions
- `product.view` - View products
- `product.create` - Create products
- `product.edit.own` - Edit own products
- `product.edit.any` - Edit any product
- `product.delete` - Delete products
- `product.approve` - Approve products

### Order Permissions
- `order.create` - Place orders
- `order.view.own` - View own orders
- `order.view.all` - View all orders
- `order.update.status` - Update order status
- `order.cancel` - Cancel orders
- `order.refund` - Process refunds

### User Management Permissions
- `user.view.own` - View own profile
- `user.edit.own` - Edit own profile
- `user.view.other` - View other users
- `user.create` - Create users
- `user.edit` - Edit users
- `user.delete` - Delete users
- `user.role.assign` - Assign roles

### Analytics Permissions
- `analytics.view.own` - View own analytics
- `analytics.view.seller` - View seller analytics
- `analytics.view.financial` - View financial reports
- `analytics.view.platform` - View platform analytics

## Database Schema

### Core RBAC Tables
- `roles` - All available roles
- `permissions` - All available permissions
- `role_permissions` - Maps roles to permissions
- `user_roles` - Maps users to roles
- `audit_logs` - Tracks all actions

### Business Tables
- `users` - Customer accounts
- `sellers` - Seller accounts
- `delivery_partners` - Delivery accounts
- `products` - Product catalog
- `orders` - Order records
- `order_logs` - Order status history

## API Functions

### Role Management
```python
get_user_role(user_email, user_type)  # Get user's role
assign_role_to_user(user_email, user_type, role_name, assigned_by)  # Assign role
has_permission(user_email, user_type, permission_code)  # Check permission
log_audit(user_email, action, resource_type, resource_id, old_value, new_value)  # Log action
```

## Testing the System

1. **Login as different roles** to see different features
2. **Try unauthorized actions** - should show permission errors
3. **Check audit logs** as Super Admin to see all actions
4. **View role-specific dashboards** - each role sees different menus

## Security Features

- ✅ Permission checks on all operations
- ✅ Audit logging for all actions
- ✅ Role-based UI rendering
- ✅ Data access restrictions
- ✅ Transaction safety

## Next Steps

- Review `RBAC_DESIGN.md` for complete documentation
- Test with different user roles
- Customize permissions as needed
- Add more roles/permissions as platform grows

---

**For detailed documentation, see `RBAC_DESIGN.md`**
