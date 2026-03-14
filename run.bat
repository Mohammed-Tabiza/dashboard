@echo off
echo ============================================
echo  Dashboard Innovation DSI - Demarrage...
echo ============================================
call venv\Scripts\activate.bat
start "" http://localhost:5000
python app.py
