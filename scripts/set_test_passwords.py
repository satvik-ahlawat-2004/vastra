#!/usr/bin/env python3
"""
Script to set default passwords for test accounts and update the UI display
"""

import re

# Read the file
with open('dicia3.py', 'r', encoding='utf-8') as f:
    content = f.read()

original_content = content

# 1. Add function to set default passwords for test accounts
password_function = '''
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

'''

# Add the function before main()
if 'def set_default_test_passwords' not in content:
    content = content.replace('# ============ 5. APP UI ============', password_function + '# ============ 5. APP UI ============')
    print("✅ Added set_default_test_passwords function")

# 2. Call the function in init_db after role assignments
if 'set_default_test_passwords()' not in content:
    content = content.replace(
        "        assign_role_to_user('admin@vastra.com', 'Admin', 'Super Admin', 'system')\n\n        # 5. Products",
        "        assign_role_to_user('admin@vastra.com', 'Admin', 'Super Admin', 'system')\n\n        # Set default passwords for test accounts\n        set_default_test_passwords()\n\n        # 5. Products"
    )
    print("✅ Added call to set_default_test_passwords in init_db")

# 3. Update test accounts display to show passwords
old_test_accounts = """            with st.expander("ℹ️ Test Accounts", expanded=False):
                st.markdown(\"\"\"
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
                \"\"\")"""

new_test_accounts = """            with st.expander("ℹ️ Test Accounts", expanded=False):
                st.markdown(\"\"\"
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
                \"\"\")"""

if old_test_accounts in content:
    content = content.replace(old_test_accounts, new_test_accounts)
    print("✅ Updated test accounts display with passwords")

# Write back if changes were made
if content != original_content:
    with open('dicia3.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("\n✅ All changes applied successfully!")
    print("📝 Test accounts now have default password: password123")
else:
    print("⚠️ No changes were made. The file may already have these changes.")
