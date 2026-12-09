@echo off
rem Builds the standalone Windows executable dist\RanCalc.exe from the local
rem .venv, creating it and installing or repairing dependencies as needed.
rem Run from a terminal; pass --pause to wait for a key press after the build.
setlocal
pushd "%~dp0"
set "RC="
set "PYCMD="
set "PAUSE_AFTER="
set "DEPS_CHECK=import PyInstaller; import PySide6.QtCore; import PySide6.QtGui; import PySide6.QtWidgets; import docx; import PIL"
if /i "%~1"=="--pause" set "PAUSE_AFTER=1"

if exist "dist\RanCalc.exe" (
    2>nul (>>"dist\RanCalc.exe" (call )) || (
        echo ERROR: dist\RanCalc.exe is in use. Close RanCalc, then run this script again.
        set "RC=1"
    )
)
if defined RC goto :done

if not exist ".venv\Scripts\python.exe" (
    echo .venv not found - creating it and installing dependencies...
    py -3 --version >nul 2>nul && set "PYCMD=py -3"
    if not defined PYCMD python --version >nul 2>nul && set "PYCMD=python"
    if not defined PYCMD (
        echo ERROR: Python 3 not found. Install it from https://www.python.org/downloads/
        set "RC=1"
    )
)
if defined RC goto :done

if not exist ".venv\Scripts\python.exe" (
    %PYCMD% -m venv .venv
    if errorlevel 1 (
        echo ERROR: Could not create .venv.
        set "RC=1"
    )
)
if defined RC goto :done

rem Check the modules needed by the app and build, including in an existing venv.
".venv\Scripts\python.exe" -c "%DEPS_CHECK%" >nul 2>nul
if errorlevel 1 (
    echo Build dependencies are missing or incomplete - installing them...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt -r requirements-dev.txt
    if errorlevel 1 (
        echo ERROR: Could not install dependencies.
        set "RC=1"
    )
    if not defined RC (
        ".venv\Scripts\python.exe" -c "%DEPS_CHECK%" >nul 2>nul
        if errorlevel 1 (
            echo ERROR: Required build modules are still unavailable after installation.
            set "RC=1"
        )
    )
)
if defined RC goto :done

".venv\Scripts\python.exe" -m PyInstaller ran_calc.spec --noconfirm
if errorlevel 1 (
    echo ERROR: Windows build failed.
    set "RC=1"
)
if not defined RC if not exist "dist\RanCalc.exe" (
    echo ERROR: PyInstaller finished without producing dist\RanCalc.exe.
    set "RC=1"
)

:done
echo.
if defined RC (
    echo *** WINDOWS BUILD FAILED ***
) else (
    echo *** WINDOWS BUILD SUCCEEDED ***
    dir /-C dist\RanCalc.exe | findstr /i "RanCalc"
)

popd
if defined PAUSE_AFTER pause
if defined RC exit /b 1
exit /b 0
