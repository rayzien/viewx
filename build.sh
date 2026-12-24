#!/usr/bin/env bash
# exit on error
set -o errexit

echo "🚀 Starting Render Build Sequence..."

# Upgrade pip
python -m pip install --upgrade pip

# Install python requirements
pip install -r requirements.txt

# Install Playwright browser and system-level dependencies (requires root privileges which Render build containers have)
echo "📥 Installing Playwright Chromium browser and its system dependencies..."
python -m playwright install chromium --with-deps

echo "✨ Build Process Completed Successfully!"
