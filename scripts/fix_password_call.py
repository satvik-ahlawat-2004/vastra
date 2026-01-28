#!/usr/bin/env python3
"""Fix password setting by adding function calls"""

with open('dicia3.py', 'r', encoding='utf-8') as f:
    content = f.read()

original = content

# 1. Add call in init_db() after role assignments
if "assign_role_to_user('admin@vastra.com'" in content and "set_default_test_passwords()" not in content.split("assign_role_to_user('admin@vastra.com'")[1].split("# 5. Products")[0]:
    content = content.replace(
        "        assign_role_to_user('admin@vastra.com', 'Admin', 'Super Admin', 'system')\n\n        # 5. Products",
        "        assign_role_to_user('admin@vastra.com', 'Admin', 'Super Admin', 'system')\n\n        # Set default passwords for test accounts\n        set_default_test_passwords()\n\n        # 5. Products"
    )
    print("✅ Added set_default_test_passwords() call in init_db()")

# 2. Also call it in main() after db_init to ensure it runs for existing databases
if "st.session_state[\"db_init\"] = True" in content and "set_default_test_passwords()" not in content.split("st.session_state[\"db_init\"] = True")[1].split("st.session_state[\"cart\"]")[0]:
    content = content.replace(
        "                st.session_state[\"db_init\"] = True\n                st.session_state[\"cart\"] = []",
        "                st.session_state[\"db_init\"] = True\n                st.session_state[\"cart\"] = []\n                # Set default passwords for test accounts\n                set_default_test_passwords()"
    )
    print("✅ Added set_default_test_passwords() call in main()")

if content != original:
    with open('dicia3.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("\n✅ Changes applied successfully!")
else:
    print("⚠️ No changes needed or already applied.")
