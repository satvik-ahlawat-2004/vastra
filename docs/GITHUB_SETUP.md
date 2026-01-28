# 🔗 GitHub Repository Setup Guide

## Quick Setup (Automated)

Run the setup script:

```bash
./setup_github.sh
```

This script will:
1. ✅ Initialize git repository
2. ✅ Configure git user (if needed)
3. ✅ Add all files (respecting .gitignore)
4. ✅ Create initial commit
5. ✅ Set up GitHub remote
6. ✅ Push to GitHub

---

## Manual Setup (Step-by-Step)

If you prefer to do it manually or the script doesn't work:

### Step 1: Initialize Git Repository

```bash
git init
```

### Step 2: Configure Git (if not already done)

```bash
git config user.name "Your Name"
git config user.email "your.email@example.com"
```

### Step 3: Add All Files

```bash
git add .
```

This will add all files except those in `.gitignore`:
- ✅ Source code files
- ✅ Configuration files
- ✅ Documentation
- ❌ `.env` files (sensitive)
- ❌ `__pycache__/` (temporary)
- ❌ `.DS_Store` (OS files)

### Step 4: Create Initial Commit

```bash
git commit -m "Initial commit: Vastra e-commerce platform with RBAC, payments, and deployment configs"
```

### Step 5: Create GitHub Repository

1. Go to https://github.com/new
2. Repository name: `vastra-ecommerce` (or your preferred name)
3. Description: "Vastra E-Commerce Platform with RBAC, Payment System, and Multi-Role Support"
4. **Don't** initialize with README, .gitignore, or license (we already have these)
5. Click "Create repository"

### Step 6: Connect to GitHub

```bash
# Add remote (replace with your repository URL)
git remote add origin https://github.com/YOUR_USERNAME/vastra-ecommerce.git

# Or if using SSH:
git remote add origin git@github.com:YOUR_USERNAME/vastra-ecommerce.git
```

### Step 7: Push to GitHub

```bash
# Create and switch to main branch
git branch -M main

# Push to GitHub
git push -u origin main
```

If you're prompted for authentication:
- **Personal Access Token**: Use a GitHub Personal Access Token (not password)
- Create one at: https://github.com/settings/tokens
- Select scopes: `repo` (full control of private repositories)

---

## Verify Setup

After pushing, verify everything is on GitHub:

```bash
# Check remote
git remote -v

# Check status
git status

# View commits
git log --oneline
```

---

## Next Steps: Deploy to Streamlit Cloud

Once your code is on GitHub:

1. **Go to Streamlit Cloud**: https://share.streamlit.io
2. **Sign in** with your GitHub account
3. **Click "New app"**
4. **Select your repository**: `vastra-ecommerce`
5. **Main file path**: `dicia3.py`
6. **Click "Deploy"**

### Configure Environment Variables

In Streamlit Cloud → Settings → Secrets, add:

```toml
DB_HOST=your-database-host
DB_USER=your-database-user
DB_PASSWORD=your-database-password
DB_NAME=vastra
DB_PORT=3306
```

---

## Troubleshooting

### "Permission denied" error
- Make sure you're authenticated with GitHub
- Use Personal Access Token instead of password
- Check repository permissions

### "Repository not found" error
- Verify the repository exists on GitHub
- Check the repository URL is correct
- Ensure you have access to the repository

### "Failed to push" error
- Check your internet connection
- Verify GitHub credentials
- Try: `git push -u origin main --force` (⚠️ only if you're sure)

### Files not showing on GitHub
- Check `.gitignore` isn't excluding important files
- Verify files were added: `git status`
- Make sure you committed: `git log`

---

## Repository Structure

Your GitHub repository should have:

```
vastra-ecommerce/
├── dicia3.py                  # Main application
├── requirements.txt           # Python dependencies
├── streamlit.toml             # Streamlit config
├── Procfile                   # Heroku config
├── render.yaml                # Render config
├── setup.sh                   # Setup script
├── setup_github.sh            # GitHub setup script
├── .gitignore                 # Git ignore rules
├── .env.example               # Environment variables template
├── README.md                  # Project overview
├── sql/
│   └── vastra_database.sql     # Database schema
├── assets/
│   ├── vastra.logo copy.png
│   └── Vastra_cia_3.zip
├── docs/
│   ├── DEPLOYMENT.md
│   ├── QUICK_DEPLOY.md
│   ├── GITHUB_SETUP.md
│   ├── RBAC_DESIGN.md
│   ├── TROUBLESHOOTING.md
│   └── ... (other documentation files)
└── scripts/
    └── ... (utility scripts)
```

---

## ✅ Success Checklist

- [ ] Git repository initialized
- [ ] All files committed
- [ ] GitHub repository created
- [ ] Remote added and verified
- [ ] Code pushed to GitHub
- [ ] Repository is public/accessible
- [ ] Ready for Streamlit Cloud deployment

---

## 🎉 You're Done!

Your code is now on GitHub and ready for deployment!

**Next**: Follow `QUICK_DEPLOY.md` to deploy to Streamlit Cloud.
