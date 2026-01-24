# Vastra Login Troubleshooting Guide

## Issue: "User not found or no role assigned"

### Quick Fix

1. **Make sure MySQL is running:**
   ```bash
   # macOS
   brew services start mysql
   # or
   mysql.server start
   
   # Linux
   sudo systemctl start mysql
   # or
   sudo service mysql start
   ```

2. **Run the Streamlit app** - It will auto-initialize the database:
   ```bash
   streamlit run dicia3.py
   ```

3. **If initialization fails**, run the fix script:
   ```bash
   python3 fix_database.py
   ```

### Test Accounts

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

### Common Causes

1. **Database not initialized**
   - Solution: Run the Streamlit app once to trigger initialization

2. **MySQL not running**
   - Solution: Start MySQL service

3. **Wrong password**
   - The app tries both empty password and "123456"
   - Update `get_connection()` in dicia3.py if your password is different

4. **Tables exist but no data**
   - Solution: Run `python3 fix_database.py`

5. **User exists but no role assigned**
   - Solution: Run `python3 fix_database.py` to assign roles

### Diagnostic Commands

Check database state:
```bash
python3 check_database.py
```

Fix role assignments:
```bash
python3 fix_database.py
```

### Still Not Working?

1. Check MySQL connection:
   ```bash
   mysql -u root -p
   ```

2. Verify database exists:
   ```sql
   SHOW DATABASES LIKE 'vastra';
   USE vastra;
   SHOW TABLES;
   ```

3. Check users and roles:
   ```sql
   SELECT * FROM users;
   SELECT * FROM roles;
   SELECT * FROM user_roles WHERE is_active = TRUE;
   ```

4. If tables don't exist, the app will create them on first run.
