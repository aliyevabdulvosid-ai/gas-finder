# 최저가 주유소 찾기 (Opinet API)

## 파일 구조
| 파일 | 역할 |
|---|---|
| config.py | API 키, 경로, 설정 |
| collector.py | 오피넷 API 데이터 수집 (키가 없으면 데모 데이터) |
| processor.py | 좌표 변환, SQLite 저장, 정렬, 통계 |
| app.py | GUI(웹 화면) 및 메인 실행 |
| templates/, static/ | 화면(HTML/CSS/JS), 지도(Leaflet 포함) |

## 1. 실행 (개발)
    pip install -r requirements.txt
    python app.py          # 브라우저가 자동으로 열립니다

API 키: 화면 오른쪽 위 "API 키 설정" 버튼에 붙여넣기
(또는 환경변수 OPINET_KEY, 또는 opinet_key.txt 파일). 키가 없으면 데모 데이터가 나옵니다.

## 2. exe 만들기 (Windows)
    build_exe.bat
→ dist\GasFinder.exe 생성. exe 와 같은 폴더에 opinet_key.txt 를 두면 키가 적용되고,
  gas_finder.db(SQLite)도 같은 폴더에 저장됩니다.

## 3. 라이브 URL (GitHub + Render)
1. GitHub 에 새 저장소를 만들고 이 폴더 내용을 올립니다. (opinet_key.txt, *.db 는 .gitignore 로 제외됨)
2. render.com → New → Web Service → 저장소 선택
   - Build: pip install -r requirements.txt
   - Start: gunicorn app:app
3. Environment 에 OPINET_KEY 를 입력 → Deploy
4. https://이름.onrender.com 주소가 라이브 URL 입니다.
   (무료 플랜은 첫 접속이 느리니 시험 전에 미리 열어 두세요.)
