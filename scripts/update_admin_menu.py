#!/usr/bin/env python3
"""Update Admin menu to include Supply Chain"""

with open('dicia3.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Update Admin menu
if 'Supply Chain' not in content.split('menu = st.sidebar.radio("Menu", ["Dashboard", "Users", "Orders", "Payments", "Sellers", "Analytics", "System", "Audit Logs"])')[0]:
    content = content.replace(
        'menu = st.sidebar.radio("Menu", ["Dashboard", "Users", "Orders", "Payments", "Sellers", "Analytics", "System", "Audit Logs"])',
        'menu = st.sidebar.radio("Menu", ["Dashboard", "Users", "Orders", "Payments", "Sellers", "Analytics", "Supply Chain", "System", "Audit Logs"])'
    )
    print("✅ Updated Admin menu to include Supply Chain")
    
    with open('dicia3.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("✅ Changes saved!")
else:
    print("✅ Menu already includes Supply Chain")
