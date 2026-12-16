@echo off
title Skyfall
cd /d %~dp0
where python >nul 2>nul || (echo Python 3.11+ chahiye: https://www.python.org/downloads/ & pause & exit /b 1)
set PYTHONPATH=%~dp0src
python -m skyfall_win %*
