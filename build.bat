@echo off
chcp 65001 >nul
echo ========================================
echo   Packager — 打包为 EXE
echo ========================================
echo.

REM 检查 PyInstaller
python -c "import PyInstaller" 2>nul
if %errorlevel% neq 0 (
    echo [!] 未检测到 PyInstaller，正在安装...
    pip install pyinstaller
)

echo [1/2] 清理旧构建...
if exist "dist" rmdir /s /q "dist"
if exist "build" rmdir /s /q "build"

echo [2/2] 开始打包...

REM 检测是否有图标文件
set ICON_ARG=
if exist "icon.ico" (
    set ICON_ARG=--icon=icon.ico
    echo   已检测到 icon.ico，将作为程序图标
) else (
    echo   未检测到 icon.ico，使用默认图标
)

pyinstaller ^
    --onefile ^
    --windowed ^
    --name "Packager" ^
    %ICON_ARG% ^
    --add-data "core.py;." ^
    --hidden-import customtkinter ^
    --hidden-import darkdetect ^
    --hidden-import PIL ^
    --clean ^
    main.py

if %errorlevel% equ 0 (
    echo.
    echo ========================================
    echo   打包成功！
    echo   输出文件：dist\Packager.exe
    echo ========================================
) else (
    echo.
    echo [!] 打包失败，请检查错误信息。
)

pause
