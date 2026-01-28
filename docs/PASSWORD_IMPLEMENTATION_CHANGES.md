# Password Implementation Changes for Customers

This document outlines all the code changes needed to add password functionality for customers.

## Changes Made:

1. ✅ Updated requirements.txt - Added bcrypt>=4.0.0
2. ⏳ Add bcrypt import to dicia3.py
3. ⏳ Update users table to include password column
4. ⏳ Add ALTER TABLE for existing databases
5. ⏳ Update register_customer function
6. ⏳ Update check_login function
7. ⏳ Add password change function
8. ⏳ Update login form
9. ⏳ Update registration form
10. ⏳ Add password change UI to customer profile

## Implementation Status:
All changes need to be applied to dicia3.py
