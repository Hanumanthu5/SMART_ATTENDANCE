#!/bin/bash
echo "============================================"
echo "  AttendAI — Smart Attendance System"
echo "============================================"

if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

echo "Activating virtual environment..."
source venv/bin/activate

echo "Installing dependencies..."
pip install --upgrade pip wheel setuptools -q
pip install dlib -q
pip install -r requirements.txt -q

echo ""
echo "Starting server at http://localhost:5000"
echo "Press Ctrl+C to stop."
echo ""

python app.py
