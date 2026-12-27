@echo off
chcp 65001
taskkill /IM PY影视.exe /F 2>nul
xcopy /E /I /Y "C:\Program Files\VideoLAN\VLC" vlc
pip install pyinstaller requests beautifulsoup4 lxml pycryptodome pillow windnd pyquery
pyinstaller --onefile --windowed --name PY影视 --icon icon.ico --add-data "base;base" --add-data "vlc;vlc" --hidden-import requests --hidden-import bs4 --hidden-import lxml --hidden-import Crypto --hidden-import pyquery --hidden-import uuid --collect-all Crypto --collect-all bs4 main.py
pause
