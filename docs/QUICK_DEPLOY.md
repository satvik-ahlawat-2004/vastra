# ⚡ Quick Deployment Guide

## Fastest Way: Streamlit Cloud (5 minutes)

### Step 1: Push to GitHub
```bash
git init
git add .
git commit -m "Vastra e-commerce platform"
git remote add origin https://github.com/YOUR_USERNAME/vastra-ecommerce.git
git push -u origin main
```

### Step 2: Set Up Free MySQL Database

**Option A: PlanetScale (Recommended)**
1. Go to https://planetscale.com
2. Sign up (free)
3. Create database: "vastra"
4. Get connection string from dashboard
5. Import database:
   ```bash
   # Install PlanetScale CLI
   brew install planetscale/tap/pscale
   pscale connect vastra --execute "source sql/vastra_database.sql"
   ```

**Option B: Railway MySQL**
1. Go to https://railway.app
2. Create new project
3. Add MySQL service
4. Get connection details from dashboard

### Step 3: Deploy to Streamlit Cloud

1. Go to https://share.streamlit.io
2. Sign in with GitHub
3. Click "New app"
4. Select your repository
5. Main file: `dicia3.py`
6. Click "Advanced settings"
7. Add secrets (Settings → Secrets):
   ```toml
   DB_HOST=your-database-host
   DB_USER=your-database-user
   DB_PASSWORD=your-database-password
   DB_NAME=vastra
   DB_PORT=3306
   ```
8. Click "Deploy"

### Step 4: Import Database

Connect to your MySQL database and run:
```sql
source sql/vastra_database.sql;
```

Or use MySQL client:
```bash
mysql -h YOUR_HOST -u YOUR_USER -p vastra < sql/vastra_database.sql
```

### ✅ Done!

Your app is live at: `https://your-app-name.streamlit.app`

---

## Alternative: Railway (All-in-One)

1. Install Railway CLI:
   ```bash
   npm i -g @railway/cli
   ```

2. Login:
   ```bash
   railway login
   ```

3. Initialize:
   ```bash
   railway init
   railway add mysql
   ```

4. Set variables:
   ```bash
   railway variables set DB_HOST=${{MySQL.MYSQLHOST}}
   railway variables set DB_USER=${{MySQL.MYSQLUSER}}
   railway variables set DB_PASSWORD=${{MySQL.MYSQLPASSWORD}}
   railway variables set DB_NAME=${{MySQL.MYSQLDATABASE}}
   railway variables set DB_PORT=${{MySQL.MYSQLPORT}}
   ```

5. Deploy:
   ```bash
   railway up
   ```

6. Import database (get connection from Railway dashboard):
   ```bash
   mysql -h $MYSQLHOST -u $MYSQLUSER -p$MYSQLPASSWORD $MYSQLDATABASE < sql/vastra_database.sql
   ```

---

## Test Your Deployment

1. Visit your app URL
2. Try logging in with test accounts:
   - Customer: `satvik@example.com`
   - Seller: `urban@fashion.com`
   - Admin: `admin@vastra.com`

3. Verify:
   - ✅ Products display correctly
   - ✅ Images load properly
   - ✅ Cart functionality works
   - ✅ Payment processing works
   - ✅ All roles accessible

---

## Need Help?

Check `DEPLOYMENT.md` for detailed instructions or `TROUBLESHOOTING.md` for common issues.
