@echo off
cd /d "%~dp0"
python -m streamlit run app.py
if errorlevel 1 (
    echo.
    echo 啟動失敗，請確認已安裝 Python 與 requirements.txt（pip install -r requirements.txt）
    pause
)
