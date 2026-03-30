#!/bin/bash

echo "========================================"
echo "Paper Extraction MCP - Quick Setup"
echo "========================================"
echo ""

# Check Python
echo "[1/4] Checking Python environment..."
if ! command -v python3 &> /dev/null; then
    echo "❌ Python not found. Please install Python 3.8+"
    echo "Download: https://www.python.org/downloads/"
    exit 1
fi
echo "✓ Python installed"

# Install dependencies
echo ""
echo "[2/4] Installing Python dependencies..."
pip3 install -r requirements.txt
if [ $? -ne 0 ]; then
    echo "❌ Failed to install dependencies"
    exit 1
fi
echo "✓ Dependencies installed"

# Create config file
echo ""
echo "[3/4] Creating configuration file..."
if [ ! -f config.json ]; then
    cp config.json.template config.json
    echo "✓ Created config.json"
    echo "⚠ Please edit config.json and set your API key"
else
    echo "✓ config.json already exists"
fi

# Create directories
echo ""
echo "[4/4] Creating necessary directories..."
mkdir -p papers
mkdir -p outputs/json
mkdir -p outputs/excel
echo "✓ Directories created"

echo ""
echo "========================================"
echo "✅ Setup Complete!"
echo "========================================"
echo ""
echo "📝 Next steps:"
echo "1. Edit config.json and set your OpenAI API key"
echo "2. Put PDF files in the papers directory"
echo "3. Configure Claude Desktop (see CLAUDE_SETUP.md)"
echo "4. Restart Claude Desktop"
echo ""
echo ""
echo "💡 Test server: python3 server.py"
echo ""
