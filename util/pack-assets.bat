@echo off
setlocal
if "%~1"=="" exit /b 1
if not exist "gamedata\configs\mod_system_ixray.ltx" exit /b 1
if not exist "publish" mkdir "publish"
set "archive=publish\ixray-1.6-r%~1-assets-iwp.zip"
if exist "%archive%" exit /b 1
"%ProgramFiles%\7-Zip\7z.exe" a -tzip "%archive%" "gamedata" "fsgame.ltx" ".xrignore"
exit /b %errorlevel%
