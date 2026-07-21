@echo off
TITLE Ray Cluster Worker Node

echo ==================================================
echo      JOINING RAY CLUSTER AS WORKER
echo ==================================================
echo.

:: Check for WSL
wsl --status >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo [ERROR] WSL is not installed or running. Please install WSL2.
    pause
    exit /b
)

:ASK_IP
set /p HEAD_IP="Enter Master Node IP Address (e.g., 192.168.1.50): "
if "%HEAD_IP%"=="" goto ASK_IP

echo.
echo Connecting to %HEAD_IP%...
echo.

:: Ray start command:
:: --address: points to the head node
:: --block: keeps the process running
start "Ray Worker" wsl bash -c "ray stop; ray start --address=%HEAD_IP%:6379 --block"

echo.
echo Worker started! Check the Master Dashboard to see if this node appears.
echo.
pause
