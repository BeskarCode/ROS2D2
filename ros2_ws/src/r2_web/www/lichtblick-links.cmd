@echo off
rem ROS2D2, created by NandoMadrid - Astromech Spain (https://www.astromechspain.com)
rem Lets Windows open lichtblick:// links with the Lichtblick app, for this user only: its installer
rem registers foxglove:// instead, and the app ignores those. Run it once. To undo it:
rem   reg delete HKCU\Software\Classes\lichtblick /f
setlocal
set "APP=%LOCALAPPDATA%\Programs\lichtblick\Lichtblick.exe"
if not exist "%APP%" (
  echo Lichtblick is not installed here: %APP%
  pause
  exit /b 1
)
set "KEY=HKCU\Software\Classes\lichtblick"
"%SystemRoot%\System32\reg.exe" add "%KEY%" /ve /d "URL:Lichtblick" /f >nul
"%SystemRoot%\System32\reg.exe" add "%KEY%" /v "URL Protocol" /d "" /f >nul
"%SystemRoot%\System32\reg.exe" add "%KEY%\shell\open\command" /ve /d "\"%APP%\" \"%%1\"" /f >nul
if errorlevel 1 (echo It could not be saved.) else (echo Done: the console's "Open in Lichtblick" button works on this computer.)
pause
