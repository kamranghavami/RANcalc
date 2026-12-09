@echo off
rem Builds both standalone executables into dist\:
rem   dist\RanCalc.exe  (Windows, via build_windows.bat)
rem   dist\RanCalc      (Linux, via WSL using tools/build_linux_portable.sh)
rem Run from a terminal; pass --pause to wait for a key press after the build.
setlocal
pushd "%~dp0"
set "RC="
set "PAUSE_AFTER="
if /i "%~1"=="--pause" set "PAUSE_AFTER=1"

echo ============================================================
echo  [1/2] Building Windows executable (RanCalc.exe)
echo ============================================================
call "%~dp0build_windows.bat"
if errorlevel 1 set "RC=1"
if defined RC goto :done

echo.
echo ============================================================
echo  [2/2] Building Linux executable (RanCalc) via WSL
echo ============================================================
where wsl.exe >nul 2>nul
if errorlevel 1 (
    echo ERROR: wsl.exe not found. Install WSL to build the Linux executable.
    set "RC=1"
)
if defined RC goto :done

wsl.exe -- bash tools/build_linux_portable.sh
if errorlevel 1 (
    echo ERROR: Linux build failed.
    set "RC=1"
)

:done
echo.
if defined RC (
    echo *** BUILD FAILED ***
) else (
    echo *** BUILD SUCCEEDED ***
    dir /-C dist\RanCalc.exe dist\RanCalc | findstr /i "RanCalc"
)

popd
if defined PAUSE_AFTER pause
if defined RC exit /b 1
exit /b 0
