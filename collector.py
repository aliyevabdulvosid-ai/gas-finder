"""collector.py : 웹 크롤링 및 API 데이터 수집

오피넷(Opinet) 공개 API 에서 데이터를 가져옵니다.
API 키가 없으면 '데모 데이터'를 만들어 주므로 키 없이도 화면을 확인할 수 있습니다.
"""
import random
import time

import requests

import config


class ApiError(Exception):
    """API 호출이 실패했을 때 사용하는 예외"""


# ═══════════════════════════ 실제 API ═══════════════════════════
def _get(endpoint: str, **params) -> list:
    key = config.get_api_key()
    if not key:
        raise ApiError("API 키가 설정되지 않았습니다.")
    params.update(code=key, out="json")
    try:
        resp = requests.get(f"{config.API_BASE}/{endpoint}", params=params,
                            timeout=config.API_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        raise ApiError(f"오피넷 서버에 연결할 수 없습니다: {e}") from e
    except ValueError as e:
        raise ApiError("API 응답을 읽을 수 없습니다. 키가 올바른지 확인하세요.") from e
    return data.get("RESULT", {}).get("OIL", [])


def fetch_districts(sido: str) -> list:
    """시/도 코드 → 구/군 목록 [{AREA_CD, AREA_NM}, ...]"""
    if not config.get_api_key():
        return _demo_districts(sido)
    return _get("areaCode.do", area=sido)


def fetch_lowest(area: str, prodcd: str) -> list:
    """지역(시/도 2자리 또는 구/군 4자리)의 최저가 주유소 TOP 10"""
    if not config.get_api_key():
        return _demo_stations(area, prodcd)
    return _get("lowTop10.do", area=area, prodcd=prodcd, cnt=10)


def fetch_detail(uni_id: str) -> dict:
    """주유소 한 곳의 상세 정보 (전화번호, 부대시설, 유종별 가격 ...)"""
    if uni_id.startswith("DEMO") or not config.get_api_key():
        return _demo_detail(uni_id)
    rows = _get("detailById.do", id=uni_id)
    if not rows:
        raise ApiError("상세 정보를 찾을 수 없습니다.")
    return rows[0]


# ═══════════════════════════ 데모 데이터 ═══════════════════════════
_DISTRICTS = {
    "01": "강남구 강동구 강북구 강서구 관악구 광진구 구로구 금천구 노원구 도봉구 동대문구 동작구 마포구 서대문구 서초구 성동구 성북구 송파구 양천구 영등포구 용산구 은평구 종로구 중구 중랑구",
    "02": "수원시 성남시 의정부시 안양시 부천시 광명시 평택시 동두천시 안산시 고양시 과천시 구리시 남양주시 오산시 시흥시 군포시 의왕시 하남시 용인시 파주시 이천시 안성시 김포시 화성시 광주시 양주시 포천시 여주시 연천군 가평군 양평군",
    "03": "춘천시 원주시 강릉시 동해시 태백시 속초시 삼척시 홍천군 횡성군 영월군 평창군 정선군 철원군 화천군 양구군 인제군 고성군 양양군",
    "04": "청주시 충주시 제천시 보은군 옥천군 영동군 증평군 진천군 괴산군 음성군 단양군",
    "05": "천안시 공주시 보령시 아산시 서산시 논산시 계룡시 당진시 금산군 부여군 서천군 청양군 홍성군 예산군 태안군",
    "06": "전주시 군산시 익산시 정읍시 남원시 김제시 완주군 진안군 무주군 장수군 임실군 순창군 고창군 부안군",
    "07": "목포시 여수시 순천시 나주시 광양시 담양군 곡성군 구례군 고흥군 보성군 화순군 장흥군 강진군 해남군 영암군 무안군 함평군 영광군 장성군 완도군 진도군 신안군",
    "08": "포항시 경주시 김천시 안동시 구미시 영주시 영천시 상주시 문경시 경산시 의성군 청송군 영양군 영덕군 청도군 고령군 성주군 칠곡군 예천군 봉화군 울진군 울릉군",
    "09": "창원시 진주시 통영시 사천시 김해시 밀양시 거제시 양산시 의령군 함안군 창녕군 고성군 남해군 하동군 산청군 함양군 거창군 합천군",
    "10": "중구 서구 동구 영도구 부산진구 동래구 남구 북구 해운대구 사하구 금정구 강서구 연제구 수영구 사상구 기장군",
    "11": "제주시 서귀포시",
    "14": "중구 동구 서구 남구 북구 수성구 달서구 달성군 군위군",
    "15": "중구 동구 미추홀구 연수구 남동구 부평구 계양구 서구 강화군 옹진군",
    "16": "동구 서구 남구 북구 광산구",
    "17": "동구 중구 서구 유성구 대덕구",
    "18": "중구 남구 동구 북구 울주군",
    "19": "세종시",
}

_CENTER = {
    "01": (37.5665, 126.9780), "02": (37.4138, 127.5183), "03": (37.8228, 128.1555),
    "04": (36.6357, 127.4913), "05": (36.6588, 126.6728), "06": (35.8203, 127.1088),
    "07": (34.8161, 126.4629), "08": (36.5760, 128.5056), "09": (35.2383, 128.6925),
    "10": (35.1796, 129.0756), "11": (33.4996, 126.5312), "14": (35.8714, 128.6014),
    "15": (37.4563, 126.7052), "16": (35.1595, 126.8526), "17": (36.3504, 127.3845),
    "18": (35.5384, 129.3114), "19": (36.4800, 127.2890),
}
_BASE_PRICE = {"B027": 1650, "B034": 1900, "D047": 1540, "K015": 950}
_NAMES = ["한강", "중앙", "새빛", "우리", "대성", "행복", "푸른", "미래", "동서",
          "늘푸른", "해오름", "청솔", "나래", "한울"]
_SUFFIX = ["", "셀프", "스테이션", "에너지"]
_DONG = ["중앙동", "신흥동", "대화동", "청운동", "화평동", "새말동", "상업동", "산호동"]
_ROAD = ["중앙로", "대학로", "해안로", "시청로", "강변로", "문화로", "평화로"]


def _gu_list(sido: str) -> list:
    names = _DISTRICTS.get(sido, "중구").split()
    return [(f"{sido}{i + 1:02d}", n) for i, n in enumerate(names)]


def _demo_districts(sido: str) -> list:
    return [{"AREA_CD": c, "AREA_NM": n} for c, n in _gu_list(sido)]


def _demo_stations(area: str, prodcd: str) -> list:
    rng = random.Random(f"{area}-{prodcd}")
    sido = area[:2]
    lat0, lng0 = _CENTER.get(sido, (37.5, 127.0))
    sido_name = config.SIDO.get(sido, "")
    gu_name = ""
    if len(area) == 4:
        gu_name = dict(_gu_list(sido)).get(area, "중구")
        idx = int(area[2:]) - 1
        lat0 += (idx % 5 - 2) * 0.018
        lng0 += (idx // 5 - 2) * 0.022
    spread = 0.05 if len(area) == 4 else 0.12
    base = _BASE_PRICE.get(prodcd, 1600) + (45 if sido == "01" else 0)
    brands = list(config.BRANDS)
    rows = []
    for i in range(10):
        price = base - 70 + i * rng.randint(4, 11) + rng.randint(0, 6)
        dong = rng.choice(_DONG)
        road = f"{rng.choice(_ROAD)} {rng.randint(10, 480)}"
        rows.append({
            "UNI_ID": f"DEMO{area}{i:02d}",
            "OS_NM": rng.choice(_NAMES) + rng.choice(_SUFFIX) + "주유소",
            "POLL_DIV_CD": rng.choice(brands),
            "PRICE": str(price),
            "NEW_ADR": f"{sido_name} {gu_name} {road} ({dong})".replace("  ", " "),
            "VAN_ADR": f"{sido_name} {gu_name} {dong} {rng.randint(1, 900)}-{rng.randint(1, 30)}".replace("  ", " "),
            "LAT": lat0 + rng.uniform(-spread, spread),
            "LNG": lng0 + rng.uniform(-spread, spread),
        })
    return rows


def _demo_detail(uni_id: str) -> dict:
    rng = random.Random(uni_id)
    now = time.localtime()
    area_guess = uni_id[4:8] if len(uni_id) >= 8 else "01"
    sido = area_guess[:2]
    base_bonus = 45 if sido == "01" else 0
    return {
        "UNI_ID": uni_id,
        "TEL": f"0{rng.choice([2, 31, 32, 51])}-{rng.randint(200, 999)}-{rng.randint(1000, 9999)}",
        "LPG_YN": rng.choice(["Y", "N"]),
        "MAINT_YN": rng.choice(["Y", "N"]),
        "CAR_WASH_YN": rng.choice(["Y", "N"]),
        "CVS_YN": rng.choice(["Y", "N"]),
        "KPETRO_YN": rng.choice(["Y", "N"]),
        "OIL_PRICE": [
            {"PRODCD": cd, "PRICE": str(p + base_bonus + rng.randint(-20, 40)),
             "TRADE_DT": time.strftime("%Y%m%d", now), "TRADE_TM": "090000"}
            for cd, p in _BASE_PRICE.items()
        ],
    }
