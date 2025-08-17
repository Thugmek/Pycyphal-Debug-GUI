#!/bin/bash

# Script to run Cyphal View with appropriate display settings

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate virtual environment
source .venv/bin/activate

# Install dependencies if needed
if ! python -c "import PyQt6" 2>/dev/null; then
    echo "Installing Python dependencies..."
    pip install -r requirements.txt
fi

# Check for xcb-cursor library
if ! ldconfig -p | grep -q libxcb-cursor.so.0; then
    echo "Warning: libxcb-cursor0 is not installed."
    echo "To install it, run: sudo apt-get install libxcb-cursor0"
    echo ""
    echo "Attempting to run with alternative display backend..."
    
    # Try different display backends
    for backend in wayland offscreen vnc; do
        echo "Trying $backend backend..."
        export QT_QPA_PLATFORM=$backend
        python cyphal_view.py 2>/dev/null && exit 0
    done
    
    echo "Failed to start with alternative backends."
    echo "Please install the required library: sudo apt-get install libxcb-cursor0"
    exit 1
else
    # Run normally
    python cyphal_view.py
fi