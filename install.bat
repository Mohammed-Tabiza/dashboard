@echo off
echo ============================================
echo  Installation - Dashboard Innovation DSI
echo ============================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERREUR] Python n'est pas installe ou pas dans le PATH.
    echo Installez Python depuis https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/3] Creation de l'environnement virtuel...
python -m venv venv
if errorlevel 1 (
    echo [ERREUR] Impossible de creer l'environnement virtuel.
    pause
    exit /b 1
)

echo [2/3] Installation des dependances...
call venv\Scripts\activate.bat
pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo [ERREUR] Installation des dependances echouee.
    pause
    exit /b 1
)

echo [3/3] Initialisation de la base de donnees...
python app.py --init-db
if errorlevel 1 (
    echo [ERREUR] Initialisation de la base echouee.
    pause
    exit /b 1
)

echo.
echo ============================================
echo  Installation terminee avec succes !
echo  Lancez l'application avec run.bat
echo ============================================
pause
