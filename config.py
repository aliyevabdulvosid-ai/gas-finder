"""config.py : API 키, 경로, 설정 정보 관리

이 파일에는 '설정'만 모아 둡니다. 다른 파일(collector, processor, app)은
여기서 값을 가져다 쓰기만 합니다.
"""
import os
import sys
from pathlib import Path

# ── 경로 ────────────────────────────────────────────────
# PyInstaller(.exe)로 묶이면 sys.frozen 이 True 가 됩니다.
FROZEN = getattr(sys, "frozen", False)

# templates / static 폴더가 있는 곳 (exe 안에서는 임시 폴더 _MEIPASS)
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))

# DB 와 API 키 파일을 저장하는 곳 (exe 파일 옆 / 개발 중에는 이 폴더)
DATA_DIR = Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parent

# Local Storage (SQLite) 파일 위치
DB_PATH = Path(os.environ.get("DB_PATH", DATA_DIR / "gas_finder.db"))

# 클라우드(Render 등)는 PORT 환경변수를 자동으로 줍니다.
IS_CLOUD = bool(os.environ.get("PORT"))

# ── 오피넷 API ──────────────────────────────────────────
API_BASE = os.environ.get("OPINET_BASE", "https://www.opinet.co.kr/api")
API_TIMEOUT = 10  # 초
CACHE_TTL = 30 * 60  # 30분이 지나면 다시 불러옵니다.

KEY_FILE = DATA_DIR / "opinet_key.txt"


def get_api_key() -> str:
    """환경변수 OPINET_KEY → opinet_key.txt 순서로 API 키를 찾습니다."""
    key = os.environ.get("OPINET_KEY", "").strip()
    if key:
        return key
    if KEY_FILE.exists():
        return KEY_FILE.read_text(encoding="utf-8").strip()
    return ""


def save_api_key(key: str) -> None:
    KEY_FILE.write_text(key.strip(), encoding="utf-8")


def key_is_editable() -> bool:
    """환경변수로 키를 줬거나 클라우드 서버라면 화면에서 키를 바꾸지 못하게 합니다."""
    return not IS_CLOUD and not os.environ.get("OPINET_KEY")


# ── 코드표 ──────────────────────────────────────────────
PRODUCTS = {
    "B027": "휘발유",
    "B034": "고급휘발유",
    "D047": "경유",
    "K015": "LPG",
}

SIDO = {
    "01": "서울", "02": "경기", "03": "강원", "04": "충북", "05": "충남",
    "06": "전북", "07": "전남", "08": "경북", "09": "경남", "10": "부산",
    "11": "제주", "14": "대구", "15": "인천", "16": "광주", "17": "대전",
    "18": "울산", "19": "세종",
}

BRANDS = {
    "SKE": "SK에너지", "GSC": "GS칼텍스", "HDO": "현대오일뱅크", "SOL": "S-OIL",
    "RTE": "자영알뜰", "RTX": "고속도로알뜰", "NHO": "농협알뜰", "ETC": "자가상표",
    "E1G": "E1", "SKG": "SK가스",
}
