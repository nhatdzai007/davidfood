@echo off
rem Double-click: public demo link through a Cloudflare Quick Tunnel. Ctrl+C stops it.
rem Extra arguments are passed on, e.g. demo_public.cmd -Port 8091
cd /d "%~dp0.."
echo Dung demo: nhan Ctrl+C. Neu hien "Terminate batch job (Y/N)?" hay go N roi Enter de cua so khong tu dong dong.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0demo_public.ps1" %*
echo.
pause
