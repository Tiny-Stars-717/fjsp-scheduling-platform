@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0"

set KMP_DUPLICATE_LIB_OK=TRUE
set OMP_NUM_THREADS=8
set MKL_NUM_THREADS=8
set OPENBLAS_NUM_THREADS=8
set CUDA_VISIBLE_DEVICES=

set "PY_EXE="

if defined CONDA_PREFIX (
    if exist "%CONDA_PREFIX%\python.exe" set "PY_EXE=%CONDA_PREFIX%\python.exe"
)
if not defined PY_EXE if defined VIRTUAL_ENV (
    if exist "%VIRTUAL_ENV%\Scripts\python.exe" set "PY_EXE=%VIRTUAL_ENV%\Scripts\python.exe"
)

if not defined PY_EXE if exist "%USERPROFILE%\.conda\environments.txt" (
    for /f "usebackq delims=" %%E in ("%USERPROFILE%\.conda\environments.txt") do (
        if not defined PY_EXE (
            if /I "%%~nxE"=="fjsp" (
                if exist "%%E\python.exe" set "PY_EXE=%%E\python.exe"
            )
        )
    )
)

if not defined PY_EXE (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        if not defined PY_EXE (
            echo %%P | findstr /I "WindowsApps" >nul
            if errorlevel 1 set "PY_EXE=%%P"
        )
    )
)

if not defined PY_EXE (
    echo [Error] Python environment not found. Please activate your conda/venv environment first:
    echo   conda activate fjsp
    echo   python api.py
    pause
    exit /b 1
)

echo [FJSP] Starting server with: %PY_EXE%
start "FJSP-Server" /min "%PY_EXE%" api.py
timeout /t 4 /nobreak >nul
start "" http://localhost:8000
