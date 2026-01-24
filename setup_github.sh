#!/bin/bash

# Vastra E-Commerce - GitHub Setup and Push Script
# This script will initialize git, add all files, commit, and help you push to GitHub

set -e  # Exit on error

echo "🚀 Vastra E-Commerce - GitHub Setup"
echo "===================================="
echo ""

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check if git is installed
if ! command -v git &> /dev/null; then
    echo -e "${RED}❌ Git is not installed. Please install Git first.${NC}"
    echo "Visit: https://git-scm.com/downloads"
    exit 1
fi

# Check if already a git repository
if [ -d ".git" ]; then
    echo -e "${YELLOW}⚠️  Git repository already exists.${NC}"
    read -p "Do you want to reinitialize? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "Reinitializing git repository..."
        rm -rf .git
    else
        echo "Using existing repository..."
    fi
fi

# Initialize git repository
if [ ! -d ".git" ]; then
    echo -e "${GREEN}📦 Initializing git repository...${NC}"
    git init
    echo "✅ Git repository initialized"
fi

# Configure git (if not already configured)
if [ -z "$(git config user.name)" ]; then
    echo ""
    echo -e "${YELLOW}Git user configuration not found.${NC}"
    read -p "Enter your Git username: " git_username
    read -p "Enter your Git email: " git_email
    git config user.name "$git_username"
    git config user.email "$git_email"
    echo "✅ Git user configured"
fi

# Add all files
echo ""
echo -e "${GREEN}📝 Adding files to git...${NC}"
git add .

# Show what will be committed
echo ""
echo -e "${GREEN}📋 Files to be committed:${NC}"
git status --short

# Commit
echo ""
read -p "Enter commit message (or press Enter for default): " commit_msg
if [ -z "$commit_msg" ]; then
    commit_msg="Initial commit: Vastra e-commerce platform with RBAC, payments, and deployment configs"
fi

echo ""
echo -e "${GREEN}💾 Committing changes...${NC}"
git commit -m "$commit_msg"
echo "✅ Changes committed"

# Check for existing remote
if git remote | grep -q "origin"; then
    echo ""
    echo -e "${YELLOW}⚠️  Remote 'origin' already exists.${NC}"
    git remote -v
    read -p "Do you want to update the remote URL? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        read -p "Enter new GitHub repository URL: " repo_url
        git remote set-url origin "$repo_url"
        echo "✅ Remote URL updated"
    fi
else
    echo ""
    echo -e "${GREEN}🔗 Setting up GitHub remote...${NC}"
    echo "You need to create a GitHub repository first if you haven't already."
    echo "Visit: https://github.com/new"
    echo ""
    read -p "Enter your GitHub repository URL (e.g., https://github.com/username/vastra-ecommerce.git): " repo_url
    
    if [ -n "$repo_url" ]; then
        git remote add origin "$repo_url"
        echo "✅ Remote 'origin' added"
    else
        echo -e "${YELLOW}⚠️  No remote URL provided. You can add it later with:${NC}"
        echo "   git remote add origin YOUR_REPO_URL"
    fi
fi

# Push to GitHub
echo ""
read -p "Do you want to push to GitHub now? (Y/n): " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Nn]$ ]]; then
    if git remote | grep -q "origin"; then
        echo ""
        echo -e "${GREEN}🚀 Pushing to GitHub...${NC}"
        
        # Check if main branch exists, otherwise use master
        if git show-ref --verify --quiet refs/heads/main; then
            branch="main"
        elif git show-ref --verify --quiet refs/heads/master; then
            branch="master"
        else
            # Create main branch
            git branch -M main
            branch="main"
        fi
        
        echo "Pushing to origin/$branch..."
        git push -u origin "$branch" || {
            echo ""
            echo -e "${RED}❌ Push failed. This might be because:${NC}"
            echo "   1. The repository doesn't exist on GitHub yet"
            echo "   2. You need to authenticate (GitHub may prompt for credentials)"
            echo "   3. You don't have write access to the repository"
            echo ""
            echo "To create the repository on GitHub:"
            echo "   1. Go to https://github.com/new"
            echo "   2. Create a new repository (don't initialize with README)"
            echo "   3. Run this script again or use: git push -u origin $branch"
            exit 1
        }
        
        echo ""
        echo -e "${GREEN}✅ Successfully pushed to GitHub!${NC}"
        echo ""
        echo "Your repository is now on GitHub and ready for Streamlit Cloud deployment!"
        echo "Next steps:"
        echo "   1. Go to https://share.streamlit.io"
        echo "   2. Connect your GitHub repository"
        echo "   3. Deploy your app"
    else
        echo -e "${YELLOW}⚠️  No remote configured. Add a remote first.${NC}"
    fi
else
    echo ""
    echo -e "${YELLOW}⏭️  Skipping push. You can push later with:${NC}"
    echo "   git push -u origin main"
fi

echo ""
echo -e "${GREEN}✨ Setup complete!${NC}"
