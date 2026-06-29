#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Mini Shazam Offline ==="
echo ""

# Check Python version
PYTHON=$(command -v python3 || command -v python)
if [ -z "$PYTHON" ]; then
    echo "ERROR: Python not found. Install Python 3.12+"
    exit 1
fi

PY_VER=$($PYTHON -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
echo "Python version: $PY_VER"

if [ "$(echo "$PY_VER" | cut -d. -f1)" -lt 3 ] || { [ "$(echo "$PY_VER" | cut -d. -f1)" -eq 3 ] && [ "$(echo "$PY_VER" | cut -d. -f2)" -lt 12 ]; }; then
    echo "ERROR: Python 3.12+ required, found $PY_VER"
    exit 1
fi

# Create venv if needed
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    $PYTHON -m venv venv
fi

source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install --quiet --upgrade pip setuptools wheel

# Check if kivy is installable (needs prebuilt wheel)
KIVY_OK=$(
    python3 -c "
import pip._internal.utils.compatibility_tags as t
tags = list(t.get_supported())
for tag in tags:
    if 'cp313' in str(tag) or 'cp312' in str(tag) or 'cp311' in str(tag):
        print('wheel_supported')
        break
" 2>/dev/null || echo ""
)

pip install --quiet scipy numpy soundfile sounddevice audioread 2>/dev/null

# Check if kivy is available — prefer web UI as fallback
if python3 -c "import kivy" 2>/dev/null; then
    echo "Kivy OK — starting GUI"
    echo "Starting Mini Shazam Offline..."
    python3 main.py
    exit $?
fi

# Check if Flask is available for web UI
if python3 -c "import flask" 2>/dev/null; then
    echo "Starting Mini Shazam Offline (web UI)..."
    echo "Open http://127.0.0.1:8080 in your browser"
    echo ""
    python3 server.py
    exit $?
fi

# Fallback: CLI test mode
echo "Starting in CLI test mode..."
echo ""
python3 test_cli.py
