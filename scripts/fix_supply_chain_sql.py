#!/usr/bin/env python3
"""Fix SQL query error in supply chain function"""

with open('dicia3.py', 'r', encoding='utf-8') as f:
    content = f.read()

original = content

# Fix: Change s.seller_email to s.email (sellers table has 'email' column, not 'seller_email')
content = content.replace('s.seller_email,', 's.email as seller_email,')
content = content.replace('GROUP BY s.seller_email,', 'GROUP BY s.email,')

if content != original:
    with open('dicia3.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("✅ Fixed SQL query - changed s.seller_email to s.email")
    print("✅ Changes saved successfully!")
else:
    print("⚠️ No changes made - query may already be fixed")
