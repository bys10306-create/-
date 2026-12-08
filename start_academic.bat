@echo off
chcp 65001 >nul 2>&1
title Academic Papers Platform
echo =============================================
echo   Academic Papers Platform (Starting...)
echo   Keep this window open while running.
echo =============================================
echo.

set "ROOT=%~dp0"
set "BACKEND=%ROOT%academic_backend"
set "FRONTEND=%ROOT%academic_frontend"
set "PORT=8000"
set "URL=http://localhost:8000"

where python >nul 2>nul
if errorlevel 1 goto :no_python

echo [1/3] Checking backend dependencies...
python -c "import fastapi, uvicorn, sqlalchemy, pydantic, pydantic_settings" >nul 2>nul
if errorlevel 1 goto :install_deps
goto :deps_done

:install_deps
echo   Installing dependencies (first run)... may take a few minutes
cd /d "%BACKEND%"
python -m pip install -r requirements.txt --quiet
if errorlevel 1 goto :pip_fail

:deps_done
rem Always rebuild so the server never starts with a stale dist folder.
goto :build_frontend

:build_frontend
echo [2/3] Building frontend from current source...
where node >nul 2>nul
if errorlevel 1 goto :no_node
cd /d "%FRONTEND%"
call npm install --silent
if errorlevel 1 goto :build_fail
call npm run build
if errorlevel 1 goto :build_fail
if not exist "%FRONTEND%\dist\index.html" goto :build_fail

:build_done
echo [3/3] Starting server at %URL% ...

rem Start the server in the background of this same window
cd /d "%BACKEND%"
start "" /b python -m uvicorn app.main:app --host 127.0.0.1 --port %PORT%

rem Return to a sane directory for the rest of the script
cd /d "%ROOT%"

rem Wait until the server is reachable (up to ~40s), then open the browser
set /a tries=0
:wait_loop
set /a tries+=1
if %tries% gtr 40 goto :timeout
ping 127.0.0.1 -n 2 >nul
curl.exe -s -o nul "%URL%/health"
if errorlevel 1 goto :wait_loop

echo   Server is ready. Opening browser...
start "" "%URL%"
echo.
echo   The platform is now open in your browser.
echo   When done, close this window to stop the server.
echo.
pause
exit /b 0

:timeout
echo [ERROR] Server did not respond within 40s. Port %PORT% may be in use.
pause
exit /b 1

:no_python
echo [ERROR] Python not found. Install from python.org and retry.
pause
exit /b 1

:no_node
echo [ERROR] Node not installed. A frontend build is required on every start.
pause
exit /b 1

:build_fail
echo [ERROR] Frontend build failed. See errors above.
pause
exit /b 1

:pip_fail
echo [ERROR] Failed to install Python dependencies.
pause
exit /b 1
