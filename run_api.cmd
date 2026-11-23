@echo off
REM 启动 FastAPI 接口：双击即可；关掉这个窗口就停止服务
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [!] 没找到 .venv。请先执行：
    echo     python -m venv .venv
    echo     .venv\Scripts\pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
    pause
    exit /b 1
)

REM 中文输出不乱码；huggingface 镜像由 app/config.py 兜底设置
set PYTHONIOENCODING=utf-8

echo 接口文档: http://127.0.0.1:8000/docs
".venv\Scripts\python.exe" -m uvicorn app.api:app --host 127.0.0.1 --port 8000
pause
