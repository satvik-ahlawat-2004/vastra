# 🚀 Vastra E-Commerce Platform - Deployment Guide

This guide will help you deploy the Vastra e-commerce platform to various cloud platforms.

## 📋 Prerequisites

1. **Python 3.8+** installed
2. **MySQL Database** (local or cloud-hosted)
3. **Git** installed
4. **Account** on your chosen deployment platform

---

## 🌐 Deployment Options

### Option 1: Streamlit Cloud (Recommended - Easiest)

Streamlit Cloud is the easiest way to deploy Streamlit apps.

#### Steps:

1. **Prepare Your Repository**
   ```bash
   # Initialize git if not already done
   git init
   git add .
   git commit -m "Initial commit - Vastra e-commerce platform"
   
   # Push to GitHub
   git remote add origin https://github.com/yourusername/vastra-ecommerce.git
   git push -u origin main
   ```

2. **Set Up Database (Cloud MySQL)**
   - Use a cloud MySQL service like:
     - **PlanetScale** (Free tier available): https://planetscale.com
     - **AWS RDS** (Free tier available): https://aws.amazon.com/rds
     - **Railway** (Free tier): https://railway.app
     - **Aiven** (Free trial): https://aiven.io
   
   Example with PlanetScale:
   - Sign up at https://planetscale.com
   - Create a new database
   - Get your connection string
  - Import `sql/vastra_database.sql` using MySQL client or PlanetScale dashboard

3. **Deploy to Streamlit Cloud**
   - Go to https://share.streamlit.io
   - Sign in with GitHub
   - Click "New app"
   - Select your repository
   - Set main file path: `dicia3.py`
   - Click "Deploy"

4. **Configure Environment Variables**
   - In Streamlit Cloud dashboard, go to "Settings" → "Secrets"
   - Add the following:
   ```toml
   DB_HOST=your-database-host
   DB_USER=your-database-user
   DB_PASSWORD=your-database-password
   DB_NAME=vastra
   DB_PORT=3306
   ```

5. **Deploy!**
   - Click "Save" and your app will redeploy automatically
   - Your app will be live at: `https://your-app-name.streamlit.app`

---

### Option 2: Railway

Railway provides easy deployment with built-in database support.

#### Steps:

1. **Install Railway CLI**
   ```bash
   npm i -g @railway/cli
   railway login
   ```

2. **Create Railway Project**
   ```bash
   railway init
   railway add mysql
   ```

3. **Set Environment Variables**
   ```bash
   railway variables set DB_HOST=${{MySQL.MYSQLHOST}}
   railway variables set DB_USER=${{MySQL.MYSQLUSER}}
   railway variables set DB_PASSWORD=${{MySQL.MYSQLPASSWORD}}
   railway variables set DB_NAME=${{MySQL.MYSQLDATABASE}}
   railway variables set DB_PORT=${{MySQL.MYSQLPORT}}
   ```

4. **Deploy**
   ```bash
   railway up
   ```

5. **Import Database**
   - Get MySQL connection details from Railway dashboard
   - Import `sql/vastra_database.sql`:
   ```bash
   mysql -h $MYSQLHOST -u $MYSQLUSER -p$MYSQLPASSWORD $MYSQLDATABASE < sql/vastra_database.sql
   ```

---

### Option 3: Render

Render offers free tier hosting with easy setup.

#### Steps:

1. **Create `render.yaml`** (already created below)
2. **Sign up at** https://render.com
3. **Create New Web Service**
   - Connect your GitHub repository
   - Select "Web Service"
   - Build command: `pip install -r requirements.txt`
   - Start command: `streamlit run dicia3.py --server.port=$PORT --server.address=0.0.0.0`
   - Add environment variables (DB_HOST, DB_USER, DB_PASSWORD, DB_NAME, DB_PORT)

4. **Create MySQL Database**
   - In Render dashboard, create a new MySQL database
   - Note the connection details
   - Import `sql/vastra_database.sql`

5. **Deploy!**

---

### Option 4: Heroku

#### Steps:

1. **Install Heroku CLI**
   ```bash
   # macOS
   brew tap heroku/brew && brew install heroku
   
   # Or download from https://devcenter.heroku.com/articles/heroku-cli
   ```

2. **Create `Procfile`**
   ```procfile
   web: streamlit run dicia3.py --server.port=$PORT --server.address=0.0.0.0
   ```

3. **Create `setup.sh`**
   ```bash
   mkdir -p ~/.streamlit/
   echo "[server]
   headless = true
   port = $PORT
   enableCORS = false
   " > ~/.streamlit/config.toml
   ```

4. **Deploy**
   ```bash
   heroku login
   heroku create your-app-name
   heroku addons:create cleardb:ignite  # Free MySQL database
   heroku config:set DB_HOST=your-host
   heroku config:set DB_USER=your-user
   heroku config:set DB_PASSWORD=your-password
   heroku config:set DB_NAME=your-database
   git push heroku main
   ```

---

## 🗄️ Database Setup (Cloud MySQL)

### Using PlanetScale (Recommended for Free Tier)

1. **Sign up**: https://planetscale.com
2. **Create database**: Click "Create database"
3. **Get connection string**: Copy from dashboard
4. **Import schema**: Use PlanetScale CLI or MySQL client
   ```bash
   pscale connect your-database-name --execute "source sql/vastra_database.sql"
   ```

### Using AWS RDS

1. **Create RDS instance** in AWS Console
2. **Configure security groups** to allow connections
3. **Get endpoint** from RDS dashboard
4. **Import schema**:
   ```bash
   mysql -h your-endpoint.rds.amazonaws.com -u admin -p vastra < sql/vastra_database.sql
   ```

---

## 🔧 Environment Variables

Create a `.env` file (or set in your deployment platform):

```env
DB_HOST=your-database-host
DB_USER=your-database-user
DB_PASSWORD=your-database-password
DB_NAME=vastra
DB_PORT=3306
```

**Important**: Never commit `.env` to git! It's already in `.gitignore`.

---

## ✅ Post-Deployment Checklist

- [ ] Database connection working
- [ ] All tables created (check with SQL queries)
- [ ] RBAC roles and permissions seeded
- [ ] Test accounts working
- [ ] Product images loading correctly
- [ ] Payment functionality working
- [ ] All user roles accessible

---

## 🐛 Troubleshooting

### Database Connection Issues

1. **Check environment variables** are set correctly
2. **Verify database host** is accessible from deployment platform
3. **Check firewall rules** allow connections
4. **Test connection** using MySQL client

### Import Database Issues

1. **Use MySQL client** to import `sql/vastra_database.sql`
2. **Check character encoding** (should be utf8mb4)
3. **Verify all tables** are created

### App Not Starting

1. **Check logs** in deployment platform dashboard
2. **Verify requirements.txt** has all dependencies
3. **Check Python version** (3.8+ required)

---

## 📞 Support

If you encounter issues:
1. Check the logs in your deployment platform
2. Verify database connection settings
3. Ensure all environment variables are set
4. Check `TROUBLESHOOTING.md` for common issues

---

## 🎉 Success!

Once deployed, your Vastra e-commerce platform will be live and accessible to users worldwide!

**Next Steps:**
- Share your app URL with users
- Monitor usage and performance
- Set up custom domain (if needed)
- Configure SSL/HTTPS (usually automatic)
