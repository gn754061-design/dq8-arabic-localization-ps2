@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>&1
if %errorlevel%==0 (
  py -3 "DQ8_PC_PATCH_STUDIO.py"
  goto :end
)
where python >nul 2>&1
if %errorlevel%==0 (
  python "DQ8_PC_PATCH_STUDIO.py"
  goto :end
)
echo.
echo Python غير مثبت أو غير موجود في PATH.
echo نزّل Python 3 من python.org وفعّل خيار Add Python to PATH.
echo.
pause
:end
endlocal
