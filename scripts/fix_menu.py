#!/usr/bin/env python3
"""Fix Admin menu"""

with open('dicia3.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find and update the Admin menu line
for i, line in enumerate(lines):
    if 'menu = st.sidebar.radio("Menu", ["Dashboard", "Users", "Orders", "Payments", "Sellers", "Analytics", "System", "Audit Logs"])' in line:
        lines[i] = '            menu = st.sidebar.radio("Menu", ["Dashboard", "Users", "Orders", "Payments", "Sellers", "Analytics", "Supply Chain", "System", "Audit Logs"])\n'
        print(f"✅ Updated line {i+1}")
        break

with open('dicia3.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)
print("✅ Menu updated successfully!")
