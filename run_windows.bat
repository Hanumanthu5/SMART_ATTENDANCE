@echo off
echo ============================================
echo   AttendAI — Smart Attendance System
echo ============================================
echo.

if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
)

echo Activating virtual environment...
call venv\Scripts\activate

echo Installing dependencies...
pip install --upgrade pip wheel setuptools --quiet
pip install dlib --quiet
pip install -r requirements.txt --quiet

echo.
echo Starting server at http://localhost:5000
echo Press Ctrl+C to stop.
echo.

python app.py
pause
