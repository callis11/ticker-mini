@echo off
rem ScoreBoxTicker (Raspberry Pi version) on a Windows computer, with real scores.  Double-click to start; close the window to stop.
cd /d "%~dp0\.."
where py >nul 2>nul || (echo Python is not installed. Get it from https://www.python.org/downloads/ and run this again. & pause & exit /b)
echo Getting what it needs (first time only)...
py -m pip install --quiet pillow tzdata RGBMatrixEmulator || (echo That did not work. Send Claude a picture of this window. & pause & exit /b)
set SBT_DATA=%LOCALAPPDATA%\ScoreBoxTicker-demo
echo.
echo The ticker's screen:  http://localhost:8888
echo The phone page:       http://localhost:8080
start "" cmd /c "timeout /t 12 >nul & start http://localhost:8888 & start http://localhost:8080"
py pi\ticker_pi.py --emulator --demo --no-wifi --port 8080
pause
