#!/bin/bash
# Mac / Linux 용 (exe 는 Windows 에서 만들어야 합니다)
pip install -r requirements.txt pyinstaller
pyinstaller --onefile --name GasFinder \
  --add-data "templates:templates" --add-data "static:static" \
  --collect-all pyproj app.py
