#!/bin/bash
# MagniPi - Quick Start Script
# Starts the MagniPi server without kiosk mode (for development/testing)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MAGNIPI_DIR="$SCRIPT_DIR"

echo "╔══════════════════════════════════════════╗"
echo "║     Starting MagniPi Server              ║"
echo "╚══════════════════════════════════════════╝"

# Check for virtual environment
if [ -d "$MAGNIPI_DIR/venv" ]; then
    echo "[*] Using virtual environment..."
    source "$MAGNIPI_DIR/venv/bin/activate"
else
    echo "[!] No virtual environment found."
    echo "[*] Creating one now..."
    python3 -m venv "$MAGNIPI_DIR/venv"
    source "$MAGNIPI_DIR/venv/bin/activate"
    pip install -r "$MAGNIPI_DIR/requirements.txt"
fi

echo ""
echo "Starting server on http://0.0.0.0:5000"
echo "Press Ctrl+C to stop"
echo ""

cd "$MAGNIPI_DIR"
python app.py
