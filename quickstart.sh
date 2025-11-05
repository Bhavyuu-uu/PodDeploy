#!/bin/bash
# PodDeploy Quick Start Script

set -e

echo "🚀 PodDeploy Quick Start"
echo "======================="
echo ""

# Check Python version
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is required but not installed"
    exit 1
fi

PYTHON_VERSION=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
echo "✓ Found Python $PYTHON_VERSION"

# Check Podman
if ! command -v podman &> /dev/null; then
    echo "⚠️  Podman not found. Please install Podman first:"
    echo "   macOS:   brew install podman"
    echo "   Linux:   sudo apt install podman"
    echo "   Windows: Install Podman Desktop"
    exit 1
fi

echo "✓ Found Podman $(podman --version)"

# Create virtual environment
# if [ ! -d "venv" ]; then
#     echo ""
#     echo "📦 Creating virtual environment..."
#     python3 -m venv venv
# fi

# Activate virtual environment
# echo "📦 Activating virtual environment..."
# source venv/bin/activate

# Install dependencies
echo "📦 Installing dependencies..."
pip install --upgrade pip > /dev/null 2>&1
pip install -e . > /dev/null 2>&1

# Create .env if it doesn't exist
if [ ! -f ".env" ]; then
    echo ""
    echo "⚙️  Creating configuration file..."
    cp .env.example .env
    
    # Generate secrets
    SECRET_KEY=$(openssl rand -hex 32)
    API_KEY=$(openssl rand -hex 32)
    WEBHOOK_SECRET=$(openssl rand -hex 32)
    
    # Update .env with generated secrets
    if [[ "$OSTYPE" == "darwin"* ]]; then
        sed -i '' "s/your-secret-key-change-this-in-production/$SECRET_KEY/" .env
        sed -i '' "s/your-api-key-for-authentication/$API_KEY/" .env
        sed -i '' "s/your-webhook-secret-here/$WEBHOOK_SECRET/" .env
    else
        sed -i "s/your-secret-key-change-this-in-production/$SECRET_KEY/" .env
        sed -i "s/your-api-key-for-authentication/$API_KEY/" .env
        sed -i "s/your-webhook-secret-here/$WEBHOOK_SECRET/" .env
    fi
    
    echo "✓ Generated secure random keys"
fi

# Initialize database
echo ""
echo "💾 Initializing database..."
poddeploy init

echo ""
echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "1. Edit .env to configure your settings"
echo "2. Start the server:  poddeploy server"
echo "3. Access dashboard:  http://localhost:8080"
echo "4. View API docs:     http://localhost:8080/docs"
echo ""
echo "For production deployment, see docs/DEPLOYMENT.md"
echo ""
echo "Your API Key: $API_KEY"
echo "Save this key - you'll need it for API requests!"
echo ""
