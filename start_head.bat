@echo off
TITLE Ray Cluster Master Node

echo ==================================================
echo      STARTING RAY CLUSTER MASTER NODE
echo ==================================================
echo.

:: Check for WSL
wsl --status >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo [ERROR] WSL is not installed or running. Please install WSL2.
    pause
    exit /b
)

echo [1/3] Starting Ray Head Node in WSL...
:: We need to find the host IP to bind to.
:: For simplicity in this script, we bind to 0.0.0.0 which allows all interfaces.
:: Ray start command:
:: --head: acts as master
:: --port=6379: default port
:: --dashboard-host=0.0.0.0: view dashboard from anywhere
:: --disable-usage-stats: privacy
start "Ray Head" wsl bash -c "ray stop; ray start --head --port=6379 --dashboard-host=0.0.0.0 --disable-usage-stats --block"

:: Give it a moment to start
timeout /t 5 /nobreak >nul

echo [2/3] Starting Cluster Orchestrator...
:: Runs the FastAPI app using 'serve run' or python directly if using deployment.bind()
:: We use 'serve run' on the python file target. 
:: Note: This requires 'ray[serve]' and 'fastapi' installed in the WSL environment.
start "Orchestrator" wsl bash -c "serve run cluster_orchestrator:deployment"

echo [3/3] Starting Dashboard...
:: Runs Streamlit
start "Dashboard" wsl bash -c "streamlit run dashboard.py"

echo.
echo ==================================================
echo      CLUSTER IS RUNNING
echo ==================================================
echo.
echo Dashboard URL: http://localhost:8501
echo Ray Dashboard: http://localhost:8265
echo.
echo To stop, close the opened windows.
pause
