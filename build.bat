@echo off
title Remote Deck - Builder
color 0A
echo.
echo  ========================================
echo   Remote Deck - Building .exe
echo  ========================================
echo.

:: Install required packages
echo [1/3] Installing dependencies...
pip install flask pywin32 psutil pillow pystray pyinstaller --quiet
echo       Done.
echo.

:: Build the exe using "python -m PyInstaller" instead of just "pyinstaller"
:: This works even if PyInstaller is not in your system PATH
echo [2/3] Building RemoteDeck.exe ...
python -m PyInstaller ^
  --noconfirm ^
  --onefile ^
  --windowed ^
  --name "RemoteDeck" ^
  --add-data "templates;templates" ^
  --add-data "static;static" ^
  --hidden-import "win32timezone" ^
  --hidden-import "pystray._win32" ^
  --collect-all "pystray" ^
  app.py

echo.
echo [3/3] Copying config.json next to the .exe...
copy /Y config.json dist\config.json >nul

echo.
echo  ========================================
echo   Build complete!
echo   Your app is at:  dist\RemoteDeck.exe
echo.
echo   Just double-click RemoteDeck.exe to run.
echo   Look for the tray icon in the bottom-right.
echo  ========================================
echo.
pause
