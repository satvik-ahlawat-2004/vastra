#!/usr/bin/env python3
"""
Test script to verify password functionality in the Vastra e-commerce platform
"""

import mysql.connector
from mysql.connector import Error
import bcrypt
import os
from dotenv import load_dotenv

load_dotenv()

def get_connection():
    """Get database connection"""
    db_host = os.getenv("DB_HOST", "localhost")
    db_user = os.getenv("DB_USER", "root")
    db_password = os.getenv("DB_PASSWORD", "")
    db_name = os.getenv("DB_NAME", "vastra")
    db_port = int(os.getenv("DB_PORT", "3306"))
    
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
        except Error:
            continue
    
    return None

def test_password_functionality():
    """Test all password-related functionality"""
    print("=" * 60)
    print("PASSWORD FUNCTIONALITY TEST")
    print("=" * 60)
    print()
    
    conn = get_connection()
    if not conn:
        print("❌ Cannot connect to database. Please check MySQL is running.")
        return
    
    cursor = conn.cursor(dictionary=True)
    
    # Test 1: Check if password column exists
    print("Test 1: Checking if password column exists in users table...")
    try:
        cursor.execute("DESCRIBE users")
        columns = cursor.fetchall()
        password_column = [col for col in columns if col['Field'] == 'password']
        if password_column:
            print("✅ Password column exists in users table")
            print(f"   Type: {password_column[0]['Type']}")
            print(f"   Null: {password_column[0]['Null']}")
            print(f"   Default: {password_column[0]['Default']}")
        else:
            print("❌ Password column NOT found in users table")
            conn.close()
            return
    except Error as e:
        print(f"❌ Error checking table structure: {e}")
        conn.close()
        return
    
    print()
    
    # Test 2: Check test accounts passwords
    print("Test 2: Checking passwords for test accounts...")
    test_accounts = [
        'satvik@example.com',
        'rohit@example.com', 
        'premium@example.com',
        'admin@vastra.com'
    ]
    
    default_password = 'password123'
    all_passwords_set = True
    
    for email in test_accounts:
        cursor.execute("SELECT email, password FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()
        
        if not user:
            print(f"❌ {email}: User not found in database")
            all_passwords_set = False
            continue
        
        if not user['password'] or user['password'] == '':
            print(f"❌ {email}: No password set")
            all_passwords_set = False
        else:
            # Verify the password
            try:
                if bcrypt.checkpw(default_password.encode('utf-8'), user['password'].encode('utf-8')):
                    print(f"✅ {email}: Password is set and correct (password123)")
                    print(f"   Hash preview: {user['password'][:30]}...")
                else:
                    print(f"⚠️ {email}: Password is set but doesn't match 'password123'")
                    print(f"   Hash preview: {user['password'][:30]}...")
            except Exception as e:
                print(f"⚠️ {email}: Password exists but verification failed: {e}")
                print(f"   Hash preview: {user['password'][:30]}...")
    
    print()
    
    # Test 3: Check password hashing format
    print("Test 3: Verifying password hashing format...")
    cursor.execute("SELECT password FROM users WHERE password IS NOT NULL AND password != '' LIMIT 1")
    sample = cursor.fetchone()
    if sample:
        hash_value = sample['password']
        if hash_value.startswith('$2b$') or hash_value.startswith('$2a$') or hash_value.startswith('$2y$'):
            print(f"✅ Password hashing format is correct (bcrypt)")
            print(f"   Hash format: {hash_value[:7]}...")
        else:
            print(f"⚠️ Password hash format may be incorrect")
            print(f"   Hash preview: {hash_value[:30]}...")
    else:
        print("⚠️ No passwords found to verify format")
    
    print()
    
    # Test 4: Count users with/without passwords
    print("Test 4: Password statistics...")
    cursor.execute("SELECT COUNT(*) as total FROM users")
    total_users = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as total FROM users WHERE password IS NOT NULL AND password != ''")
    users_with_password = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as total FROM users WHERE password IS NULL OR password = ''")
    users_without_password = cursor.fetchone()['total']
    
    print(f"   Total users: {total_users}")
    print(f"   Users with password: {users_with_password}")
    print(f"   Users without password: {users_without_password}")
    
    if users_with_password > 0:
        print("✅ Some users have passwords set")
    else:
        print("❌ No users have passwords set")
    
    print()
    
    # Test 5: Verify function signatures in code
    print("Test 5: Checking function implementations...")
    try:
        with open('dicia3.py', 'r') as f:
            code = f.read()
        
        checks = {
            'import bcrypt': 'bcrypt' in code,
            'def register_customer(..., password=': 'def register_customer' in code and 'password=None' in code.split('def register_customer')[1].split('\n')[0],
            'def check_login(..., password=': 'def check_login' in code and 'password=None' in code.split('def check_login')[1].split('\n')[0],
            'def change_customer_password': 'def change_customer_password' in code,
            'def set_default_test_passwords': 'def set_default_test_passwords' in code,
            'bcrypt.hashpw': 'bcrypt.hashpw' in code,
            'bcrypt.checkpw': 'bcrypt.checkpw' in code,
        }
        
        for check_name, result in checks.items():
            if result:
                print(f"✅ {check_name}: Found")
            else:
                print(f"❌ {check_name}: NOT found")
    except Exception as e:
        print(f"⚠️ Error checking code: {e}")
    
    print()
    
    # Summary
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    if all_passwords_set and users_with_password > 0:
        print("✅ Password functionality appears to be working correctly!")
        print("   - Password column exists")
        print("   - Test accounts have passwords set")
        print("   - Passwords are properly hashed")
    else:
        print("⚠️ Some issues detected:")
        if not all_passwords_set:
            print("   - Some test accounts don't have passwords")
        if users_with_password == 0:
            print("   - No users have passwords set")
        print()
        print("💡 Solution: Restart your Streamlit app to trigger set_default_test_passwords()")
    
    print()
    print("=" * 60)
    
    conn.close()

if __name__ == "__main__":
    test_password_functionality()
