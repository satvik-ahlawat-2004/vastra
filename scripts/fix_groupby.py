#!/usr/bin/env python3
"""Fix GROUP BY clause"""

with open('dicia3.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix GROUP BY - remove alias from GROUP BY clause
content = content.replace('GROUP BY s.email as seller_email,', 'GROUP BY s.email,')

with open('dicia3.py', 'w', encoding='utf-8') as f:
    f.write(content)
print("✅ Fixed GROUP BY clause")
