@echo off

:: Set compressor
if "%~1"=="" (
    echo Usage: %~0 compressor
    exit /b 1
)
setlocal EnableExtensions
set "compressor=%~1"
set "report=generate-patch.log"
> "%report%" echo IX-Ray asset diff

git clone https://github.com/ixray-team/ixray-multiplatform-assets ./temp || exit /b 1
move temp/gamedata_cop gamedata_origin || exit /b 1
move temp/gamedata_cs gamedata_cs_origin || exit /b 1
move temp/gamedata_soc gamedata_soc_origin || exit /b 1
move temp/gamedata_coc gamedata_coc_origin || exit /b 1

:: Generate patch
echo %compressor% -diff gamedata gamedata_origin -out patch >> "%report%"
"%compressor%" -diff gamedata gamedata_origin -out patch >> "%report%" 2>&1
if errorlevel 1 (
    type "%report%"
    exit /b 1
)
echo %compressor% -diff gamedata_cs gamedata_cs_origin -out patch_cs >> "%report%"
"%compressor%" -diff gamedata_cs gamedata_cs_origin -out patch_cs >> "%report%" 2>&1
if errorlevel 1 (
    type "%report%"
    exit /b 1
)
echo %compressor% -diff gamedata_soc gamedata_soc_origin -out patch_soc >> "%report%"
"%compressor%" -diff gamedata_soc gamedata_soc_origin -out patch_soc >> "%report%" 2>&1
if errorlevel 1 (
    type "%report%"
    exit /b 1
)
echo %compressor% -diff gamedata_coc gamedata_coc_origin -out patch_coc >> "%report%"
"%compressor%" -diff gamedata_coc gamedata_coc_origin -out patch_coc >> "%report%" 2>&1
if errorlevel 1 (
    type "%report%"
    exit /b 1
)

:: Cleanup
echo Cleaning up...
rd /s /q temp 2>nul
rd /s /q gamedata_origin 2>nul
rd /s /q gamedata_cs_origin 2>nul
rd /s /q gamedata_soc_origin 2>nul
rd /s /q gamedata_coc_origin 2>nul

echo Cache cleared successfully!
exit /b 0
