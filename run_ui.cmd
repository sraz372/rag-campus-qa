@echo off
REM 启动 Streamlit 界面：双击即可；浏览器会自动打开
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [!] 没找到 .venv，先按 README 的「快速开始」装依赖
    pause
    exit /b 1
)

set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" -m streamlit run app\ui.py
pause
