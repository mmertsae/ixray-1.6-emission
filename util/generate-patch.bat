@echo off
setlocal EnableExtensions
:: IWP has one checked-in loose asset tree. Never diff it against stock games.
if not exist "gamedata\configs\mod_system_ixray.ltx" exit /b 1
if not exist "gamedata\scripts\bind_stalker_ext.script" exit /b 1
if exist "patch" (
    echo Move previous patch directory before staging IWP.
    exit /b 1
)
robocopy "gamedata" "patch" /E /XJ /R:1 /W:1 /LOG:generate-patch.log
if errorlevel 8 exit /b 1
exit /b 0
