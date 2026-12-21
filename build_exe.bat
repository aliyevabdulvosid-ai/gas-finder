@echo off
chcp 65001 >nul
echo [1/3] 필요한 패키지 설치...
pip install -r requirements.txt pyinstaller
echo [2/3] exe 만들기...
pyinstaller --onefile --name GasFinder ^
  --add-data "templates;templates" --add-data "static;static" ^
  --collect-all pyproj app.py
echo [3/3] 완료! dist\GasFinder.exe 를 클래스룸에 제출하세요.
pause
