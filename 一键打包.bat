@echo off
chcp 65001 >nul
setlocal

echo ==========================================
echo   Loadout - 打包脚本
echo ==========================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 没有找到 python 命令，请先安装 Python 3.10 以上版本，
    echo        安装时务必勾选 "Add Python to PATH"。
    pause
    exit /b 1
)

echo [1/2] 检查依赖...
python -m pip install -r requirements.txt pyinstaller --quiet --disable-pip-version-check
if errorlevel 1 (
    echo [警告] 依赖安装失败，如果本机已经装好 PySide6 和 pyinstaller 可以继续。
)

echo.
echo [2/2] 打包（约 1-3 分钟）...
python build.py
if errorlevel 1 (
    echo.
    echo [错误] 打包失败，请把上面的报错信息发给我。
    pause
    exit /b 1
)

echo.
echo 打包完成。想改版本号就改 appmeta.py 里的 APP_VERSION，
echo exe 属性、安装包版本、GitHub 检查更新都跟着一起变。
echo.
pause
