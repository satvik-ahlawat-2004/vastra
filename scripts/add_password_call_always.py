#!/usr/bin/env python3
"""Add password setting call that runs every app start"""

with open('dicia3.py', 'r', encoding='utf-8') as f:
    content = f.read()

original = content

# Add call after db_init block to ensure it runs every time
if "st.stop()" in content:
    # Add after the db_init block, before Custom CSS
    if "# Set default passwords for test accounts (runs every app start)" not in content:
        content = content.replace(
            "                st.stop()\n\n    # Custom CSS",
            "                st.stop()\n\n    # Set default passwords for test accounts (runs every app start)\n    set_default_test_passwords()\n\n    # Custom CSS"
        )
        print("✅ Added set_default_test_passwords() call that runs every app start")

if content != original:
    with open('dicia3.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("✅ Changes applied successfully!")
else:
    print("⚠️ No changes needed or already applied.")
