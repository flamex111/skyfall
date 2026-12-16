@echo off
title Skyfall build
cd /d %~dp0..
python -m pip install --upgrade pyinstaller pillow || exit /b 1
python tools\make_assets.py || exit /b 1
python -m PyInstaller --noconfirm --onefile --windowed --name Skyfall ^
  --icon assets\skyfall.ico --paths src ^
  --add-data "assets;assets" src\skyfall_win\__main__.py || exit /b 1
echo.
echo Ban gaya: dist\Skyfall.exe
where iscc >nul 2>nul && iscc build\installer.iss && echo Installer: dist\Skyfall-Setup.exe
pause
