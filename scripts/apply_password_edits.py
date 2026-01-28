#!/usr/bin/env python3
"""
This script applies all password functionality changes to dicia3.py
Run this script to automatically add password support for customers.
"""

import re
import sys

def apply_changes():
    # Read the file
    with open('dicia3.py', 'r', encoding='utf-8') as f:
        content = f.read()
    
    original_content = content
    
    # 1. Add bcrypt import
    if 'import bcrypt' not in content:
        content = content.replace(
            'from docx.enum.text import WD_ALIGN_PARAGRAPH',
            'from docx.enum.text import WD_ALIGN_PARAGRAPH\nimport bcrypt'
        )
        print("✅ Added bcrypt import")
    
    # 2. Update users table creation
    old_table = """CREATE TABLE users (
                id INT AUTO_INCREMENT PRIMARY KEY, full_name VARCHAR(100), email VARCHAR(100) UNIQUE, phone VARCHAR(20), address TEXT)"""
    new_table = """CREATE TABLE users (
                id INT AUTO_INCREMENT PRIMARY KEY, full_name VARCHAR(100), email VARCHAR(100) UNIQUE, phone VARCHAR(20), address TEXT, password VARCHAR(255) DEFAULT NULL)"""
    
    if old_table in content:
        content = content.replace(old_table, new_table)
        print("✅ Updated users table to include password column")
    
    # 3. Add ALTER TABLE after table creation
    if 'ALTER TABLE users ADD COLUMN password' not in content:
        content = content.replace(
            '        for t in tables: cursor.execute(t)\n\n        # --- SEED RBAC DATA ---',
            '        for t in tables: cursor.execute(t)\n\n        # Add password column if it doesn\'t exist (for existing databases)\n        try:\n            cursor.execute("ALTER TABLE users ADD COLUMN password VARCHAR(255) DEFAULT NULL")\n        except Error:\n            pass  # Column already exists\n\n        # --- SEED RBAC DATA ---'
        )
        print("✅ Added ALTER TABLE statement")
    
    # 4. Update register_customer function signature and implementation
    old_func_start = 'def register_customer(full_name, email, phone, address):'
    new_func_start = 'def register_customer(full_name, email, phone, address, password=None):'
    
    if old_func_start in content and 'password=None' not in content:
        content = content.replace(old_func_start, new_func_start)
        print("✅ Updated register_customer function signature")
        
        # Update the INSERT statement
        old_insert = """        # Insert new customer
        cursor.execute(\"\"\"
            INSERT INTO users (full_name, email, phone, address)
            VALUES (%s, %s, %s, %s)
        \"\"\", (full_name, email, phone, address))"""
        
        new_insert = """        # Hash password if provided
        hashed_password = None
        if password:
            hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        # Insert new customer
        cursor.execute(\"\"\"
            INSERT INTO users (full_name, email, phone, address, password)
            VALUES (%s, %s, %s, %s, %s)
        \"\"\", (full_name, email, phone, address, hashed_password))"""
        
        if old_insert in content:
            content = content.replace(old_insert, new_insert)
            print("✅ Updated register_customer INSERT statement")
    
    # 5. Update check_login function
    old_check_login = 'def check_login(email, role_type):'
    new_check_login = 'def check_login(email, role_type, password=None):'
    
    if old_check_login in content and 'password=None' not in content.split('def check_login')[1].split('\n')[0]:
        content = content.replace(old_check_login, new_check_login)
        print("✅ Updated check_login function signature")
        
        # Add password verification before role check
        old_role_check = """        # User exists, check for role
        user_role = get_user_role(email, role_type)"""
        
        new_role_check = """        # For customers, verify password if provided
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
        user_role = get_user_role(email, role_type)"""
        
        if old_role_check in content and 'For customers, verify password' not in content:
            content = content.replace(old_role_check, new_role_check)
            print("✅ Added password verification to check_login")
    
    # 6. Add password change function before main()
    password_change_func = '''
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

'''
    
    if 'def change_customer_password' not in content:
        content = content.replace('# ============ 5. APP UI ============', password_change_func + '# ============ 5. APP UI ============')
        print("✅ Added password change function")
    
    # 7. Update login form to include password field
    old_login = """                    role_type = st.selectbox("Role Type", ["Customer", "Seller", "Delivery", "Admin"], 
                                             help="Select the type of account you want to log in as")
                    
                    # Auto-detect role type hint"""
    
    new_login = """                    role_type = st.selectbox("Role Type", ["Customer", "Seller", "Delivery", "Admin"], 
                                             help="Select the type of account you want to log in as")
                    
                    # Show password field only for customers
                    password = None
                    if role_type == "Customer":
                        password = st.text_input("Password", type="password", 
                                                 help="Enter your password")
                    
                    # Auto-detect role type hint"""
    
    if old_login in content and 'Show password field only for customers' not in content:
        content = content.replace(old_login, new_login)
        print("✅ Updated login form to include password field")
        
        # Update login button handler
        old_login_handler = """                    if st.form_submit_button("Login", type="primary", use_container_width=True):
                        user_role = check_login(email, role_type)"""
        
        new_login_handler = """                    if st.form_submit_button("Login", type="primary", use_container_width=True):
                        # For customers, password is required
                        if role_type == "Customer" and not password:
                            st.error("❌ Please enter your password")
                        else:
                            user_role = check_login(email, role_type, password)"""
        
        if old_login_handler in content:
            content = content.replace(old_login_handler, new_login_handler)
            print("✅ Updated login button handler")
    
    # 8. Update registration form
    old_reg_fields = """                    reg_address = st.text_area("Delivery Address *", placeholder="Enter your complete delivery address", 
                                              height=100, help="Your default delivery address")
                    
                    st.markdown("---")"""
    
    new_reg_fields = """                    reg_address = st.text_area("Delivery Address *", placeholder="Enter your complete delivery address", 
                                              height=100, help="Your default delivery address")
                    reg_password = st.text_input("Password *", type="password", 
                                                help="Create a secure password (min 6 characters)")
                    reg_confirm_password = st.text_input("Confirm Password *", type="password", 
                                                        help="Re-enter your password to confirm")
                    
                    st.markdown("---")"""
    
    if old_reg_fields in content and 'reg_password = st.text_input("Password *"' not in content:
        content = content.replace(old_reg_fields, new_reg_fields)
        print("✅ Added password fields to registration form")
        
        # Update validation
        old_validation = """                        # Validation
                        if not all([reg_name, reg_email, reg_phone, reg_address]):
                            st.error("❌ Please fill in all required fields (*)")"""
        
        new_validation = """                        # Validation
                        if not all([reg_name, reg_email, reg_phone, reg_address, reg_password, reg_confirm_password]):
                            st.error("❌ Please fill in all required fields (*)")"""
        
        if old_validation in content:
            content = content.replace(old_validation, new_validation)
            print("✅ Updated registration validation")
            
            # Add password validation
            old_password_validation = """                        elif len(reg_address.strip()) < 10:
                            st.error("❌ Please enter a complete delivery address (at least 10 characters)")
                        else:"""
            
            new_password_validation = """                        elif len(reg_address.strip()) < 10:
                            st.error("❌ Please enter a complete delivery address (at least 10 characters)")
                        elif len(reg_password) < 6:
                            st.error("❌ Password must be at least 6 characters long")
                        elif reg_password != reg_confirm_password:
                            st.error("❌ Passwords do not match. Please try again.")
                        else:"""
            
            if old_password_validation in content:
                content = content.replace(old_password_validation, new_password_validation)
                print("✅ Added password validation")
                
                # Update register_customer call
                old_register_call = """                            # Register the customer
                            if register_customer(reg_name.strip(), reg_email.strip().lower(), reg_phone.strip(), reg_address.strip()):"""
                
                new_register_call = """                            # Register the customer
                            if register_customer(reg_name.strip(), reg_email.strip().lower(), reg_phone.strip(), reg_address.strip(), reg_password):"""
                
                if old_register_call in content:
                    content = content.replace(old_register_call, new_register_call)
                    print("✅ Updated register_customer call with password")
    
    # 9. Add password change UI to customer profile
    old_profile_buttons = """                            with col2:
                                if st.button("✏️ Edit Profile", type="primary", use_container_width=True):
                                    st.session_state["editing_profile"] = True
                                    st.rerun()
                                
                                if st.button("📋 View Order History", use_container_width=True):
                                    # This will be handled by the menu radio button
                                    pass"""
    
    new_profile_buttons = """                            with col2:
                                if st.button("✏️ Edit Profile", type="primary", use_container_width=True):
                                    st.session_state["editing_profile"] = True
                                    st.rerun()
                                
                                if st.button("📋 View Order History", use_container_width=True):
                                    # This will be handled by the menu radio button
                                    pass
                                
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
                                                    st.rerun()"""
    
    if old_profile_buttons in content and 'Change Password' not in content.split('with col2:')[1].split('else:')[0] if 'with col2:' in content else '':
        # More careful replacement
        if 'st.markdown("### Change Password")' not in content:
            # Find the exact location after the View Order History button
            pattern = r'(                                if st\.button\("📋 View Order History", use_container_width=True\):\s+# This will be handled by the menu radio button\s+pass)'
            replacement = r'''\1
                                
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
                                                    st.rerun()'''
            content = re.sub(pattern, replacement, content)
            print("✅ Added password change UI to customer profile")
    
    # Write back if changes were made
    if content != original_content:
        with open('dicia3.py', 'w', encoding='utf-8') as f:
            f.write(content)
        print("\n✅ All password functionality changes applied successfully!")
        print("📝 Please review the changes and test the application.")
        return True
    else:
        print("⚠️ No changes were made. The file may already have these changes.")
        return False

if __name__ == "__main__":
    try:
        apply_changes()
    except Exception as e:
        print(f"❌ Error applying changes: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
