@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>&1
if %errorlevel%==0 (py -3 "DQ8_PC_PATCH_STUDIO.py" --self-test) else (python "DQ8_PC_PATCH_STUDIO.py" --self-test)
pause
endlocal
